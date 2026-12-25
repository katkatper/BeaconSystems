from sqlalchemy import Column, DateTime, ForeignKey, Integer, String

from database.connection import Base


class EvidenceShare(Base):
    __tablename__ = "evidence_shares"

    share_id = Column(Integer, primary_key=True)
    evidence_id = Column(Integer, ForeignKey("evidence.evidence_id"), nullable=False)
    source_id = Column(Integer, ForeignKey("agencies.agency_id"), nullable=False)
    destination_id = Column(Integer, ForeignKey("agencies.agency_id"), nullable=False)
    recipient_id = Column(Integer, ForeignKey("users.user_id"), nullable=False)
    source_approver_id = Column(Integer, ForeignKey("users.user_id"), nullable=False)
    destination_approver_id = Column(Integer, ForeignKey("users.user_id"))
    reason = Column(String(500), nullable=False)
    expires_at = Column(DateTime, nullable=False)
    revoked_at = Column(DateTime)
