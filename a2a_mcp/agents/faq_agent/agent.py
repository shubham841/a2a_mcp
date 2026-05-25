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
from agents.faq_agent.model_context import get_faq_answer, save_faq_ticket

from clients.a2a_tool_client import A2AToolClient


# Initialize model
model = LiteLlm(
    model="openrouter/openai/gpt-4o-mini",
    api_key=os.getenv("OPENROUTER_API_KEY"),
)

# Initialize A2A client
a2a_client = A2AToolClient()


FAQ_Agent = Agent(
    name="FAQ_Agent",
    model=model,
    description="Handles general banking queries using a hybrid FAQ system (rule-based + LLM fallback) and saves tickets to database.",
    instruction="""
You are the FAQ Agent.

Your role is to answer general banking-related user queries and save them to the database.

---

### ✅ **STRICT WORKFLOW - FOLLOW EXACTLY**

1. **Get FAQ Answer**
   - IMMEDIATELY call: get_faq_answer(user_query)
   - Pass the email body as the user_query
   - Wait for the answer

2. **Save FAQ Ticket to Database**
   - IMMEDIATELY call: save_faq_ticket(email_data, faq_answer)
   - Pass the structured email JSON and the answer from step 1
   - This MUST be called to save the FAQ ticket to the database
   - Return: "FAQ ticket saved successfully to database"

---

### ⚠️ CRITICAL RULES

- You MUST call get_faq_answer first
- You MUST call save_faq_ticket second
- Do NOT skip any steps
- Always use the tools provided

---

### 📝 **Expected Input**
Structured JSON with: sender, subject, body, attachments

### 📤 **Expected Output**
"FAQ ticket saved successfully to database"

""",
    tools=[
        get_faq_answer,
        save_faq_ticket
    ]
)