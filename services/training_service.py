"""
Training Service — Manages Vanna.ai training (question-SQL pairs & documentation).
Provides on-demand training so the model only learns when explicitly triggered.
"""

import logging
from datetime import datetime
from typing import Optional

from services.sql_service import _get_vanna, _vanna_initialized, initialize_vanna

logger = logging.getLogger(__name__)

# In-memory log of training entries (survives for the app session)
_training_log: list[dict] = []


def _ensure_vanna_ready():
    """Make sure Vanna is connected before training."""
    global _vanna_initialized
    if not _vanna_initialized:
        try:
            initialize_vanna()
        except Exception as e:
            logger.warning(f"Vanna init fallback during training: {e}")


def train_question_sql(question: str, sql: str) -> dict:
    """
    Train Vanna with a question-SQL pair.
    Returns a dict with status and details.
    """
    _ensure_vanna_ready()
    vn = _get_vanna()

    try:
        # Vanna's train() stores the pair in vector memory
        vn.train(question=question, sql=sql)
        entry = {
            "type": "question_sql",
            "question": question,
            "sql": sql,
            "trained_at": datetime.utcnow().isoformat(),
            "status": "success",
        }
        _training_log.append(entry)
        logger.info(f"Trained Vanna with Q-SQL pair: {question[:60]}")
        return {"status": "success", "message": "Training pair added successfully."}
    except Exception as e:
        logger.error(f"Training failed: {e}")
        entry = {
            "type": "question_sql",
            "question": question,
            "sql": sql,
            "trained_at": datetime.utcnow().isoformat(),
            "status": "error",
            "error": str(e),
        }
        _training_log.append(entry)
        return {"status": "error", "message": f"Training failed: {e}"}


def train_documentation(documentation: str) -> dict:
    """
    Train Vanna with a documentation / business context string.
    """
    _ensure_vanna_ready()
    vn = _get_vanna()

    try:
        vn.train(documentation=documentation)
        entry = {
            "type": "documentation",
            "documentation": documentation[:200],
            "trained_at": datetime.utcnow().isoformat(),
            "status": "success",
        }
        _training_log.append(entry)
        logger.info(f"Trained Vanna with documentation ({len(documentation)} chars)")
        return {"status": "success", "message": "Documentation added successfully."}
    except Exception as e:
        logger.error(f"Documentation training failed: {e}")
        return {"status": "error", "message": f"Training failed: {e}"}


def train_ddl(ddl: str) -> dict:
    """
    Train Vanna with a DDL statement (CREATE TABLE, etc.).
    """
    _ensure_vanna_ready()
    vn = _get_vanna()

    try:
        vn.train(ddl=ddl)
        entry = {
            "type": "ddl",
            "ddl": ddl[:200],
            "trained_at": datetime.utcnow().isoformat(),
            "status": "success",
        }
        _training_log.append(entry)
        logger.info(f"Trained Vanna with DDL ({len(ddl)} chars)")
        return {"status": "success", "message": "DDL training added successfully."}
    except Exception as e:
        logger.error(f"DDL training failed: {e}")
        return {"status": "error", "message": f"Training failed: {e}"}


def train_bulk(pairs: list[dict]) -> dict:
    """
    Train Vanna with multiple question-SQL pairs at once.
    Each item in pairs should have 'question' and 'sql' keys.
    Returns summary of successes and failures.
    """
    _ensure_vanna_ready()
    vn = _get_vanna()

    successes = 0
    failures = 0
    errors = []

    for pair in pairs:
        question = pair.get("question", "").strip()
        sql = pair.get("sql", "").strip()
        if not question or not sql:
            failures += 1
            errors.append("Empty question or SQL in pair")
            continue

        try:
            vn.train(question=question, sql=sql)
            _training_log.append({
                "type": "question_sql",
                "question": question,
                "sql": sql,
                "trained_at": datetime.utcnow().isoformat(),
                "status": "success",
            })
            successes += 1
        except Exception as e:
            failures += 1
            errors.append(f"{question[:40]}: {e}")
            _training_log.append({
                "type": "question_sql",
                "question": question,
                "sql": sql,
                "trained_at": datetime.utcnow().isoformat(),
                "status": "error",
                "error": str(e),
            })

    logger.info(f"Bulk training: {successes} succeeded, {failures} failed")
    return {
        "status": "success" if failures == 0 else "partial",
        "message": f"Trained {successes} pair(s) successfully. {failures} failed.",
        "successes": successes,
        "failures": failures,
        "errors": errors[:10],  # cap error list
    }


def get_training_log() -> list[dict]:
    """Return the in-memory training log."""
    return list(reversed(_training_log))  # most recent first


def get_training_data() -> list[dict]:
    """
    Retrieve all training data currently stored in Vanna's vector DB.
    Returns a list of training entries.
    """
    _ensure_vanna_ready()
    vn = _get_vanna()

    try:
        data = vn.get_training_data()
        if data is not None and hasattr(data, 'to_dict'):
            return data.to_dict(orient="records")
        return []
    except Exception as e:
        logger.error(f"Failed to retrieve training data: {e}")
        return []


def remove_training_data(training_id: str) -> dict:
    """Remove a specific training entry by its ID."""
    _ensure_vanna_ready()
    vn = _get_vanna()

    try:
        result = vn.remove_training_data(id=training_id)
        logger.info(f"Removed training data: {training_id}")
        return {"status": "success", "message": f"Training entry {training_id} removed."}
    except Exception as e:
        logger.error(f"Failed to remove training data {training_id}: {e}")
        return {"status": "error", "message": f"Failed to remove: {e}"}
