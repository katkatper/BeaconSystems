from datetime import timedelta

from botocore.exceptions import BotoCoreError, ClientError
from fastapi import APIRouter, Depends, HTTPException, Response
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy.orm import Session

from config.settings import MAX_UPLOAD_BYTES
from database.connection import get_db
from models.agencies import Agencies
from models.evidence import Evidence
from models.evidence_share import EvidenceShare
from models.user import User
from routes.evidence_routes import get_authorized_evidence
from security.auth import get_current_user, require_role
from services.activity_service import create_activity_log
from services.clock import utc_now
from services.object_storage import object_storage

router = APIRouter(prefix="/evidence-shares", tags=["Evidence sharing"])
approver = require_role("supervisor", "agency_admin")


class ShareRequest(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)
    evidence_id: int = Field(gt=0)
    recipient_id: int = Field(gt=0)
    reason: str = Field(min_length=8, max_length=500)
    hours: int = Field(default=24, ge=1, le=72)


def not_found():
    return HTTPException(404, "Evidence share not found or access denied")


def eligible(db, share):
    recipient = db.get(User, share.recipient_id)
    active = db.query(Agencies).filter(
        Agencies.agency_id.in_((share.source_id, share.destination_id)),
        Agencies.lifecycle_status == "active",
    ).count()
    return bool(active == 2 and recipient and recipient.is_active and recipient.agency_id == share.destination_id)


def audit(db, share, actor, action):
    create_activity_log(
        db, action=action, entity="evidence_share", entity_id=share.share_id,
        user_id=actor.user_id, agency_id=actor.agency_id,
        details=f"Evidence ID {share.evidence_id}; recipient ID {share.recipient_id}",
    )


def locked_share(db, share_id):
    return db.query(EvidenceShare).filter_by(share_id=share_id).with_for_update().first()


@router.get("/")
def list_shares(db: Session = Depends(get_db), actor: User = Depends(get_current_user)):
    visible = (EvidenceShare.recipient_id == actor.user_id) & (EvidenceShare.destination_id == actor.agency_id)
    if actor.role in {"supervisor", "agency_admin"}:
        visible |= (EvidenceShare.source_id == actor.agency_id) | (EvidenceShare.destination_id == actor.agency_id)
    rows = db.query(EvidenceShare).filter(visible).order_by(EvidenceShare.share_id.desc()).limit(50).all()
    now = utc_now()
    return [{
        "share_id": share.share_id,
        "source_id": share.source_id,
        "destination_id": share.destination_id,
        "recipient_id": share.recipient_id,
        "expires_at": share.expires_at.isoformat() + "Z",
        "status": "revoked" if share.revoked_at else "expired" if share.expires_at <= now
        else "approved" if share.destination_approver_id else "pending",
    } for share in rows]


@router.post("/", status_code=201)
def request_share(data: ShareRequest, db: Session = Depends(get_db), actor: User = Depends(approver)):
    evidence = get_authorized_evidence(db, data.evidence_id, actor, include_grants=False)
    recipient = db.get(User, data.recipient_id)
    if evidence.agency_id != actor.agency_id or not recipient or recipient.agency_id == actor.agency_id:
        raise not_found()
    if evidence.is_sensitive or not evidence.content_sha256 or evidence.storage_tier != "active":
        raise HTTPException(409, "Only active, fingerprinted evidence without a sensitive flag may be shared")
    share = EvidenceShare(
        evidence_id=evidence.evidence_id, source_id=actor.agency_id,
        destination_id=recipient.agency_id, recipient_id=recipient.user_id,
        source_approver_id=actor.user_id, reason=data.reason,
        expires_at=utc_now() + timedelta(hours=data.hours),
    )
    if not eligible(db, share):
        raise not_found()
    db.add(share)
    db.flush()
    audit(db, share, actor, "EVIDENCE_SHARE_SOURCE_APPROVED")
    return {"share_id": share.share_id, "status": "pending"}


@router.post("/{share_id}/approve")
def approve_share(share_id: int, db: Session = Depends(get_db), actor: User = Depends(approver)):
    share = locked_share(db, share_id)
    if (
        not share or share.destination_id != actor.agency_id
        or actor.user_id in (share.source_approver_id, share.recipient_id)
        or share.revoked_at is not None or share.expires_at <= utc_now()
        or not eligible(db, share)
    ):
        raise not_found()
    if share.destination_approver_id is not None:
        raise HTTPException(409, "Share already approved")
    share.destination_approver_id = actor.user_id
    audit(db, share, actor, "EVIDENCE_SHARE_DESTINATION_APPROVED")
    return {"status": "approved"}


@router.post("/{share_id}/revoke")
def revoke_share(share_id: int, db: Session = Depends(get_db), actor: User = Depends(approver)):
    share = locked_share(db, share_id)
    if not share or actor.agency_id not in (share.source_id, share.destination_id):
        raise not_found()
    if share.revoked_at is None:
        share.revoked_at = utc_now()
        audit(db, share, actor, "EVIDENCE_SHARE_REVOKED")
    return {"status": "revoked"}


@router.get("/{share_id}/file")
def download_share(share_id: int, db: Session = Depends(get_db), actor: User = Depends(get_current_user)):
    share = locked_share(db, share_id)
    if (
        not share or actor.user_id != share.recipient_id or actor.agency_id != share.destination_id
        or not share.destination_approver_id or share.revoked_at is not None
        or share.expires_at <= utc_now() or not eligible(db, share)
    ):
        raise not_found()
    evidence = db.get(Evidence, share.evidence_id)
    if (
        not evidence or evidence.agency_id != share.source_id or evidence.is_sensitive
        or evidence.storage_tier != "active" or not evidence.file_path or not evidence.content_sha256
    ):
        raise not_found()
    try:
        content = object_storage.read_verified(evidence.file_path, evidence.content_sha256, MAX_UPLOAD_BYTES)
    except ValueError as exc:
        audit(db, share, actor, "EVIDENCE_SHARE_INTEGRITY_FAILURE")
        raise HTTPException(409, "Evidence integrity verification failed") from exc
    except (OSError, BotoCoreError, ClientError) as exc:
        raise HTTPException(503, "Evidence storage is temporarily unavailable") from exc
    if share.expires_at <= utc_now():
        raise not_found()
    audit(db, share, actor, "EVIDENCE_SHARE_FILE_OPENED")
    return Response(
        content, media_type="application/octet-stream",
        headers={
            "Cache-Control": "private, no-store",
            "X-Content-Type-Options": "nosniff",
            "Content-Disposition": f'attachment; filename="evidence-share-{share.share_id}.bin"',
        },
    )
