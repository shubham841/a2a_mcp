from fastapi import FastAPI
from fastapi.responses import JSONResponse
import uvicorn
import os
import requests

from litellm import completion

app = FastAPI()


# -----------------------------------
# TOOL: GENERATE SUPPORT RESPONSE
# -----------------------------------
def generate_support_response(user_query: str) -> dict:
    """
    Handles general banking support queries using LLM.
    """

    prompt = f"""
You are a banking customer support assistant.

Your responsibility is to help users with:
- Debit card issues
- Net banking issues
- Mobile banking help
- Password reset guidance
- KYC update questions
- Account opening support
- Transaction delays
- Branch-related support
- ATM-related queries

Guidelines:
- Keep responses concise and professional
- Do NOT invent exact bank policies
- If unsure, ask the user to contact customer support
- Do not hallucinate account-specific information
- Respond like a real banking support executive

User Query:
{user_query}

Answer:
"""

    try:
        response = completion(
            model="openrouter/openai/gpt-4o-mini",
            api_key=os.getenv("OPENROUTER_API_KEY"),
            messages=[{"role": "user", "content": prompt}],
        )
        answer = response["choices"][0]["message"]["content"]
        return {"answer": answer.strip()}
    except Exception as e:
        return {"error": str(e)}


# -----------------------------------
# TOOL: SAVE SUPPORT TICKET TO DB
# -----------------------------------
def save_support_ticket(email_data: dict, support_answer: dict) -> dict:
    """
    Persist a banking-support inquiry and its generated answer to the database.

    Tolerates `email_data` arriving as a JSON string or plain string (common when
    the LLM coerces the dict argument), and likewise for `support_answer`.
    """
    import json as _json

    if isinstance(email_data, str):
        try:
            email_data = _json.loads(email_data)
        except _json.JSONDecodeError:
            email_data = {"body": email_data}
    if isinstance(support_answer, str):
        try:
            support_answer = _json.loads(support_answer)
        except _json.JSONDecodeError:
            support_answer = {"answer": support_answer}
    if not isinstance(email_data, dict):
        email_data = {}
    if not isinstance(support_answer, dict):
        support_answer = {}

    api_url = "http://127.0.0.1:9000/support-ticket"

    payload = {
        "sender": email_data.get("sender", ""),
        "subject": email_data.get("subject", ""),
        "body": email_data.get("body", ""),
        "attachments": email_data.get("attachments", []),
        "answer": support_answer.get("answer", ""),
    }

    response = requests.post(api_url, json=payload, timeout=30)

    if response.status_code == 200:
        return {"message": "Support ticket saved successfully", "data": response.json()}
    return {"error": "Failed to save support ticket", "details": response.text}


# -----------------------------------
# MCP MODEL CONTEXT
# -----------------------------------
model_context = {
    "version": "v1",
    "context": [
        {
            "name": "agent_capability",
            "type": "text",
            "content": "Handles general banking customer support queries using LLM reasoning and persists tickets.",
        },
        {
            "name": "functions",
            "type": "function",
            "content": [
                {
                    "name": "generate_support_response",
                    "description": "Answers banking customer support questions",
                    "inputs": ["user_query"],
                    "output": "answer",
                },
                {
                    "name": "save_support_ticket",
                    "description": "Saves support inquiry and answer to database",
                    "inputs": ["email_data", "support_answer"],
                    "output": "save_status",
                },
            ],
        },
    ],
}


@app.get("/.well-known/model-context.json")
def get_model_context():
    return JSONResponse(content=model_context)


if __name__ == "__main__":
    uvicorn.run(app, host="localhost", port=12006)
