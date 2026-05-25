"""A2A Agent Execution module stubs."""

from abc import ABC, abstractmethod
from typing import Any, Optional


class RequestContext:
    """Request context for agent execution."""
    
    def __init__(self, message: str = "", user_input: str = "", current_task: Optional[Any] = None):
        self.message = message if message is not None else ""
        self._user_input = user_input if user_input is not None else ""
        self.current_task = current_task
    
    def get_user_input(self) -> str:
        """Get user input from the request."""
        result = self._user_input or self.message
        return result if result is not None else ""


class AgentExecutor(ABC):
    """Base class for agent executors."""
    
    @abstractmethod
    async def execute(self, context: RequestContext, event_queue: Any) -> None:
        """Execute the agent with the given context."""
        pass
    
    @abstractmethod
    async def cancel(self, task_id: str) -> None:
        """Cancel execution of a task."""
        pass
