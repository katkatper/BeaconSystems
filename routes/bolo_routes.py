from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Response
from fastapi.encoders import jsonable_encoder
from pydantic import BaseModel, ConfigDict, field_validator
from sqlalchemy import or_
from sqlalchemy.orm import Session

from database.connection import get_db
from models.bolo_alert import BoloAlert
from models.case import Cases
from models.user import User
from security.auth import get_current_user, require_role
from security.case_access import apply_related_case_access_filter, assert_case_write_access
from services.activity_service import create_activity_log
from services.geocoding_fields import apply_geocode_result
from services.geocoding_service import geocode_address
from services.pagination import PaginationParams, paginate_query
from services.provider_observations import normalize_identifier

router = APIRouter(prefix="/bolos", tags=["BOLO Alerts"])


class BoloCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    case_id: int | str
    title: str
    person_name: str | None = None
    last_known_location: str | None = None
    description: str
    risk_level: str = "high"
    share_with_partners: bool = False
    expires_at: datetime | None = None
    vehicle_year: int | None = None
    vehicle_make: str | None = None
    vehicle_model: str | None = None
    vehicle_color: str | None = None
    plate_number: str | None = None
    plate_state: str | None = None
    vehicle_identifiers: str | None = None

    @field_validator("case_id", mode="before")
    @classmethod
    def normalize_case_identifier(cls, value):
        if value is None or str(value).strip() == "":
            raise ValueError("Case ID or case number is required")

        return value

    @field_validator("expires_at", mode="before")
    @classmethod
    def normalize_browser_datetime(cls, value):
        if value in (None, ""):
            return None

        return value


class BoloUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: str | None = None
    person_name: str | None = None
    last_known_location: str | None = None
    description: str | None = None
    risk_level: str | None = None
    status: str | None = None
    share_with_partners: bool | None = None
    expires_at: datetime | None = None
    vehicle_year: int | None = None
    vehicle_make: str | None = None
    vehicle_model: str | None = None
    vehicle_color: str | None = None
    plate_number: str | None = None
    plate_state: str | None = None
    vehicle_identifiers: str | None = None

    @field_validator("expires_at", mode="before")
    @classmethod
    def normalize_browser_datetime(cls, value):
        if value in (None, ""):
            return None

        return value


def resolve_case_for_bolo(db: Session, case_identifier: int | str, current_user: User):
    identifier = str(case_identifier).strip()

    if identifier.isdigit():
        return assert_case_write_access(db, int(identifier), current_user)

    case = db.query(Cases).filter(Cases.case_number == identifier).first()

    if not case:
        raise HTTPException(
            status_code=404,
            detail="Case not found. Enter the internal case ID or the exact case number.",
        )

    return assert_case_write_access(db, case.case_id, current_user)


def apply_geocode_fields(bolo: BoloAlert, location: str | None) -> None:
    geocoded = geocode_address(location)
    apply_geocode_result(bolo, geocoded, clear_when_missing=True)


def serialize_bolo(bolo: BoloAlert, case_number: str) -> dict:
    return {**jsonable_encoder(bolo), "case_number": case_number}


@router.get("/")
def list_bolos(
    response: Response,
    status: str | None = "active",
    pagination: PaginationParams = Depends(),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    query = db.query(BoloAlert, Cases.case_number).join(Cases, Cases.case_id == BoloAlert.case_id)
    query = apply_related_case_access_filter(query, BoloAlert.case_id, current_user)

    if status:
        query = query.filter(BoloAlert.status == status)
        if status == "active":
            query = query.filter(
                or_(BoloAlert.expires_at.is_(None), BoloAlert.expires_at > datetime.utcnow())
            )

    rows = paginate_query(
        query.order_by(BoloAlert.created_at.desc()),
        pagination,
        response,
    )
    return [serialize_bolo(bolo, case_number) for bolo, case_number in rows]


@router.post("/")
def create_bolo(
    data: BoloCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role("platform_admin", "agency_admin", "supervisor", "investigator")),
):
    case = resolve_case_for_bolo(db, data.case_id, current_user)
    case_number = case.case_number

    bolo = BoloAlert(
        case_id=case.case_id,
        agency_id=case.agency_id,
        created_by=current_user.user_id,
        title=data.title,
        person_name=data.person_name,
        last_known_location=data.last_known_location,
        description=data.description,
        risk_level=data.risk_level,
        status="draft",
        share_with_partners=data.share_with_partners,
        expires_at=data.expires_at,
        vehicle_year=data.vehicle_year,
        vehicle_make=data.vehicle_make,
        vehicle_model=data.vehicle_model,
        vehicle_color=data.vehicle_color,
        plate_number=normalize_identifier(data.plate_number),
        plate_state=normalize_identifier(data.plate_state),
        vehicle_identifiers=data.vehicle_identifiers,
    )
    apply_geocode_fields(bolo, data.last_known_location)

    db.add(bolo)
    db.commit()
    db.refresh(bolo)

    create_activity_log(
        db=db,
        user_id=current_user.user_id,
        agency_id=current_user.agency_id,
        action="CREATE_BOLO_DRAFT",
        entity="bolo_alert",
        entity_id=bolo.bolo_id,
        details=f"Created BOLO draft: {bolo.title}",
    )

    # The audit write commits the session, expiring the ORM record again.
    db.refresh(bolo)
    return serialize_bolo(bolo, case_number)


@router.put("/{bolo_id}")
def update_bolo(
    bolo_id: int,
    data: BoloUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role("platform_admin", "agency_admin", "supervisor", "investigator")),
):
    bolo = db.query(BoloAlert).filter(BoloAlert.bolo_id == bolo_id).with_for_update().first()

    if not bolo:
        raise HTTPException(status_code=404, detail="BOLO alert not found")

    case_number = assert_case_write_access(db, bolo.case_id, current_user).case_number

    update_data = data.model_dump(exclude_unset=True)
    if "status" in update_data:
        if current_user.role != "supervisor":
            raise HTTPException(status_code=403, detail="Only a supervisor can change BOLO status")
        if update_data != {"status": "closed"} or bolo.status not in {"draft", "active"}:
            raise HTTPException(status_code=409, detail="Use the approval action to activate a draft")
    else:
        if bolo.status != "draft":
            raise HTTPException(status_code=409, detail="Only drafts can be edited")
        if current_user.role != "supervisor" and bolo.created_by != current_user.user_id:
            raise HTTPException(status_code=403, detail="Only the creator or a supervisor can edit this draft")


    for field, value in update_data.items():
        if field in {"plate_number", "plate_state"}:
            value = normalize_identifier(value)
        setattr(bolo, field, value)

    if "last_known_location" in update_data:
        apply_geocode_fields(bolo, data.last_known_location)

    create_activity_log(
        db=db,
        user_id=current_user.user_id,
        agency_id=current_user.agency_id,
        action="UPDATE_BOLO",
        entity="bolo_alert",
        entity_id=bolo.bolo_id,
        details=f"Updated BOLO alert: {bolo.title}",
    )

    db.refresh(bolo)
    return serialize_bolo(bolo, case_number)


@router.post("/{bolo_id}/approve")
def approve_bolo(
    bolo_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role("supervisor")),
):
    bolo = db.query(BoloAlert).filter(BoloAlert.bolo_id == bolo_id).with_for_update().first()
    if not bolo:
        raise HTTPException(status_code=404, detail="BOLO alert not found")
    case_number = assert_case_write_access(db, bolo.case_id, current_user).case_number
    if bolo.status != "draft":
        raise HTTPException(status_code=409, detail="Only BOLO drafts can be approved")
    if bolo.expires_at:
        expires_at = bolo.expires_at
        if expires_at.tzinfo is None:
            expires_at = expires_at.replace(tzinfo=timezone.utc)
        if expires_at <= datetime.now(timezone.utc):
            raise HTTPException(status_code=409, detail="Update the expiration before approving this draft")

    bolo.status = "active"
    create_activity_log(
        db=db,
        user_id=current_user.user_id,
        agency_id=current_user.agency_id,
        action="APPROVE_BOLO",
        entity="bolo_alert",
        entity_id=bolo_id,
        details="Supervisor approved and activated the BOLO draft",
    )
    db.refresh(bolo)
    return serialize_bolo(bolo, case_number)
