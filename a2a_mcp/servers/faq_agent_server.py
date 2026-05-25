import uvicorn
import sys
import os

from fastapi import FastAPI
from starlette.responses import JSONResponse

sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from agents.faq_agent.agent import FAQ_Agent
from servers.server_wrapper import create_agent_a2a_server
from a2a.types import AgentSkill


def create_faq_agent_server(host="localhost", port=11023, mcp_url=None):
    return create_agent_a2a_server(
        agent=FAQ_Agent,
        name="FAQ Agent",
        description="Handles general banking queries using a hybrid FAQ system (rule-based + LLM fallback).",
        skills=[
            AgentSkill(
                name="Answer FAQ",
                description="Answers general banking-related questions from users.",
            )
        ],
        host=host,
        port=port,
        status_message="FAQ Agent is up and running...",
        artifact_name="faq_response",
        mcp_url=mcp_url,
        agent_type="faq"
    )

if __name__ == "__main__":
    app = create_faq_agent_server()
    uvicorn.run(app, host="127.0.0.1", port=11023)