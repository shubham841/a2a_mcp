from fastapi import FastAPI, Body
from fastapi.responses import JSONResponse
import uvicorn
import os
import sys
from google.adk.models.lite_llm import LiteLlm
from litellm import completion 

sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))
import requests


app = FastAPI()
import json

def extract_application_details(email_data: dict) -> dict:
    """
    Extracts essential applicant information from the email.
    Uses direct parsing without LLM to avoid API failures.
    """
    import re
    
    # Write to debug log immediately
    with open("credit_extraction_debug.log", "a", encoding="utf-8") as debug_f:
        debug_f.write(f"\n[CREDIT EXTRACTION] Function called\n")
        debug_f.write(f"[CREDIT EXTRACTION] email_data type: {type(email_data)}\n")
        debug_f.write(f"[CREDIT EXTRACTION] email_data keys: {list(email_data.keys()) if isinstance(email_data, dict) else 'NOT A DICT'}\n")
        debug_f.write(f"[CREDIT EXTRACTION] email_data: {str(email_data)[:500]}\n")
    
    print("[CREDIT EXTRACTION] Starting extraction...")
    print(f"[CREDIT EXTRACTION] email_data type: {type(email_data)}")
    print(f"[CREDIT EXTRACTION] email_data keys: {list(email_data.keys()) if isinstance(email_data, dict) else 'NOT A DICT'}")
    print(f"[CREDIT EXTRACTION] email_data: {str(email_data)[:500]}")
    
    # Handle nested structure from Email Categorizer Agent
    # If email_data has "input" key, unwrap it
    if "input" in email_data and isinstance(email_data.get("input"), dict):
        print("[CREDIT EXTRACTION] Detected nested structure from Email Categorizer Agent")
        email_data = email_data["input"].get("email_data", email_data)
        print(f"[CREDIT EXTRACTION] Unwrapped email_data: {str(email_data)[:500]}")
    
    # Extract data directly from email_data without LLM
    body = email_data.get("body", "")
    sender = email_data.get("sender", "")
    subject = email_data.get("subject", "")
    
    print(f"[CREDIT EXTRACTION] sender={sender}")
    print(f"[CREDIT EXTRACTION] subject={subject}")
    print(f"[CREDIT EXTRACTION] body_len={len(body)}")
    
    # Extract structured data from body using regex patterns
    full_name = None
    contact_number = None
    address = None
    employment_type = "Salaried"
    monthly_income = "Unknown"
    existing_credit_card = "No"
    requested_credit_limit = "Not specified"
    
    # Extract Full Name from "- Full Name: ..." pattern
    name_match = re.search(r'Full Name:\s*([^\n]+)', body, re.IGNORECASE)
    if name_match:
        full_name = name_match.group(1).strip()
        print(f"[CREDIT EXTRACTION] Found full_name: {full_name}")
    
    # Extract Contact Number from "- Contact Number: ..." pattern
    contact_match = re.search(r'Contact Number:\s*([^\n]+)', body, re.IGNORECASE)
    if contact_match:
        contact_number = contact_match.group(1).strip()
        print(f"[CREDIT EXTRACTION] Found contact_number: {contact_number}")
    else:
        # Fallback: try to find phone number pattern
        phone_match = re.search(r'\b\d{10}\b|\b\d{3}-\d{3}-\d{4}\b|\+\d{1,3}\d{9,}', body)
        if phone_match:
            contact_number = phone_match.group()
            print(f"[CREDIT EXTRACTION] Found contact_number (fallback): {contact_number}")
    
    # Extract Address from "- Address: ..." pattern
    address_match = re.search(r'Address:\s*([^\n]+)', body, re.IGNORECASE)
    if address_match:
        address = address_match.group(1).strip()
        print(f"[CREDIT EXTRACTION] Found address: {address}")
    
    # Extract Employment Type from "- Employment Type: ..." pattern
    employment_match = re.search(r'Employment Type:\s*([^\n]+)', body, re.IGNORECASE)
    if employment_match:
        employment_type = employment_match.group(1).strip()
        print(f"[CREDIT EXTRACTION] Found employment_type: {employment_type}")
    else:
        # Determine from keywords
        if any(word in body.lower() for word in ["self-employed", "freelance", "business"]):
            employment_type = "Self-employed"
        elif any(word in body.lower() for word in ["student", "studying"]):
            employment_type = "Student"
        elif any(word in body.lower() for word in ["retired", "retirement"]):
            employment_type = "Retired"
        print(f"[CREDIT EXTRACTION] Determined employment_type: {employment_type}")
    
    # Extract Monthly Income from "- Monthly Income: ..." pattern
    income_match = re.search(r'Monthly Income:\s*([^\n]+)', body, re.IGNORECASE)
    if income_match:
        monthly_income = income_match.group(1).strip()
        print(f"[CREDIT EXTRACTION] Found monthly_income: {monthly_income}")
    else:
        # Fallback: try to find income pattern
        income_pattern = re.search(r'(?:income|salary|earning).*?(\$?\d+(?:,\d{3})*)', body, re.IGNORECASE)
        if income_pattern:
            monthly_income = income_pattern.group(1)
            print(f"[CREDIT EXTRACTION] Found monthly_income (fallback): {monthly_income}")
    
    # Extract Existing Credit Card from "- Existing Credit Card: ..." pattern
    existing_card_match = re.search(r'Existing Credit Card:\s*([^\n]+)', body, re.IGNORECASE)
    if existing_card_match:
        existing_credit_card = existing_card_match.group(1).strip()
        print(f"[CREDIT EXTRACTION] Found existing_credit_card: {existing_credit_card}")
    else:
        # Check for keywords
        if any(word in body.lower() for word in ["existing card", "current card", "have card", "yes"]):
            existing_credit_card = "Yes"
            print(f"[CREDIT EXTRACTION] Determined existing_credit_card: {existing_credit_card}")
    
    # Extract Requested Credit Limit from "- Requested Credit Limit: ..." pattern
    limit_match = re.search(r'Requested Credit Limit:\s*([^\n]+)', body, re.IGNORECASE)
    if limit_match:
        requested_credit_limit = limit_match.group(1).strip()
        print(f"[CREDIT EXTRACTION] Found requested_credit_limit: {requested_credit_limit}")
    else:
        # Fallback: try to find credit limit pattern
        limit_pattern = re.search(r'(?:limit|credit).*?(?:₹|Rs|rs|\$)?(\d+(?:,\d{3})*)', body, re.IGNORECASE)
        if limit_pattern:
            requested_credit_limit = limit_pattern.group(1)
            print(f"[CREDIT EXTRACTION] Found requested_credit_limit (fallback): {requested_credit_limit}")
    
    # Build extracted data
    extracted = {
        "full_name": full_name if full_name else (sender.split("@")[0].replace(".", " ").title() if sender and "@" in sender else "Unknown"),
        "email": sender if sender else "unknown@example.com",
        "contact_number": contact_number if contact_number else "Not provided",
        "address": address if address else "Not provided",
        "employment_type": employment_type,
        "monthly_income": monthly_income if monthly_income != "Unknown" else "Not provided",
        "existing_credit_card": existing_credit_card,
        "requested_credit_limit": requested_credit_limit,
        "attachments": email_data.get("attachments", [])
    }
    
    print(f"[CREDIT EXTRACTION] Final extracted data: {extracted}")
    return extracted



def check_missing_information(application_details: dict) -> dict:
    """
    Checks for any missing essential fields in the extracted application details.
    """
    # Only require full_name and employment_type as truly essential
    required_fields = ["full_name", "employment_type"]
    
    missing = [field for field in required_fields if not application_details.get(field)]

    return {
        "is_complete": len(missing) == 0,
        "missing_fields": missing
    }

def log_credit_card_application(application_details: dict) -> dict:
    """
    Logs the complete application to the database via an API call.
    Saves the email data directly without LiteLLM extraction.
    """
    api_url = "http://127.0.0.1:9000/credit-application"
    
    # If application_details is already extracted, use it. Otherwise, use raw email data
    payload = {
        "full_name": application_details.get("full_name", application_details.get("sender", "Unknown")),
        "email": application_details.get("email", application_details.get("sender", "")),
        "contact_number": application_details.get("contact_number"),
        "address": application_details.get("address"),
        "employment_type": application_details.get("employment_type", "Unknown"),
        "monthly_income": application_details.get("monthly_income", "Unknown"),
        "existing_credit_card": application_details.get("existing_credit_card", "No"),
        "requested_credit_limit": application_details.get("requested_credit_limit", "Not specified"),
        "attachments": application_details.get("attachments", [])
    }
    
    response = requests.post(api_url, json=payload, timeout=30)

    if response.status_code == 200:
        return {"message": "Application logged successfully", "data": response.json()}
    else:
        return {"error": "Failed to log application", "details": response.text}


model_context={
    "version": "v1",
    "context": [
        {
            "name": "agent_capability",
            "type": "text",
            "content": "Processes credit card applications by extracting applicant details, checking completeness, logging to DB, and requesting missing info if needed."
        },
        {
            "name": "functions",
            "type": "function",
            "content": [
                {
                    "name": "extract_application_details",
                    "description": "Extracts relevant details from the email for credit card application.",
                    "inputs": ["email_data"],
                    "output": "application_details"
                },
                {
                    "name": "check_missing_information",
                    "description": "Checks whether required fields are present in the application details.",
                    "inputs": ["application_details"],
                    "output": "completeness_status"
                },
                {
                    "name": "log_credit_card_application",
                    "description": "Logs the application into the bank's credit card database.",
                    "inputs": ["application_details"],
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
    uvicorn.run(app, host="localhost", port=12002)
