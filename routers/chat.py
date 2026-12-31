"""
Chat Router — Handles the main /api/chat endpoint and conversation CRUD.
This is the central entry point that routes messages by intent.
"""

import logging
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from database import get_db
from schemas.chat import ChatRequest, ChatResponse
from services import intent_service, chat_service, sql_service, email_service, report_service, scheduler_service
from models.conversation import Conversation, Message
from models.draft import EmailDraft

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api", tags=["chat"])


@router.post("/chat", response_model=ChatResponse)
async def chat_endpoint(request: ChatRequest, db: AsyncSession = Depends(get_db)):
    """
    Main chat endpoint — detects intent and routes to appropriate service.
    """
    message = request.message.strip()
    conv_id = request.conversation_id

    # Detect intent
    intent_result = await intent_service.detect_intent(message)
    intent = intent_result["intent"]
    params = intent_result.get("parameters", {})

    logger.info(f"Chat message: '{message[:50]}...' → intent: {intent}")

    # Ensure conversation exists
    conversation = None
    if conv_id:
        conversation = await db.get(Conversation, conv_id)

    if not conversation:
        conversation = Conversation(title=message[:100])
        db.add(conversation)
        await db.flush()
        conv_id = conversation.id

    # Save user message
    user_msg = Message(conversation_id=conv_id, role="user", content=message)
    db.add(user_msg)
    await db.flush()

    # Route by intent
    try:
        if intent == "sql":
            result = await sql_service.execute_query(message)
            # Store for report generation
            if result.get("status") == "success":
                sql_service.store_last_response({
                    **result,
                    "title": message[:80],
                })

            # Save assistant message
            assistant_msg = Message(
                conversation_id=conv_id, role="assistant",
                content=result.get("text", ""),
                metadata_={"intent": "sql", "sql": result.get("sql"), "has_chart": result.get("pin_option", False)},
            )
            db.add(assistant_msg)

            return ChatResponse(
                status=result.get("status", "success"),
                text=result.get("text", ""),
                conversation_id=conv_id,
                intent="sql",
                sql=result.get("sql"),
                data=result.get("data"),
                chart_config=result.get("chart_config"),
                charts=result.get("charts"),
                summary=result.get("summary"),
                show_table=result.get("show_table", False),
                pin_option=result.get("pin_option", False),
                error=result.get("error"),
            )

        elif intent == "email":
            draft = await email_service.generate_draft(message, db, conversation_id=conv_id)

            # Auto-attach last generated PDF report if available
            from services.report_service import get_last_pdf_path, clear_last_pdf_path
            last_pdf = get_last_pdf_path()
            if last_pdf:
                # Update the draft in DB with the attachment
                draft_obj = await db.get(EmailDraft, draft["id"])
                if draft_obj:
                    draft_obj.attachments = [last_pdf]
                    draft["attachments"] = [last_pdf]
                    logger.info(f"Auto-attached PDF to draft {draft['id']}: {last_pdf}")
                clear_last_pdf_path()

            attachment_note = ""
            if draft.get("attachments"):
                attachment_note = f"\n📎 **Attachment:** Report PDF attached"

            assistant_msg = Message(
                conversation_id=conv_id, role="assistant",
                content=f"✉️ Email draft created: {draft['subject']}{attachment_note}",
                metadata_={"intent": "email", "draft_id": draft["id"]},
            )
            db.add(assistant_msg)

            return ChatResponse(
                status="success",
                text=f"✉️ Email draft created!{attachment_note}\n\n**To:** {draft['to_email'] or 'Not specified'}\n**Subject:** {draft['subject']}",
                conversation_id=conv_id,
                intent="email",
                draft_id=draft["id"],
                draft=draft,
            )

        elif intent == "report":
            result = report_service.generate_report(title=message[:80])

            assistant_msg = Message(
                conversation_id=conv_id, role="assistant",
                content=result.get("text", ""),
                metadata_={"intent": "report"},
            )
            db.add(assistant_msg)

            return ChatResponse(
                status=result.get("status", "success"),
                text=result.get("text", ""),
                conversation_id=conv_id,
                intent="report",
                report_preview=result.get("preview"),
                pdf_path=result.get("pdf_path"),
                error=result.get("error"),
            )

        elif intent == "document_query":
            from services import rag_service
            result = await rag_service.query_documents(message)

            assistant_msg = Message(
                conversation_id=conv_id, role="assistant",
                content=result.get("answer", ""),
                metadata_={"intent": "document_query", "sources": result.get("sources", [])},
            )
            db.add(assistant_msg)

            return ChatResponse(
                status=result.get("status", "success"),
                text=result.get("answer", ""),
                conversation_id=conv_id,
                intent="document_query",
            )

        elif intent == "schedule":
            # Parse schedule details from natural language using Gemini
            parsed = await scheduler_service.parse_natural_schedule(message)
            query_text = parsed.get("query_text", "")
            sql_query = parsed.get("sql_query", "")
            cron_expr = parsed.get("cron_expression", "0 9 * * 1")
            email_addr = parsed.get("recipient_email", "")
            report_title = parsed.get("report_title", message[:60])
            schedule_name = parsed.get("name", message[:80])

            if not query_text and not sql_query:
                # No data question detected — ask the user
                response_text = (
                    "I can set up that schedule for you! I just need a bit more info:\n\n"
                    "1. **What data** should the report include? (e.g. \"total recharge by district for Maharashtra 2023\")\n"
                    "2. **When** should it run? (e.g. \"daily at 9am\", \"every Monday at 6pm\")\n"
                    "3. **Where** should the report be sent? (email address)\n\n"
                    "Or you can go to the **Schedules** page to set it up with the visual calendar."
                )
                assistant_msg = Message(
                    conversation_id=conv_id, role="assistant",
                    content=response_text,
                    metadata_={"intent": "schedule"},
                )
                db.add(assistant_msg)
                return ChatResponse(
                    status="success", text=response_text,
                    conversation_id=conv_id, intent="schedule",
                )

            # Create the schedule (query_text will be used for runtime Vanna txt2sql)
            schedule = await scheduler_service.create_schedule(
                name=schedule_name,
                cron_expression=cron_expr,
                recipient_email=email_addr,
                report_title=report_title,
                db=db,
                query_text=query_text,
                sql_query=sql_query,
            )

            next_run = schedule.get("next_run_at", "")
            next_run_str = f"\n📅 **Next run:** {next_run}" if next_run else ""

            response_text = (
                f"✅ **Schedule created!**\n\n"
                f"📋 **Name:** {schedule['name']}\n"
                f"⏰ **Schedule:** `{schedule['cron_expression']}`{next_run_str}\n"
                f"📧 **Email:** {schedule['recipient_email'] or 'Not set'}\n"
                f"📝 **Query:** {schedule.get('query_text') or schedule.get('sql_query', 'N/A')}\n\n"
                f"The report will be generated using our SQL agent at each run.\n"
                f"You can manage this schedule on the **Schedules** page."
            )
            assistant_msg = Message(
                conversation_id=conv_id, role="assistant",
                content=response_text,
                metadata_={"intent": "schedule", "schedule_id": schedule["id"]},
            )
            db.add(assistant_msg)

            return ChatResponse(
                status="success", text=response_text,
                conversation_id=conv_id, intent="schedule",
                schedule=schedule,
            )

        else:
            # Default: general chat
            result = await chat_service.chat(message, conv_id, db)
            return ChatResponse(
                status="success",
                text=result["text"],
                conversation_id=result["conversation_id"],
                intent="chat",
            )

    except Exception as e:
        logger.error(f"Chat error (intent={intent}): {e}")
        return ChatResponse(
            status="error",
            text=f"❌ An error occurred: {str(e)}",
            conversation_id=conv_id,
            intent=intent,
            error=str(e),
        )


@router.get("/conversations")
async def list_conversations(db: AsyncSession = Depends(get_db)):
    """List all conversations."""
    conversations = await chat_service.get_conversations(db)
    return {"status": "success", "conversations": conversations}


@router.get("/conversations/{conversation_id}")
async def get_conversation(conversation_id: str, db: AsyncSession = Depends(get_db)):
    """Get a conversation with all messages."""
    detail = await chat_service.get_conversation_detail(conversation_id, db)
    if not detail:
        raise HTTPException(status_code=404, detail="Conversation not found")
    return {"status": "success", "conversation": detail}


@router.delete("/conversations/{conversation_id}")
async def delete_conversation(conversation_id: str, db: AsyncSession = Depends(get_db)):
    """Delete a conversation."""
    success = await chat_service.delete_conversation(conversation_id, db)
    if not success:
        raise HTTPException(status_code=404, detail="Conversation not found")
    return {"status": "success", "message": "Conversation deleted"}
