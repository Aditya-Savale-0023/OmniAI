"""
Email Service — Email drafting, modification, and sending with DB persistence.
Supports the approval workflow: draft → edit → approve → send.
"""

import os
import re
import logging
import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from email.mime.application import MIMEApplication
from typing import Optional

from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from config import settings
from core.llm import gemini_model
from core.exceptions import EmailError, NotFoundError
from models.draft import EmailDraft

logger = logging.getLogger(__name__)


async def generate_draft(prompt: str, db: AsyncSession, conversation_id: str | None = None) -> dict:
    """Generate an email draft using Gemini and save to DB."""

    # Gather context from recent report/query data
    context_block = ""
    try:
        from services.sql_service import get_last_response
        from services.report_service import get_last_pdf_path
        last_resp = get_last_response()
        if last_resp and last_resp.get("data"):
            report_title = last_resp.get("title", "Data Report")
            summary = last_resp.get("summary", "")
            row_count = len(last_resp.get("data", []))
            has_pdf = get_last_pdf_path() is not None
            context_block = (
                f"\n\nCONTEXT — The user has a recent data report available:\n"
                f"- Report title: {report_title}\n"
                f"- Summary: {summary[:200]}\n"
                f"- Data: {row_count} rows\n"
                f"- PDF report: {'Auto-attached to this email' if has_pdf else 'Not yet generated'}\n"
                f"Write the email body referencing this report. Do NOT say you cannot attach files — the PDF IS automatically attached.\n"
                f"Do NOT use placeholder brackets like [Your Name] — use 'OmniAI' as the sender.\n"
            )
    except Exception:
        pass

    structured_prompt = (
        "You are an AI email assistant. Generate a professional email based on the user's input.\n\n"
        "Use EXACTLY this format:\n"
        "Subject: <subject>\n"
        "To: <email or 'Not specified'>\n"
        "Body:\n<email body>\n\n"
        "IMPORTANT RULES:\n"
        "- Do NOT use placeholder brackets like [Your Name] or [Recipient].\n"
        "- Use 'OmniAI' as the sender name.\n"
        "- If a report/PDF is mentioned as auto-attached, reference it naturally (e.g. 'Please find the attached report').\n"
        "- Keep the body concise and professional.\n"
        f"{context_block}\n"
        f"User Input: {prompt}\n\nGenerate the email:"
    )

    try:
        response = gemini_model.generate_content(structured_prompt)
        content = response.text.strip()
        parsed = _parse_email_response(content)
    except Exception as e:
        logger.error(f"Email draft generation failed: {e}")
        raise EmailError(f"Failed to generate email: {e}")

    # Save to DB
    draft = EmailDraft(
        conversation_id=conversation_id,
        to_email=parsed["to_email"],
        subject=parsed["subject"],
        body=parsed["body"],
        status="draft",
    )
    db.add(draft)
    await db.flush()

    logger.info(f"Draft created: {draft.id} — Subject: {draft.subject}")

    return {
        "id": draft.id,
        "to_email": draft.to_email,
        "subject": draft.subject,
        "body": draft.body,
        "status": draft.status,
        "created_at": draft.created_at,
        "updated_at": draft.updated_at,
    }


async def modify_draft(draft_id: str, instructions: str, db: AsyncSession) -> dict:
    """AI-modify an existing draft based on user instructions."""
    draft = await db.get(EmailDraft, draft_id)
    if not draft:
        raise NotFoundError("Email draft")

    modify_prompt = (
        "You are an AI email assistant. Modify this email as requested:\n\n"
        f"Current email:\nSubject: {draft.subject}\nTo: {draft.to_email or 'Not specified'}\n"
        f"Body:\n{draft.body}\n\n"
        f"Modification requested: {instructions}\n\n"
        "Return the modified email in the same format:\n"
        "Subject: <subject>\nTo: <email>\nBody:\n<body>"
    )

    try:
        response = gemini_model.generate_content(modify_prompt)
        parsed = _parse_email_response(response.text.strip())
    except Exception as e:
        raise EmailError(f"Failed to modify draft: {e}")

    draft.subject = parsed["subject"]
    draft.body = parsed["body"]
    if parsed["to_email"]:
        draft.to_email = parsed["to_email"]

    logger.info(f"Draft modified: {draft.id}")

    return {
        "id": draft.id,
        "to_email": draft.to_email,
        "subject": draft.subject,
        "body": draft.body,
        "status": draft.status,
        "created_at": draft.created_at,
        "updated_at": draft.updated_at,
    }


async def send_draft(draft_id: str, db: AsyncSession) -> dict:
    """Approve and send a draft email."""
    draft = await db.get(EmailDraft, draft_id)
    if not draft:
        raise NotFoundError("Email draft")

    if not draft.to_email:
        raise EmailError("Recipient email is required before sending")

    success = _send_smtp(
        to_email=draft.to_email,
        subject=draft.subject,
        body=draft.body,
        attachments=draft.attachments,
    )

    if success:
        draft.status = "sent"
        logger.info(f"Draft {draft.id} sent to {draft.to_email}")
        return {"status": "success", "message": f"Email sent to {draft.to_email}"}
    else:
        raise EmailError("Failed to send email via SMTP")


async def list_drafts(db: AsyncSession, status_filter: str | None = None) -> list[dict]:
    """List all drafts, optionally filtered by status."""
    stmt = select(EmailDraft).order_by(EmailDraft.updated_at.desc())
    if status_filter:
        stmt = stmt.where(EmailDraft.status == status_filter)

    result = await db.execute(stmt)
    drafts = result.scalars().all()

    return [
        {
            "id": d.id,
            "to_email": d.to_email,
            "subject": d.subject,
            "body": d.body,
            "attachments": d.attachments,
            "status": d.status,
            "created_at": d.created_at,
            "updated_at": d.updated_at,
        }
        for d in drafts
    ]


async def get_draft(draft_id: str, db: AsyncSession) -> dict:
    """Get a single draft by ID."""
    draft = await db.get(EmailDraft, draft_id)
    if not draft:
        raise NotFoundError("Email draft")
    return {
        "id": draft.id,
        "to_email": draft.to_email,
        "subject": draft.subject,
        "body": draft.body,
        "attachments": draft.attachments,
        "status": draft.status,
        "created_at": draft.created_at,
        "updated_at": draft.updated_at,
    }


async def update_draft(draft_id: str, updates: dict, db: AsyncSession) -> dict:
    """Manually update draft fields."""
    draft = await db.get(EmailDraft, draft_id)
    if not draft:
        raise NotFoundError("Email draft")

    for key in ("to_email", "subject", "body"):
        if key in updates and updates[key] is not None:
            setattr(draft, key, updates[key])

    return {
        "id": draft.id,
        "to_email": draft.to_email,
        "subject": draft.subject,
        "body": draft.body,
        "status": draft.status,
        "created_at": draft.created_at,
        "updated_at": draft.updated_at,
    }


async def delete_draft(draft_id: str, db: AsyncSession) -> bool:
    """Delete a draft."""
    draft = await db.get(EmailDraft, draft_id)
    if not draft:
        return False
    await db.delete(draft)
    return True


async def create_draft(data: dict, db: AsyncSession) -> dict:
    """Create a new email draft manually (no AI generation)."""
    draft = EmailDraft(
        to_email=data.get("to_email"),
        subject=data.get("subject", "No Subject"),
        body=data.get("body", ""),
        status="draft",
    )
    db.add(draft)
    await db.flush()
    logger.info(f"Manual draft created: {draft.id}")
    return {
        "id": draft.id,
        "to_email": draft.to_email,
        "subject": draft.subject,
        "body": draft.body,
        "attachments": draft.attachments,
        "status": draft.status,
        "created_at": draft.created_at,
        "updated_at": draft.updated_at,
    }


async def add_attachment(draft_id: str, file_path: str, db: AsyncSession) -> dict:
    """Add an attachment file path to a draft."""
    draft = await db.get(EmailDraft, draft_id)
    if not draft:
        raise NotFoundError("Email draft")

    attachments = list(draft.attachments or [])
    if file_path not in attachments:
        attachments.append(file_path)
    draft.attachments = attachments
    await db.flush()

    logger.info(f"Attachment added to draft {draft_id}: {file_path}")
    return {
        "id": draft.id,
        "attachments": draft.attachments,
    }


async def remove_attachment(draft_id: str, filename: str, db: AsyncSession) -> dict:
    """Remove an attachment from a draft by filename."""
    draft = await db.get(EmailDraft, draft_id)
    if not draft:
        raise ValueError("Email draft not found")

    attachments = list(draft.attachments or [])
    # Match by basename
    attachments = [a for a in attachments if os.path.basename(a) != filename]
    draft.attachments = attachments
    await db.flush()

    logger.info(f"Attachment removed from draft {draft_id}: {filename}")
    return {
        "id": draft.id,
        "attachments": draft.attachments,
    }


def send_email_direct(to_email: str, subject: str, body: str, attachments: list[str] | None = None) -> bool:
    """Send an email directly without draft workflow."""
    return _send_smtp(to_email, subject, body, attachments)


# --- Private helpers ---

def _parse_email_response(content: str) -> dict:
    """Parse Gemini's email response into structured fields."""
    subject = "No Subject"
    to_email = None
    body = ""

    lines = content.split("\n")
    body_started = False
    body_lines = []

    for line in lines:
        if line.startswith("Subject:"):
            subject = line.replace("Subject:", "", 1).strip()
        elif line.startswith("To:"):
            to_val = line.replace("To:", "", 1).strip()
            if to_val and to_val.lower() != "not specified" and "@" in to_val:
                to_email = to_val
        elif line.startswith("Body:"):
            body_started = True
            rest = line.replace("Body:", "", 1).strip()
            if rest:
                body_lines.append(rest)
        elif body_started:
            body_lines.append(line)

    body = "\n".join(body_lines).strip()
    if not body:
        body = content

    return {"subject": subject, "to_email": to_email, "body": body}


def _send_smtp(to_email: str, subject: str, body: str, attachments: list[str] | None = None) -> bool:
    """Send via SMTP with proper error handling."""
    if not settings.SMTP_USER or not settings.SMTP_PASSWORD:
        raise EmailError("SMTP credentials not configured")

    # Validate email
    if not re.match(r"^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$", to_email):
        raise EmailError(f"Invalid email format: {to_email}")

    msg = MIMEMultipart()
    msg["From"] = settings.SMTP_USER
    msg["To"] = to_email
    msg["Subject"] = subject
    msg.attach(MIMEText(body, "plain"))

    if attachments:
        for fp in attachments:
            if os.path.exists(fp):
                with open(fp, "rb") as f:
                    part = MIMEApplication(f.read(), Name=os.path.basename(fp))
                    part["Content-Disposition"] = f'attachment; filename="{os.path.basename(fp)}"'
                    msg.attach(part)

    try:
        with smtplib.SMTP(settings.SMTP_SERVER, settings.SMTP_PORT) as server:
            server.starttls()
            server.login(settings.SMTP_USER, settings.SMTP_PASSWORD)
            server.sendmail(settings.SMTP_USER, to_email, msg.as_string())
        logger.info(f"Email sent to {to_email}")
        return True
    except smtplib.SMTPAuthenticationError:
        logger.error("SMTP authentication failed")
        return False
    except Exception as e:
        logger.error(f"Email send error: {e}")
        return False
