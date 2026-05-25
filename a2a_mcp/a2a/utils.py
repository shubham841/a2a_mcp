"""A2A Utilities module stubs."""

from typing import Any, Optional
from uuid import uuid4


def new_agent_text_message(text: str, context_id: str, task_id: str) -> dict:
    """Create a new agent text message."""
    return {
        "type": "text",
        "content": text,
        "context_id": context_id,
        "task_id": task_id
    }


def new_task(message: str = "") -> dict:
    """Create a new task."""
    return {
        "id": str(uuid4()),
        "context_id": str(uuid4()),
        "message": message,
        "status": "pending"
    }
