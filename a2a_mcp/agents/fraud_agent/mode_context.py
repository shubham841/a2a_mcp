# fraud_mcp_server.py

from fastapi import FastAPI
from fastapi.responses import JSONResponse
import uvicorn
import os
import json
from litellm import completion
import requests

app = FastAPI()

# -------------------------------
# TOOL 1: Extract Fraud Details
# -------------------------------
def extract_fraud_details(email_data: dict) -> dict:
    """
    Extract fraud report information from structured email.
    Uses direct parsing without LLM to avoid API failures.
    """
    import re
    
    # Write to debug log immediately
    with open("fraud_extraction_debug.log", "a", encoding="utf-8") as debug_f:
        debug_f.write(f"\n[FRAUD EXTRACTION] Function called\n")
        debug_f.write(f"[FRAUD EXTRACTION] email_data type: {type(email_data)}\n")
        debug_f.write(f"[FRAUD EXTRACTION] email_data keys: {list(email_data.keys()) if isinstance(email_data, dict) else 'NOT A DICT'}\n")
        debug_f.write(f"[FRAUD EXTRACTION] email_data: {str(email_data)[:500]}\n")
    
    body = email_data.get("body", "")
    sender = email_data.get("sender", "")
    subject = email_data.get("subject", "")
    
    print(f"\n[FRAUD EXTRACTION] Starting extraction...")
    print(f"[FRAUD EXTRACTION] email_data type: {type(email_data)}")
    print(f"[FRAUD EXTRACTION] email_data keys: {list(email_data.keys()) if isinstance(email_data, dict) else 'NOT A DICT'}")
    print(f"[FRAUD EXTRACTION] email_data: {str(email_data)[:500]}")
    
    # Handle nested structure from Email Categorizer Agent
    # If email_data has "input" key, unwrap it
    if "input" in email_data and isinstance(email_data.get("input"), dict):
        print("[FRAUD EXTRACTION] Detected nested structure from Email Categorizer Agent")
        email_data = email_data["input"].get("email_data", email_data)
        print(f"[FRAUD EXTRACTION] Unwrapped email_data: {str(email_data)[:500]}")
        body = email_data.get("body", "")
        sender = email_data.get("sender", "")
        subject = email_data.get("subject", "")
    
    print(f"[FRAUD EXTRACTION] sender: {sender}")
    print(f"[FRAUD EXTRACTION] subject: {subject}")
    print(f"[FRAUD EXTRACTION] body length: {len(body)}")
    
    # Extract structured data from body using regex patterns
    full_name = None
    contact_number = None
    account_number = None
    fraud_type = "Unauthorized Transaction"
    transaction_details = ""
    reported_date = ""
    
    # Extract Full Name from "- Full Name: ..." pattern
    name_match = re.search(r'Full Name:\s*([^\n]+)', body, re.IGNORECASE)
    if name_match:
        full_name = name_match.group(1).strip()
        print(f"[FRAUD EXTRACTION] Found full_name: {full_name}")
    
    # Extract Contact Number from "- Contact Number: ..." pattern
    contact_match = re.search(r'Contact Number:\s*([^\n]+)', body, re.IGNORECASE)
    if contact_match:
        contact_number = contact_match.group(1).strip()
        print(f"[FRAUD EXTRACTION] Found contact_number: {contact_number}")
    else:
        # Fallback: try to find phone number pattern
        phone_match = re.search(r'\b\d{10}\b|\b\d{3}-\d{3}-\d{4}\b|\+\d{1,3}\d{9,}', body)
        if phone_match:
            contact_number = phone_match.group()
            print(f"[FRAUD EXTRACTION] Found contact_number (fallback): {contact_number}")
    
    # Extract Account Number from "- Account Number: ..." pattern
    account_match = re.search(r'Account Number:\s*([^\n]+)', body, re.IGNORECASE)
    if account_match:
        account_number = account_match.group(1).strip()
        print(f"[FRAUD EXTRACTION] Found account_number: {account_number}")
    
    # Extract Fraud Type from "- Fraud Type: ..." pattern
    fraud_type_match = re.search(r'Fraud Type:\s*([^\n]+)', body, re.IGNORECASE)
    if fraud_type_match:
        fraud_type = fraud_type_match.group(1).strip()
        print(f"[FRAUD EXTRACTION] Found fraud_type: {fraud_type}")
    else:
        # Determine fraud type from keywords
        if any(word in body.lower() for word in ["phishing", "phished"]):
            fraud_type = "Phishing"
        elif any(word in body.lower() for word in ["skimming", "skimmed"]):
            fraud_type = "Card Skimming"
        elif any(word in body.lower() for word in ["identity", "identity theft"]):
            fraud_type = "Identity Theft"
        elif any(word in body.lower() for word in ["unauthorized", "unauthorized transaction"]):
            fraud_type = "Unauthorized Transaction"
        print(f"[FRAUD EXTRACTION] Determined fraud_type: {fraud_type}")
    
    # Extract Transaction Details from "- Transaction Details: ..." pattern
    transaction_match = re.search(r'Transaction Details:\s*([^\n]+)', body, re.IGNORECASE)
    if transaction_match:
        transaction_details = transaction_match.group(1).strip()
        print(f"[FRAUD EXTRACTION] Found transaction_details: {transaction_details}")
    
    # Extract Reported Date from "- Reported Date: ..." pattern
    date_match = re.search(r'Reported Date:\s*([^\n]+)', body, re.IGNORECASE)
    if date_match:
        reported_date = date_match.group(1).strip()
        print(f"[FRAUD EXTRACTION] Found reported_date: {reported_date}")
    
    # Build extracted data
    extracted = {
        "full_name": full_name if full_name else (sender.split("@")[0].replace(".", " ").title() if sender else "Unknown"),
        "email": sender if sender else "",
        "contact_number": contact_number,
        "account_number": account_number,
        "fraud_type": fraud_type,
        "transaction_details": transaction_details if transaction_details else body,
        "reported_date": reported_date,
        "attachments": email_data.get("attachments", [])
    }
    
    print(f"[FRAUD EXTRACTION] Final extracted data: {extracted}")
    return extracted


# -------------------------------
# TOOL 2: Check Missing Info
# -------------------------------
def check_missing_information(fraud_details: dict) -> dict:
    required_fields = ["full_name", "fraud_type"]

    missing = [f for f in required_fields if not fraud_details.get(f)]

    return {
        "is_complete": len(missing) == 0,
        "missing_fields": missing
    }


# -------------------------------
# TOOL 3: Log Fraud Report
# -------------------------------
def log_fraud_report(fraud_details: dict) -> dict:
    """
    Logs fraud report to the database.
    Saves the fraud data directly without LiteLLM extraction.
    """
    payload = {
        "full_name": fraud_details.get("full_name", fraud_details.get("sender", "Unknown")),
        "email": fraud_details.get("email", fraud_details.get("sender", "")),
        "contact_number": fraud_details.get("contact_number"),
        "account_number": fraud_details.get("account_number"),
        "fraud_type": fraud_details.get("fraud_type", "Unauthorized Transaction"),
        "transaction_details": fraud_details.get("transaction_details", fraud_details.get("body", "")),
        "reported_date": fraud_details.get("reported_date", ""),
        "attachments": fraud_details.get("attachments", [])
    }

    response = requests.post(
        "http://127.0.0.1:9000/fraud-report",
        json=payload,
        timeout=30
    )

    if response.status_code == 200:
        return {"message": "Fraud report logged successfully"}
    else:
        return {"error": response.text}


# -------------------------------
# MCP Context
# -------------------------------
model_context = {
    "version": "v1",
    "context": [
        {
            "name": "agent_capability",
            "type": "text",
            "content": "Processes fraud complaint emails by extracting details and logging them."
        },
        {
            "name": "functions",
            "type": "function",
            "content": [
                {
                    "name": "extract_fraud_details",
                    "description": "Extracts fraud complaint data from email",
                    "inputs": ["email_data"],
                    "output": "fraud_details"
                },
                {
                    "name": "check_missing_information",
                    "description": "Checks required fraud fields",
                    "inputs": ["fraud_details"],
                    "output": "status"
                },
                {
                    "name": "log_fraud_report",
                    "description": "Logs fraud report into DB",
                    "inputs": ["fraud_details"],
                    "output": "log_status"
                }
            ]
        }
    ]
}

@app.get("/.well-known/model-context.json")
def get_model_context():
    return JSONResponse(content=model_context)

if __name__ == "__main__":
    uvicorn.run(app, host="localhost", port=12003)