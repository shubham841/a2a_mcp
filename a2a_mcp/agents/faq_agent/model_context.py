from fastapi import FastAPI
from fastapi.responses import JSONResponse
import uvicorn
import os
from litellm import completion
import requests
import json

app = FastAPI()

# -------------------------------
# RULE-BASED FAQ KNOWLEDGE BASE
# -------------------------------
FAQ_DB = {
    "apply_credit_card": {
        "patterns": [
            "apply for credit card",
            "get a credit card",
            "credit card application",
            "how to apply credit card"
        ],
        "answer": "You can apply for a credit card by submitting an application via email or through our official website."
    },
    "min_income": {
        "patterns": [
            "minimum income",
            "salary requirement",
            "income needed for credit card"
        ],
        "answer": "The minimum income requirement for a credit card is typically ₹25,000 per month."
    },
    "report_fraud": {
        "patterns": [
            "report fraud",
            "unauthorized transaction",
            "fraud complaint",
            "suspicious transaction"
        ],
        "answer": "You can report fraud by emailing us with transaction details, your account number, and supporting documents."
    },
    "credit_limit": {
        "patterns": [
            "credit limit",
            "what is limit",
            "card limit"
        ],
        "answer": "The credit limit is the maximum amount you can spend using your credit card."
    },
    "approval_time": {
        "patterns": [
            "approval time",
            "how long approval",
            "processing time"
        ],
        "answer": "Credit card approval usually takes 5–7 working days."
    }
}


# -------------------------------
# TOOL: HYBRID FAQ ANSWER
# -------------------------------
def get_faq_answer(user_query: str) -> dict:
    query = user_query.lower()

    # ---- STEP 1: RULE MATCHING ----
    for faq in FAQ_DB.values():
        for pattern in faq["patterns"]:
            if pattern in query:
                return {
                    "answer": faq["answer"],
                    "source": "rule_based"
                }

    # ---- STEP 2: DEFAULT FALLBACK (no LLM) ----
    # Return a default answer instead of calling LLM
    return {
        "answer": "Thank you for your inquiry. Please contact customer support for accurate information.",
        "source": "default"
    }


# -------------------------------
# TOOL: SAVE FAQ TICKET TO DB
# -------------------------------
def save_faq_ticket(email_data: dict, faq_answer: dict) -> dict:
    """
    Save FAQ query and answer to the database.

    Tolerates `email_data`/`faq_answer` arriving as JSON strings (common when
    the LLM coerces dict arguments) by decoding before .get() is called.
    """
    if isinstance(email_data, str):
        try:
            email_data = json.loads(email_data)
        except json.JSONDecodeError:
            email_data = {"body": email_data}
    if isinstance(faq_answer, str):
        try:
            faq_answer = json.loads(faq_answer)
        except json.JSONDecodeError:
            faq_answer = {"answer": faq_answer}
    if not isinstance(email_data, dict):
        email_data = {}
    if not isinstance(faq_answer, dict):
        faq_answer = {}

    api_url = "http://127.0.0.1:9000/faq-ticket"

    payload = {
        "sender": email_data.get("sender", ""),
        "subject": email_data.get("subject", ""),
        "body": email_data.get("body", ""),
        "attachments": email_data.get("attachments", []),
        "answer": faq_answer.get("answer", ""),
        "source": faq_answer.get("source", "")
    }
    
    response = requests.post(api_url, json=payload, timeout=30)
    
    if response.status_code == 200:
        return {"message": "FAQ ticket saved successfully", "data": response.json()}
    else:
        return {"error": "Failed to save FAQ ticket", "details": response.text}


# -------------------------------
# MCP CONTEXT
# -------------------------------
model_context = {
    "version": "v1",
    "context": [
        {
            "name": "agent_capability",
            "type": "text",
            "content": "Answers banking FAQs using hybrid rule-based + LLM approach and saves tickets to database."
        },
        {
            "name": "functions",
            "type": "function",
            "content": [
                {
                    "name": "get_faq_answer",
                    "description": "Returns FAQ answer using rule match or LLM fallback",
                    "inputs": ["user_query"],
                    "output": "answer"
                },
                {
                    "name": "save_faq_ticket",
                    "description": "Saves FAQ query and answer to database",
                    "inputs": ["email_data", "faq_answer"],
                    "output": "save_status"
                }
            ]
        }
    ]
}


@app.get("/.well-known/model-context.json")
def get_model_context():
    return JSONResponse(content=model_context)


if __name__ == "__main__":
    uvicorn.run(app, host="localhost", port=12004)