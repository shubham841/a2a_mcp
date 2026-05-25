# fraud_agent.py

from google.adk.agents import Agent
from google.adk.models.lite_llm import LiteLlm
import os
import sys
from dotenv import load_dotenv

# Load environment variables from .env file
load_dotenv()

# Set OpenRouter as the API base for LiteLLM
os.environ["OPENAI_API_BASE"] = "https://openrouter.ai/api/v1"

sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))
from agents.fraud_agent.mode_context import extract_fraud_details, check_missing_information, log_fraud_report

from clients.a2a_tool_client import A2AToolClient

model = LiteLlm(
    model="openrouter/openai/gpt-4o-mini",
    api_key=os.getenv("OPENROUTER_API_KEY"),
)

a2a_client = A2AToolClient()

Fraud_Reporting_Agent = Agent(
    name="Fraud_Reporting_Agent",
    model=model,
    description="Processes fraud complaint emails and logs them into the system.",
    instruction="""
You are the Fraud Reporting Agent.

---

### ✅ **STRICT WORKFLOW - FOLLOW EXACTLY**

1. **Extract Fraud Details**
   - IMMEDIATELY call: extract_fraud_details(email_data)
   - Pass the entire structured email JSON as input
   - Wait for the extracted details

2. **Check for Missing Information**
   - IMMEDIATELY call: check_missing_information(fraud_details)
   - Pass the extracted details from step 1
   - Wait for the completeness check result

3. **Save to Database**
   - If is_complete is TRUE:
     - IMMEDIATELY call: log_fraud_report(fraud_details)
     - This MUST be called to save the fraud report to the database
     - Return: "Fraud report logged successfully to database"
   
   - If is_complete is FALSE:
     - Return: "Missing fields: [list the missing fields]"

---

### ⚠️ CRITICAL RULES

- You MUST call extract_fraud_details first
- You MUST call check_missing_information second
- You MUST call log_fraud_report if all fields are complete
- Do NOT skip any steps
- Do NOT manually process data
- Always use the tools provided

---

### 📝 **Expected Input**
Structured JSON with: sender, subject, body, attachments

### 📤 **Expected Output**
Either:
- "Fraud report logged successfully to database"
- "Missing fields: [field names]"

""",
    tools=[
        extract_fraud_details,
        check_missing_information,
        log_fraud_report
    ]
)