import os
from fastapi import FastAPI
from pymongo import MongoClient
from pydantic import BaseModel
from typing import Optional, List
from dotenv import load_dotenv

load_dotenv()

app = FastAPI()

MONGO_URI = os.getenv("MONGO_URI")
if not MONGO_URI:
    raise RuntimeError(
        "MONGO_URI is not set. Add it to your .env file (see .env.example)."
    )

client = MongoClient(MONGO_URI)
db = client["bank_emails"]
credit_applications = db["credit_applications"]
fraud_reports = db["fraud_reports"]
faq_tickets = db["faq_tickets"]
loan_tickets = db["loan_tickets"]
support_tickets = db["support_tickets"]


class CreditApplication(BaseModel):
    full_name: str
    email: str
    contact_number: Optional[str] = None
    address: Optional[str] = None
    employment_type: Optional[str] = None
    monthly_income: Optional[str] = None
    existing_credit_card: Optional[str] = None
    requested_credit_limit: Optional[str] = None
    attachments: List[str] = []


class FraudReport(BaseModel):
    full_name: str
    email: str
    contact_number: Optional[str] = None
    account_number: Optional[str] = None
    fraud_type: str
    transaction_details: Optional[str] = None
    reported_date: str
    attachments: List[str] = []


class FAQTicket(BaseModel):
    sender: str
    subject: str
    body: str
    attachments: List[str] = []
    answer: str
    source: str  # rule_based or llm_fallback


class LoanTicket(BaseModel):
    sender: str
    subject: str
    body: str
    attachments: List[str] = []
    answer: str


class SupportTicket(BaseModel):
    sender: str
    subject: str
    body: str
    attachments: List[str] = []
    answer: str


@app.post("/fraud-report")
def create_fraud_report(report: FraudReport):
    print(f"\n[DB] Received fraud report:")
    print(f"  full_name: {report.full_name}")
    print(f"  email: {report.email}")
    print(f"  contact_number: {report.contact_number}")
    print(f"  account_number: {report.account_number}")
    print(f"  fraud_type: {report.fraud_type}")
    print(f"  transaction_details: {report.transaction_details}")
    print(f"  reported_date: {report.reported_date}")

    result = fraud_reports.insert_one(report.model_dump())
    return {"status": "success", "inserted_id": str(result.inserted_id)}


@app.post("/credit-application")
def create_credit_application(app_data: CreditApplication):
    print(f"\n[DB] Received credit application:")
    print(f"  full_name: {app_data.full_name}")
    print(f"  email: {app_data.email}")
    print(f"  contact_number: {app_data.contact_number}")
    print(f"  address: {app_data.address}")
    print(f"  employment_type: {app_data.employment_type}")
    print(f"  monthly_income: {app_data.monthly_income}")
    print(f"  existing_credit_card: {app_data.existing_credit_card}")
    print(f"  requested_credit_limit: {app_data.requested_credit_limit}")

    result = credit_applications.insert_one(app_data.model_dump())
    return {"status": "success", "inserted_id": str(result.inserted_id)}


@app.post("/faq-ticket")
def create_faq_ticket(ticket: FAQTicket):
    print(f"\n[DB] Received FAQ ticket:")
    print(f"  sender: {ticket.sender}")
    print(f"  subject: {ticket.subject}")
    print(f"  body (first 100 chars): {ticket.body[:100]}")
    print(f"  answer: {ticket.answer}")
    print(f"  source: {ticket.source}")

    result = faq_tickets.insert_one(ticket.model_dump())
    return {"status": "success", "inserted_id": str(result.inserted_id)}


@app.post("/loan-ticket")
def create_loan_ticket(ticket: LoanTicket):
    print(f"\n[DB] Received loan inquiry ticket:")
    print(f"  sender: {ticket.sender}")
    print(f"  subject: {ticket.subject}")
    print(f"  body (first 100 chars): {ticket.body[:100]}")
    print(f"  answer (first 100 chars): {ticket.answer[:100]}")

    result = loan_tickets.insert_one(ticket.model_dump())
    return {"status": "success", "inserted_id": str(result.inserted_id)}


@app.post("/support-ticket")
def create_support_ticket(ticket: SupportTicket):
    print(f"\n[DB] Received banking support ticket:")
    print(f"  sender: {ticket.sender}")
    print(f"  subject: {ticket.subject}")
    print(f"  body (first 100 chars): {ticket.body[:100]}")
    print(f"  answer (first 100 chars): {ticket.answer[:100]}")

    result = support_tickets.insert_one(ticket.model_dump())
    return {"status": "success", "inserted_id": str(result.inserted_id)}


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="127.0.0.1", port=9000, reload=False)
