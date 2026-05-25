"""A2A Types module stubs."""

from typing import Any, List, Optional
from dataclasses import dataclass, field


@dataclass
class TextPart:
    """Text part of a message."""
    text: str


@dataclass
class Part:
    """Message part."""
    root: Any = None


@dataclass
class AgentExtension:
    """Agent extension configuration."""
    uri: Optional[str] = None


@dataclass
class AgentCapabilities:
    """Agent capabilities."""
    streaming: bool = False
    extensions: Optional[List[AgentExtension]] = None


@dataclass
class AgentSkill:
    """Agent skill definition."""
    name: str
    description: str = ""


@dataclass
class AgentCard:
    """Agent card metadata."""
    name: str
    description: str = ""
    url: str = ""
    version: str = "1.0.0"
    defaultInputModes: List[str] = field(default_factory=list)
    defaultOutputModes: List[str] = field(default_factory=list)
    capabilities: Optional[AgentCapabilities] = None
    skills: Optional[List[AgentSkill]] = None


class MessageSendParams:
    """Message send parameters."""
    pass


class TaskState:
    """Task state constants."""
    working = "working"
    failed = "failed"
    completed = "completed"
