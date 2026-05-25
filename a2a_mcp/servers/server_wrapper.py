import asyncio
import sys
import os
import uuid
import time
import json

# Fix import paths
parent_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
if parent_dir not in sys.path:
    sys.path.insert(0, parent_dir)

try:
    from utils.metrics import metrics
except ImportError:
    class DummyMetrics:
        def record(self, *args, **kwargs): pass
        def event(self, *args, **kwargs): pass
    metrics = DummyMetrics()

import importlib.util

# Load modules
def load_module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module

a2a_apps = load_module("a2a_apps", os.path.join(parent_dir, 'a2a', 'server', 'apps.py'))
a2a_agent_exec = load_module("a2a_agent_exec", os.path.join(parent_dir, 'a2a', 'server', 'agent_execution.py'))
a2a_events = load_module("a2a_events", os.path.join(parent_dir, 'a2a', 'server', 'events.py'))
a2a_handlers = load_module("a2a_handlers", os.path.join(parent_dir, 'a2a', 'server', 'request_handlers.py'))
a2a_tasks = load_module("a2a_tasks", os.path.join(parent_dir, 'a2a', 'server', 'tasks.py'))
a2a_types = load_module("a2a_types", os.path.join(parent_dir, 'a2a', 'types.py'))
a2a_utils = load_module("a2a_utils", os.path.join(parent_dir, 'a2a', 'utils.py'))

A2AStarletteApplication = a2a_apps.A2AStarletteApplication
AgentExecutor = a2a_agent_exec.AgentExecutor
RequestContext = a2a_agent_exec.RequestContext
EventQueue = a2a_events.EventQueue
DefaultRequestHandler = a2a_handlers.DefaultRequestHandler
InMemoryTaskStore = a2a_tasks.InMemoryTaskStore
TaskUpdater = a2a_tasks.TaskUpdater
AgentCapabilities = a2a_types.AgentCapabilities
AgentCard = a2a_types.AgentCard
AgentSkill = a2a_types.AgentSkill
Part = a2a_types.Part
TaskState = a2a_types.TaskState
TextPart = a2a_types.TextPart
AgentExtension = a2a_types.AgentExtension
new_agent_text_message = a2a_utils.new_agent_text_message
new_task = a2a_utils.new_task

from google.adk.artifacts import InMemoryArtifactService
from google.adk.memory.in_memory_memory_service import InMemoryMemoryService
from google.adk.runners import Runner
from google.adk.sessions import InMemorySessionService
from google.genai import types


class ADKAgentExecutor(AgentExecutor):
    """Simple ADK agent executor"""
    
    def __init__(self, agent, status_message="Processing...", artifact_name="response", mcp_url=None, agent_type=None):
        self.agent = agent
        self.status_message = status_message
        self.artifact_name = artifact_name
        self.mcp_url = mcp_url
        self.agent_type = agent_type
        
        self.runner = Runner(
            app_name=agent.name,
            agent=agent,
            artifact_service=InMemoryArtifactService(),
            session_service=InMemorySessionService(),
            memory_service=InMemoryMemoryService(),
        )

    async def cancel(self, task_id: str) -> None:
        pass

    async def execute(self, context: RequestContext, event_queue: EventQueue) -> None:
        """Execute agent - simplified"""
        trace_id = uuid.uuid4().hex
        start_total = time.perf_counter()

        try:
            # Get query safely
            query = ""
            try:
                query = context.get_user_input() or ""
            except Exception:
                query = context.message or ""
            
            query = str(query) if query else ""
            
            print(f"\n[{self.agent.name}] EXECUTE - agent_type: {self.agent_type}, query_len: {len(query)}")
            
            # Get task safely
            task = context.current_task
            if not task:
                task = {"id": str(uuid.uuid4()), "context_id": str(uuid.uuid4()), "message": query}
            
            await event_queue.enqueue_event(task)
            
            # Get task IDs
            task_id = task.get('id') if isinstance(task, dict) else getattr(task, 'id', str(uuid.uuid4()))
            context_id = task.get('context_id') if isinstance(task, dict) else getattr(task, 'context_id', str(uuid.uuid4()))
            
            updater = TaskUpdater(event_queue, task_id, context_id)

            # Mark as working
            await updater.update_status(
                TaskState.working,
                new_agent_text_message(self.status_message, context_id, task_id)
            )

            # Actually run the ADK agent through its Runner so tools execute,
            # the LLM is called, and any side effects (DB writes) happen.
            user_id = "default_user"
            session_id = context_id

            try:
                await self.runner.session_service.create_session(
                    app_name=self.agent.name,
                    user_id=user_id,
                    session_id=session_id,
                )
            except Exception:
                # Session may already exist — that's fine.
                pass

            user_content = types.Content(
                role="user",
                parts=[types.Part(text=query)],
            )

            # Retry briefly on transient upstream rate limits (429) — common
            # on free-tier OpenRouter models served by capacity-constrained
            # providers like Venice.
            response_text = ""
            last_error = None
            for attempt in range(4):
                try:
                    async for event in self.runner.run_async(
                        user_id=user_id,
                        session_id=session_id,
                        new_message=user_content,
                    ):
                        if event.is_final_response():
                            if event.content and event.content.parts:
                                response_text = event.content.parts[0].text or ""
                            break
                    if response_text:
                        break
                except Exception as run_err:  # noqa: BLE001 — provider exceptions vary
                    last_error = run_err
                    msg = str(run_err)
                    transient = (
                        "429" in msg
                        or "rate" in msg.lower()
                        or "timeout" in msg.lower()
                        or "temporarily" in msg.lower()
                    )
                    if not transient or attempt == 3:
                        raise
                    backoff = 2 ** attempt * 5  # 5, 10, 20s
                    print(f"[{self.agent.name}] transient error (attempt {attempt+1}); retrying in {backoff}s")
                    await asyncio.sleep(backoff)

            if not response_text:
                response_text = "Agent completed without a textual response."

            print(f"[{self.agent.name}] response (first 120 chars): {response_text[:120]}")

            # Make the response visible to the HTTP layer (apps.py reads this back)
            context.last_response = response_text

            # Add artifact
            await updater.add_artifact(
                [Part(root=TextPart(text=response_text))],
                name=self.artifact_name
            )
            
            await updater.complete()
            
            # Record metrics
            total_latency = time.perf_counter() - start_total
            metrics.record(
                "agent_total_latency",
                total_latency,
                tags={"agent": self.agent.name, "trace_id": trace_id}
            )
            
            print(f"[{self.agent.name}] ✓ Completed in {total_latency:.3f}s")
            
        except Exception as e:
            print(f"[ERROR] {self.agent.name} execute failed: {e}")
            import traceback
            traceback.print_exc()
            
            # Try to update status
            try:
                task_id = task.get('id') if isinstance(task, dict) else getattr(task, 'id', str(uuid.uuid4()))
                context_id = task.get('context_id') if isinstance(task, dict) else getattr(task, 'context_id', str(uuid.uuid4()))
                updater = TaskUpdater(event_queue, task_id, context_id)
                await updater.update_status(
                    TaskState.failed,
                    new_agent_text_message(f"Error: {str(e)}", context_id, task_id),
                    final=True
                )
            except Exception:
                pass


def create_agent_a2a_server(
    agent,
    name,
    description,
    skills,
    host="localhost",
    port=10020,
    status_message="Processing request...",
    artifact_name="response",
    mcp_url=None,
    agent_type=None
):
    """Create an A2A server for any ADK agent"""
    
    capabilities = AgentCapabilities(
        streaming=True,
        extensions=[AgentExtension(uri=mcp_url)] if mcp_url else None
    )
    
    agent_card = AgentCard(
        name=name,
        description=description,
        url=f"http://{host}:{port}/",
        version="1.0.0",
        defaultInputModes=["text", "text/plain"],
        defaultOutputModes=["text", "text/plain"],
        capabilities=capabilities,
        skills=skills
    )
    
    executor = ADKAgentExecutor(
        agent=agent,
        status_message=status_message,
        artifact_name=artifact_name,
        mcp_url=mcp_url,
        agent_type=agent_type
    )

    request_handler = DefaultRequestHandler(
        agent_executor=executor,
        task_store=InMemoryTaskStore(),
    )

    return A2AStarletteApplication(
        agent_card=agent_card,
        http_handler=request_handler
    )
