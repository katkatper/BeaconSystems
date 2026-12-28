"""Optional, best-effort email for staging partner-feed dead letters."""

import logging
import os
import smtplib
import ssl
from email.message import EmailMessage

from config.settings import ENVIRONMENT

logger = logging.getLogger(__name__)


def notify_staging_dead_letter(job) -> None:
    if (
        ENVIRONMENT != "staging"
        or os.getenv("BEACON_STAGING_ALERT_ENABLED") != "true"
        or job.status != "dead_letter"
        or job.job_type != "partner_intake.process"
    ):
        return
    sender = os.getenv("BEACON_STAGING_ALERT_FROM", "").strip()
    recipient = os.getenv("BEACON_STAGING_ALERT_TO", "").strip()
    password = os.getenv("BEACON_STAGING_ALERT_SMTP_PASSWORD", "")
    host = os.getenv("BEACON_STAGING_ALERT_SMTP_HOST", "smtp.gmail.com").strip()
    if not all((sender, recipient, password, host)):
        logger.warning("Staging dead-letter email is enabled but not configured")
        return
    try:
        message = EmailMessage()
        message["From"] = sender
        message["To"] = recipient
        message["Subject"] = f"[Beacon staging] Partner feed job #{job.job_id} needs review"
        message.set_content(
            f"Environment: staging\nJob ID: {job.job_id}\n"
            f"Agency ID: {job.agency_id}\nStatus: dead letter\n\n"
            "Review this job in Beacon’s Job Operations screen."
        )
        port = int(os.getenv("BEACON_STAGING_ALERT_SMTP_PORT", "465"))
        with smtplib.SMTP_SSL(host, port, timeout=5, context=ssl.create_default_context()) as smtp:
            smtp.login(sender, password)
            if smtp.send_message(message):
                logger.warning("Staging SMTP rejected the recipient for job %s", job.job_id)
                return
    except (OSError, ValueError) as exc:
        logger.warning("Staging dead-letter email failed for job %s (%s)", job.job_id, type(exc).__name__)
        return
    logger.info("Staging SMTP accepted dead-letter alert for job %s", job.job_id)
