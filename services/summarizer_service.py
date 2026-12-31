"""
Conversation Summarizer — Summarizes long conversations to stay within token limits.
"""

import logging
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from models.conversation import Conversation, Message
from core.llm import gemini_model

logger = logging.getLogger(__name__)

SUMMARIZE_THRESHOLD = 20  # Summarize when messages exceed this count


async def maybe_summarize_conversation(conversation: Conversation, db: AsyncSession):
    """
    Summarize older messages in a conversation to compress context.
    Keeps the last few messages intact and summarizes the rest.
    """
    try:
        # Get all messages
        stmt = (
            select(Message)
            .where(Message.conversation_id == conversation.id)
            .order_by(Message.created_at.asc())
        )
        result = await db.execute(stmt)
        all_messages = result.scalars().all()

        if len(all_messages) <= SUMMARIZE_THRESHOLD:
            return

        # Split: old messages to summarize, recent to keep
        keep_count = 10
        old_messages = all_messages[:-keep_count]

        # Build text from old messages
        old_text_parts = []
        if conversation.summary:
            old_text_parts.append(f"Previous summary: {conversation.summary}")

        for msg in old_messages:
            role = "User" if msg.role == "user" else "Assistant"
            old_text_parts.append(f"{role}: {msg.content[:500]}")

        old_text = "\n".join(old_text_parts)

        # Generate summary
        prompt = (
            "Summarize the following conversation history into a concise paragraph. "
            "Capture the key topics discussed, any decisions made, data queries performed, "
            "and important context. Keep it under 300 words.\n\n"
            f"{old_text}"
        )

        response = gemini_model.generate_content(prompt)
        summary = response.text.strip()

        # Update conversation summary
        conversation.summary = summary

        # Delete old messages to free space
        for msg in old_messages:
            await db.delete(msg)

        logger.info(
            f"Summarized conversation {conversation.id}: "
            f"removed {len(old_messages)} old messages, "
            f"summary length: {len(summary)} chars"
        )

    except Exception as e:
        logger.error(f"Summarization failed for conversation {conversation.id}: {e}")
