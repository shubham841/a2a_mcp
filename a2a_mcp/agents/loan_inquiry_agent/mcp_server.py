from fastapi import FastAPI
from fastapi.responses import JSONResponse
import uvicorn
import os
import requests

from litellm import completion

app = FastAPI()


# -----------------------------------
# TOOL: GENERATE LOAN RESPONSE
# -----------------------------------
def generate_loan_response(user_query: str) -> dict:
    """
    Handles loan-related customer queries using LLM.
    """

    prompt = f"""
You are a banking loan support assistant.

Your responsibility is to answer customer queries related to:
- Personal loans
- Home loans
- Car loans
- Education loans
- Loan eligibility
- EMI questions
- Loan documents
- Interest rates (general guidance only)

Guidelines:
- Keep answers concise and professional
- Do NOT invent exact bank policies
- If unsure, recommend contacting support
- Do not hallucinate approvals or guarantees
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
# TOOL: SAVE LOAN TICKET TO DB
# -----------------------------------
def save_loan_ticket(email_data: dict, loan_answer: dict) -> dict:
    """
    Persist a loan inquiry and its generated answer to the database.

    Tolerates `email_data`/`loan_answer` arriving as JSON strings (common when
    the LLM coerces dict arguments) by decoding before .get() is called.
    """
    import json as _json

    if isinstance(email_data, str):
        try:
            email_data = _json.loads(email_data)
        except _json.JSONDecodeError:
            email_data = {"body": email_data}
    if isinstance(loan_answer, str):
        try:
            loan_answer = _json.loads(loan_answer)
        except _json.JSONDecodeError:
            loan_answer = {"answer": loan_answer}
    if not isinstance(email_data, dict):
        email_data = {}
    if not isinstance(loan_answer, dict):
        loan_answer = {}

    api_url = "http://127.0.0.1:9000/loan-ticket"

    payload = {
        "sender": email_data.get("sender", ""),
        "subject": email_data.get("subject", ""),
        "body": email_data.get("body", ""),
        "attachments": email_data.get("attachments", []),
        "answer": loan_answer.get("answer", ""),
    }

    response = requests.post(api_url, json=payload, timeout=30)

    if response.status_code == 200:
        return {"message": "Loan ticket saved successfully", "data": response.json()}
    return {"error": "Failed to save loan ticket", "details": response.text}


# -----------------------------------
# MCP MODEL CONTEXT
# -----------------------------------
model_context = {
    "version": "v1",
    "context": [
        {
            "name": "agent_capability",
            "type": "text",
            "content": "Handles loan-related customer inquiries using LLM reasoning and persists tickets.",
        },
        {
            "name": "functions",
            "type": "function",
            "content": [
                {
                    "name": "generate_loan_response",
                    "description": "Answers loan-related customer questions",
                    "inputs": ["user_query"],
                    "output": "answer",
                },
                {
                    "name": "save_loan_ticket",
                    "description": "Saves loan inquiry and answer to database",
                    "inputs": ["email_data", "loan_answer"],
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
    uvicorn.run(app, host="localhost", port=12005)
