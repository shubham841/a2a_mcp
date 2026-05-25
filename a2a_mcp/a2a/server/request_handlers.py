"""A2A Request Handlers module stubs."""

from typing import Any


class DefaultRequestHandler:
    """Default request handler for A2A servers."""
    
    def __init__(self, agent_executor: Any, task_store: Any):
        self.agent_executor = agent_executor
        self.task_store = task_store
