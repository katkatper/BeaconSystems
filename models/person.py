from datetime import datetime

from sqlalchemy import Column, Date, DateTime, Float, Index, Integer, String, Text
from sqlalchemy.orm import relationship

from database.connection import Base


class Person(Base):
    __tablename__ = "persons"
    __table_args__ = (
        Index("ix_persons_status_created", "status", "created_at"),
    )

    person_id = Column(Integer, primary_key=True, index=True)

    first_name = Column(String(100), nullable=False)
    last_name = Column(String(100), nullable=False)

    age = Column(Integer, nullable=True)
    date_of_birth = Column(Date, nullable=True)

    eye_color = Column(String(100), nullable=True)
    hair_color = Column(String(150), nullable=True)

    height = Column(String(50), nullable=True)
    weight = Column(Float, nullable=True)

    scars = Column(Text, nullable=True)
    tattoos = Column(Text, nullable=True)
    medical_conditions = Column(Text, nullable=True)
    primary_address = Column(Text, nullable=True)
    primary_address_latitude = Column(Float, nullable=True)
    primary_address_longitude = Column(Float, nullable=True)
    housing_status = Column(String(50), nullable=True)
    school_name = Column(String(255), nullable=True)
    school_address = Column(Text, nullable=True)
    school_address_latitude = Column(Float, nullable=True)
    school_address_longitude = Column(Float, nullable=True)
    employer_name = Column(String(255), nullable=True)
    work_address = Column(Text, nullable=True)
    work_address_latitude = Column(Float, nullable=True)
    work_address_longitude = Column(Float, nullable=True)
    employment_status = Column(String(100), nullable=True)
    criminal_arrests_count = Column(Integer, default=0, nullable=True)
    felony_convictions_count = Column(Integer, default=0, nullable=True)
    active_warrants_count = Column(Integer, default=0, nullable=True)
    protective_orders_count = Column(Integer, default=0, nullable=True)
    last_arrest_date = Column(DateTime, nullable=True)
    most_serious_offense = Column(String(255), nullable=True)
    criminal_history = Column(Text, nullable=True)
    warrants = Column(Text, nullable=True)
    arrests = Column(Text, nullable=True)
    charges = Column(Text, nullable=True)
    convictions = Column(Text, nullable=True)
    corrections_history = Column(Text, nullable=True)
    known_associates = Column(Text, nullable=True)
    gang_affiliations = Column(Text, nullable=True)
    vehicles = Column(Text, nullable=True)
    addresses = Column(Text, nullable=True)
    tips = Column(Text, nullable=True)
    patterns = Column(Text, nullable=True)
    intelligence_notes = Column(Text, nullable=True)

    dna_profile_id = Column(Integer, nullable=True)
    photo_url = Column(Text, nullable=True)

    last_seen_location = Column(Text, nullable=True)
    last_seen_latitude = Column(Float, nullable=True)
    last_seen_longitude = Column(Float, nullable=True)
    last_seen_date = Column(DateTime, nullable=True)

    risk_level = Column(String(20), default="medium")
    status = Column(String(20), default="missing")

    description = Column(Text, nullable=True)

    created_at = Column(DateTime, default=datetime.utcnow)

    cases= relationship("Cases", back_populates="person")
