import uvicorn
import sys
import os

from fastapi import FastAPI
from starlette.responses import JSONResponse

sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from agents.loan_inquiry_agent.agent import Loan_Inquiry_Agent
from servers.server_wrapper import create_agent_a2a_server
from a2a.types import AgentSkill


def create_loan_inquiry_agent_server(host="localhost", port=10030, mcp_url=None):
    return create_agent_a2a_server(
        agent=Loan_Inquiry_Agent,
        name="Loan Inquiry Agent",
        description="Handles customer loan-related queries and eligibility questions.",
        skills=[
            AgentSkill(
                name="Loan Inquiry",
                description="Answers customer questions related to loans, EMI, and eligibility.",
            )
        ],
        host=host,
        port=port,
        status_message="Loan Inquiry Agent is up and running...",
        artifact_name="loan_inquiry_response",
        mcp_url=mcp_url,
        agent_type="loan_inquiry"
    )


if __name__ == "__main__":
    app = create_loan_inquiry_agent_server()
    uvicorn.run(app, host="127.0.0.1", port=10030)
