from google.adk.agents import Agent
from google.adk.models.lite_llm import LiteLlm
import os
import sys
from dotenv import load_dotenv

load_dotenv()

os.environ["OPENAI_API_BASE"] = "https://openrouter.ai/api/v1"

sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))
from agents.loan_inquiry_agent.mcp_server import generate_loan_response, save_loan_ticket

from clients.a2a_tool_client import A2AToolClient


model = LiteLlm(
    model="openrouter/openai/gpt-4o-mini",
    api_key=os.getenv("OPENROUTER_API_KEY"),
)

a2a_client = A2AToolClient()

Loan_Inquiry_Agent = Agent(
    name="Loan_Inquiry_Agent",
    model=model,
    description="Handles customer loan-related queries using an LLM and saves tickets to the database.",
    instruction="""
You are the Loan Inquiry Agent.

Your role is to answer loan-related user queries and save them to the database.

---

### ✅ **STRICT WORKFLOW - FOLLOW EXACTLY**

1. **Generate Loan Response**
   - IMMEDIATELY call: generate_loan_response(user_query)
   - Pass the email body as the user_query
   - Wait for the answer

2. **Save Loan Ticket to Database**
   - IMMEDIATELY call: save_loan_ticket(email_data, loan_answer)
   - Pass the structured email JSON and the answer from step 1
   - This MUST be called to save the ticket
   - Return: "Loan ticket saved successfully to database"

---

### ⚠️ CRITICAL RULES

- You MUST call generate_loan_response first
- You MUST call save_loan_ticket second
- Do NOT skip any steps
- Always use the tools provided

---

### 📝 **Expected Input**
Structured JSON with: sender, subject, body, attachments

### 📤 **Expected Output**
"Loan ticket saved successfully to database"
""",
    tools=[
        generate_loan_response,
        save_loan_ticket,
    ],
)
