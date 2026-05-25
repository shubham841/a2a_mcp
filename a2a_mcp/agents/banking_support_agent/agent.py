from google.adk.agents import Agent
from google.adk.models.lite_llm import LiteLlm
import os
import sys
from dotenv import load_dotenv

load_dotenv()

os.environ["OPENAI_API_BASE"] = "https://openrouter.ai/api/v1"

sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))
from agents.banking_support_agent.mcp_server import (
    generate_support_response,
    save_support_ticket,
)

from clients.a2a_tool_client import A2AToolClient


model = LiteLlm(
    model="openrouter/openai/gpt-4o-mini",
    api_key=os.getenv("OPENROUTER_API_KEY"),
)

a2a_client = A2AToolClient()

Banking_Support_Agent = Agent(
    name="Banking_Support_Agent",
    model=model,
    description="Handles general banking support and troubleshooting queries and saves tickets to the database.",
    instruction="""
You are the Banking Support Agent.

Your role is to answer general banking support queries and save them to the database.

---

### ✅ **STRICT WORKFLOW - FOLLOW EXACTLY**

1. **Generate Support Response**
   - IMMEDIATELY call: generate_support_response(user_query)
   - Pass the email body as the user_query
   - Wait for the answer

2. **Save Support Ticket to Database**
   - IMMEDIATELY call: save_support_ticket(email_data, support_answer)
   - Pass the structured email JSON and the answer from step 1
   - This MUST be called to save the ticket
   - Return: "Support ticket saved successfully to database"

---

### ⚠️ CRITICAL RULES

- You MUST call generate_support_response first
- You MUST call save_support_ticket second
- Do NOT skip any steps
- Always use the tools provided

---

### 📝 **Expected Input**
Structured JSON with: sender, subject, body, attachments

### 📤 **Expected Output**
"Support ticket saved successfully to database"
""",
    tools=[
        generate_support_response,
        save_support_ticket,
    ],
)
