"""A2A Starlette Application module stubs."""

from typing import Any
from fastapi import FastAPI, Request
import json
import uuid


class A2AStarletteApplication(FastAPI):
    """A2A Starlette Application for serving agents."""
    
    def __init__(self, agent_card: Any, http_handler: Any, **kwargs):
        super().__init__(**kwargs)
        self.agent_card = agent_card
        self.http_handler = http_handler
        
        # Add endpoint to expose agent card
        @self.get("/.well-known/agent.json")
        def get_agent_card():
            """Expose agent card metadata"""
            # Return a minimal agent card dict
            return {
                "name": self.agent_card.name,
                "description": self.agent_card.description,
                "url": self.agent_card.url,
                "version": self.agent_card.version,
                "defaultInputModes": self.agent_card.defaultInputModes,
                "defaultOutputModes": self.agent_card.defaultOutputModes,
                "capabilities": {
                    "streaming": self.agent_card.capabilities.streaming if self.agent_card.capabilities else False,
                    "extensions": [
                        {"uri": ext.uri} for ext in (self.agent_card.capabilities.extensions or [])
                    ] if self.agent_card.capabilities else []
                },
                "skills": [
                    {"name": skill.name, "description": skill.description}
                    for skill in (self.agent_card.skills or [])
                ]
            }
        
        # Add task creation endpoint
        @self.post("/tasks")
        async def create_task(request: Request):
            """Create a new task and execute it"""
            try:
                body = await request.json()
                print(f"[DEBUG] Request body keys: {body.keys()}")
                print(f"[DEBUG] Full request body: {str(body)[:500]}")
                
                # Extract message from request - handle both formats
                message_data = body.get("message", {})
                print(f"[DEBUG] message_data type: {type(message_data)}")
                print(f"[DEBUG] message_data: {str(message_data)[:200]}")
                
                message_text = ""
                
                # Handle different message formats
                if isinstance(message_data, str):
                    # Format 1: Direct string message
                    message_text = message_data
                    print(f"[DEBUG] Format 1: Direct string message, length: {len(message_text)}")
                elif isinstance(message_data, dict):
                    # Format 2: Message object with parts (from A2A client)
                    if "parts" in message_data:
                        print(f"[DEBUG] Format 2: Message with parts, num parts: {len(message_data['parts'])}")
                        for i, part in enumerate(message_data["parts"]):
                            print(f"[DEBUG] Part {i} type: {type(part)}")
                            if isinstance(part, dict):
                                # Extract text from part
                                if "text" in part:
                                    text_content = part.get("text", "")
                                    message_text += text_content
                                    print(f"[DEBUG] Extracted text from part {i}, length: {len(text_content)}")
                            elif isinstance(part, str):
                                message_text += part
                                print(f"[DEBUG] Extracted string from part {i}")
                    else:
                        # Format 3: Message object without parts, treat as string
                        print(f"[DEBUG] Format 3: Message object without parts")
                        message_text = str(message_data)
                
                print(f"[DEBUG] Final message_text length: {len(message_text)}")
                print(f"[DEBUG] Final message_text (first 300 chars): {message_text[:300]}")
                
                # Import RequestContext from the local module
                from a2a.server.agent_execution import RequestContext
                
                # Create proper context - pass message through task
                task = {
                    "id": str(uuid.uuid4()),
                    "context_id": str(uuid.uuid4()),
                    "message": message_text  # Store message in task
                }
                context = RequestContext(message_text)
                context.current_task = task  # Set the task on the context
                
                print(f"[DEBUG] Context created successfully with message")
                if context.message:
                    print(f"[DEBUG] context.message length: {len(context.message)}")
                else:
                    print(f"[DEBUG] context.message is None")
                if context._user_input:
                    print(f"[DEBUG] context._user_input length: {len(context._user_input)}")
                else:
                    print(f"[DEBUG] context._user_input is None")
                
                # Create event queue
                class SimpleEventQueue:
                    async def enqueue_event(self, event):
                        pass
                
                event_queue = SimpleEventQueue()
                
                # Execute the agent
                print(f"[DEBUG] Executing agent...")
                try:
                    await self.http_handler.agent_executor.execute(context, event_queue)
                    print(f"[DEBUG] Agent execution completed")
                except Exception as e:
                    print(f"[ERROR] Exception in agent execution: {e}")
                    import traceback
                    traceback.print_exc()
                    raise
                
                # Return success response with the executor's actual output
                result_text = getattr(context, "last_response", "Task completed successfully")
                return {
                    "id": body.get("id", str(uuid.uuid4())),
                    "status": "completed",
                    "result": {
                        "artifacts": [
                            {
                                "name": "response",
                                "parts": [
                                    {"text": result_text}
                                ]
                            }
                        ]
                    }
                }
            except Exception as e:
                import traceback
                error_msg = traceback.format_exc()
                print(f"[ERROR] Exception in create_task: {e}")
                print(f"[ERROR] Full traceback:\n{error_msg}")
                
                # Write to file for debugging
                with open("agent_error.log", "a") as f:
                    f.write(f"\n[ERROR] {e}\n")
                    f.write(f"{error_msg}\n")
                
                return {
                    "id": body.get("id", str(uuid.uuid4())),
                    "status": "failed",
                    "error": str(e)
                }
