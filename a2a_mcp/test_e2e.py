"""End-to-end smoke test: 5 emails, one per specialist agent.

Boots:
  - DB ticket API (port 9000)
  - 5 specialist A2A servers (10027-10031)

Sends one tailored email to each specialist's A2A endpoint, waits for the
response, then verifies a new ticket landed in the matching MongoDB collection.

Usage:  python test_e2e.py
"""

import asyncio
import json
import os
import sys
import threading
import time

# Make sure emojis / unicode print on Windows consoles (cp1252 default).
try:
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
except Exception:
    pass

import uvicorn
from dotenv import load_dotenv
from pymongo import MongoClient

sys.path.append(os.path.dirname(os.path.abspath(__file__)))
load_dotenv()

from db import server as db_module
from servers.credit_application_server import create_credit_application_agent_server
from servers.fraud_reporting_agent_server import create_fraud_reporting_agent_server
from servers.faq_agent_server import create_faq_agent_server
from servers.loan_inquiry_agent_server import create_loan_inquiry_agent_server
from servers.banking_support_agent_server import create_banking_support_agent_server
from clients.a2a_tool_client import A2AToolClient


SPECIALISTS = {
    "credit_application": {
        "url": "http://localhost:10027",
        "collection": "credit_applications",
        "starter": create_credit_application_agent_server,
        "port": 10027,
        "mcp_url": "http://localhost:12002",
    },
    "fraud_reporting": {
        "url": "http://localhost:10028",
        "collection": "fraud_reports",
        "starter": create_fraud_reporting_agent_server,
        "port": 10028,
        "mcp_url": "http://localhost:12003",
    },
    "faq": {
        "url": "http://localhost:10029",
        "collection": "faq_tickets",
        "starter": create_faq_agent_server,
        "port": 10029,
        "mcp_url": "http://localhost:12004",
    },
    "loan_inquiry": {
        "url": "http://localhost:10030",
        "collection": "loan_tickets",
        "starter": create_loan_inquiry_agent_server,
        "port": 10030,
        "mcp_url": "http://localhost:12005",
    },
    "banking_support": {
        "url": "http://localhost:10031",
        "collection": "support_tickets",
        "starter": create_banking_support_agent_server,
        "port": 10031,
        "mcp_url": "http://localhost:12006",
    },
}


TEST_EMAILS = {
    "credit_application": {
        "sender": "rohan.sharma@example.com",
        "subject": "Application for new credit card",
        "body": (
            "Hi, I would like to apply for a new credit card. "
            "My name is Rohan Sharma, contact 9876543210, "
            "address 12 MG Road Bangalore, employment type Salaried, "
            "monthly income 75000, no existing credit card, "
            "requested credit limit 200000."
        ),
        "attachments": ["pan_card.pdf", "address_proof.pdf"],
    },
    "fraud_reporting": {
        "sender": "anita.patel@example.com",
        "subject": "Unauthorized transaction on my account",
        "body": (
            "I am Anita Patel, account ACC-12345678. There was an "
            "unauthorized transaction of Rs 25000 on 2026-05-08 from my "
            "debit card. I did not authorize this. Phone 9123456780. "
            "Please investigate this fraud immediately."
        ),
        "attachments": ["transaction_screenshot.png"],
    },
    "faq": {
        "sender": "kavita.iyer@example.com",
        "subject": "How long does credit card approval take?",
        "body": (
            "Hello, I would like to know the typical approval time for a "
            "credit card application. Thanks."
        ),
        "attachments": [],
    },
    "loan_inquiry": {
        "sender": "vikram.singh@example.com",
        "subject": "Home loan eligibility query",
        "body": (
            "Hi, my monthly salary is 80000. Can I get a home loan for 40 "
            "lakhs? What documents would I need to submit?"
        ),
        "attachments": [],
    },
    "banking_support": {
        "sender": "meena.rao@example.com",
        "subject": "Debit card blocked",
        "body": (
            "My debit card has been blocked because I entered the wrong PIN. "
            "How can I unblock it? Is it safe to keep using net banking in "
            "the meantime?"
        ),
        "attachments": [],
    },
}


def run_uvicorn(app, port, name):
    try:
        uvicorn.run(app, host="127.0.0.1", port=port, log_level="warning")
    except Exception as e:
        print(f"❌ {name} server crashed: {e}")


def run_a2a_server(create_fn, port, name, **kwargs):
    try:
        app = create_fn(**kwargs)
        uvicorn.run(app, host="127.0.0.1", port=port, log_level="warning")
    except Exception as e:
        print(f"❌ {name} agent crashed: {e}")


def boot_servers():
    threading.Thread(
        target=run_uvicorn,
        args=(db_module.app, 9000, "DB API"),
        daemon=True,
    ).start()

    for name, spec in SPECIALISTS.items():
        threading.Thread(
            target=run_a2a_server,
            args=(spec["starter"], spec["port"], name),
            kwargs={"mcp_url": spec["mcp_url"]},
            daemon=True,
        ).start()


async def main():
    mongo = MongoClient(os.getenv("MONGO_URI"))
    db = mongo["bank_emails"]

    print("📊 Initial DB ticket counts:")
    initial = {}
    for name, spec in SPECIALISTS.items():
        c = db[spec["collection"]].count_documents({})
        initial[name] = c
        print(f"   {spec['collection']:25s}  {c}")
    print()

    a2a = A2AToolClient()
    for spec in SPECIALISTS.values():
        a2a.add_remote_agent(spec["url"])

    print("=" * 70)
    print("  E2E TEST — 5 specialists, 1 email each")
    print("=" * 70 + "\n")

    responses = {}
    items = list(TEST_EMAILS.items())
    for idx, (name, email) in enumerate(items):
        url = SPECIALISTS[name]["url"]
        prompt = json.dumps(email)
        print(f"➤ {name:25s}  →  {url}")
        print(f"  subject: {email['subject']}")
        try:
            response = await asyncio.wait_for(
                a2a.create_task(url, prompt), timeout=180
            )
            print(f"  ✓ response (truncated): {str(response)[:160]}\n")
            responses[name] = response
        except asyncio.TimeoutError:
            responses[name] = "TIMEOUT"
            print(f"  ❌ TIMEOUT after 180s\n")
        except Exception as e:
            responses[name] = f"ERROR: {e}"
            print(f"  ❌ ERROR: {e}\n")

        # Pause between agents to respect free-tier rate limits.
        if idx < len(items) - 1:
            print("   (pausing 15s before next agent)\n")
            await asyncio.sleep(15)

    print("=" * 70)
    print("  DB VERIFICATION")
    print("=" * 70 + "\n")

    pass_count = 0
    for name, spec in SPECIALISTS.items():
        coll = spec["collection"]
        final = db[coll].count_documents({})
        delta = final - initial[name]
        status = "✅ PASS" if delta >= 1 else "❌ FAIL"
        if delta >= 1:
            pass_count += 1
        print(f"  {status}  {name:25s}  {coll}: {initial[name]} → {final} (+{delta})")

    print()
    print(f"Final result: {pass_count}/5 specialists persisted tickets")
    print("=" * 70)


if __name__ == "__main__":
    print("⏳ Booting DB API + 5 specialist agents...")
    boot_servers()
    time.sleep(8)
    print("✅ Servers should be ready. Running test...\n")
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("\nInterrupted")
