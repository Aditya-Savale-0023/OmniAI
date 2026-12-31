"""
Chat Service — Handles general conversation with multi-turn memory and summarization.
"""

import logging
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func
from models.conversation import Conversation, Message
from core.llm import gemini_model
from services.summarizer_service import maybe_summarize_conversation

logger = logging.getLogger(__name__)

MAX_CONTEXT_MESSAGES = 20  # Keep last N messages in context


async def chat(
    message: str,
    conversation_id: str | None,
    db: AsyncSession,
) -> dict:
    """
    Process a chat message with persistent multi-turn memory.
    NOTE: conversation and user message are already created by the chat router.

    Returns:
        dict with keys: text, conversation_id
    """
    # Get conversation (already created by router)
    conversation = None
    if conversation_id:
        conversation = await db.get(Conversation, conversation_id)

    if not conversation:
        conversation = Conversation(title=message[:100])
        db.add(conversation)
        await db.flush()
        logger.info(f"Created new conversation: {conversation.id}")

    # Load recent messages for context
    stmt = (
        select(Message)
        .where(Message.conversation_id == conversation.id)
        .order_by(Message.created_at.desc())
        .limit(MAX_CONTEXT_MESSAGES)
    )
    result = await db.execute(stmt)
    recent_messages = list(reversed(result.scalars().all()))

    # Build prompt with conversation summary + recent messages
    prompt_parts = []

    if conversation.summary:
        prompt_parts.append(
            f"[Conversation summary so far]: {conversation.summary}\n"
        )

    for msg in recent_messages:
        role_label = "User" if msg.role == "user" else "Assistant"
        prompt_parts.append(f"{role_label}: {msg.content}")

    full_prompt = "\n".join(prompt_parts)

    # Generate response
    try:
        response = gemini_model.generate_content(full_prompt)
        response_text = response.text.strip()
    except Exception as e:
        logger.error(f"Gemini chat error: {e}")
        response_text = f"I'm sorry, I encountered an error: {str(e)}"

    # Save assistant message
    assistant_msg = Message(
        conversation_id=conversation.id,
        role="assistant",
        content=response_text,
    )
    db.add(assistant_msg)

    # Auto-title conversation from first exchange
    if conversation.title == message[:100]:
        try:
            title_prompt = f"Generate a very short title (max 6 words) for a conversation that starts with: '{message[:200]}'. Return ONLY the title text, nothing else."
            title_response = gemini_model.generate_content(title_prompt)
            conversation.title = title_response.text.strip()[:100]
        except Exception:
            pass

    # Check if summarization is needed
    msg_count_stmt = select(func.count()).where(
        Message.conversation_id == conversation.id
    )
    count_result = await db.execute(msg_count_stmt)
    total_messages = count_result.scalar() or 0

    if total_messages > MAX_CONTEXT_MESSAGES:
        await maybe_summarize_conversation(conversation, db)

    return {
        "text": response_text,
        "conversation_id": conversation.id,
    }


async def get_conversations(db: AsyncSession) -> list[dict]:
    """List all conversations ordered by most recent."""
    stmt = (
        select(Conversation)
        .order_by(Conversation.updated_at.desc())
    )
    result = await db.execute(stmt)
    conversations = result.scalars().all()

    output = []
    for conv in conversations:
        # Get message count
        count_stmt = select(func.count()).where(Message.conversation_id == conv.id)
        count_result = await db.execute(count_stmt)
        msg_count = count_result.scalar() or 0

        output.append({
            "id": conv.id,
            "title": conv.title,
            "summary": conv.summary,
            "created_at": conv.created_at,
            "updated_at": conv.updated_at,
            "message_count": msg_count,
        })

    return output


async def get_conversation_detail(conversation_id: str, db: AsyncSession) -> dict | None:
    """Get full conversation with messages."""
    conversation = await db.get(Conversation, conversation_id)
    if not conversation:
        return None

    stmt = (
        select(Message)
        .where(Message.conversation_id == conversation_id)
        .order_by(Message.created_at.asc())
    )
    result = await db.execute(stmt)
    messages = result.scalars().all()

    return {
        "id": conversation.id,
        "title": conversation.title,
        "summary": conversation.summary,
        "created_at": conversation.created_at,
        "updated_at": conversation.updated_at,
        "message_count": len(messages),
        "messages": [
            {
                "id": msg.id,
                "role": msg.role,
                "content": msg.content,
                "metadata": msg.metadata_,
                "created_at": msg.created_at,
            }
            for msg in messages
        ],
    }


async def delete_conversation(conversation_id: str, db: AsyncSession) -> bool:
    """Delete a conversation and all its messages."""
    conversation = await db.get(Conversation, conversation_id)
    if not conversation:
        return False
    await db.delete(conversation)
    return True
