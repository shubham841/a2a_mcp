import uvicorn
import sys
import os

from fastapi import FastAPI
from starlette.responses import JSONResponse

sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from agents.banking_support_agent.agent import Banking_Support_Agent
from servers.server_wrapper import create_agent_a2a_server
from a2a.types import AgentSkill


def create_banking_support_agent_server(host="localhost", port=10031, mcp_url=None):
    return create_agent_a2a_server(
        agent=Banking_Support_Agent,
        name="Banking Support Agent",
        description="Handles general banking support and troubleshooting queries.",
        skills=[
            AgentSkill(
                name="Banking Support",
                description="Assists users with banking support and troubleshooting issues.",
            )
        ],
        host=host,
        port=port,
        status_message="Banking Support Agent is up and running...",
        artifact_name="banking_support_response",
        mcp_url=mcp_url,
        agent_type="banking_support"
    )


if __name__ == "__main__":
    app = create_banking_support_agent_server()
    uvicorn.run(app, host="127.0.0.1", port=10031)
