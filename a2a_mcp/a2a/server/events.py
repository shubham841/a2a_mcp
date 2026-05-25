"""A2A Event Queue module stubs."""

from typing import Any


class EventQueue:
    """Event queue for managing agent events."""
    
    async def enqueue_event(self, event: Any) -> None:
        """Enqueue an event."""
        pass
