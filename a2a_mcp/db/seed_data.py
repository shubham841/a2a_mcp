import os
from pymongo import MongoClient
from faker import Faker
from datetime import datetime
from dotenv import load_dotenv

load_dotenv()

MONGO_URI = os.getenv("MONGO_URI")
if not MONGO_URI:
    raise RuntimeError(
        "MONGO_URI is not set. Add it to your .env file (see .env.example)."
    )

client = MongoClient(MONGO_URI)
db = client["bank_emails"]
faker = Faker()

def seed_credit_applications(n=20):
    """Seed credit applications collection"""
    data = []
    for _ in range(n):
        data.append({
            "full_name": faker.name(),
            "email": faker.email(),
            "contact_number": faker.phone_number(),
            "address": faker.address(),
            "employment_type": faker.random_element(["Salaried", "Self-Employed", "Freelance"]),
            "monthly_income": str(faker.random_int(30000, 500000)),
            "existing_credit_card": faker.random_element(["Yes", "No"]),
            "requested_credit_limit": str(faker.random_int(50000, 500000)),
            "attachments": ["PAN_Card.pdf", "Address_Proof.pdf"],
            "status": "Pending",
            "created_at": datetime.now()
        })
    db.credit_applications.insert_many(data)
    print(f"✓ Seeded {n} credit applications")

def seed_fraud_reports(n=20):
    """Seed fraud reports collection"""
    data = []
    for _ in range(n):
        data.append({
            "full_name": faker.name(),
            "email": faker.email(),
            "contact_number": faker.phone_number(),
            "account_number": faker.bothify(text="ACC-########"),
            "fraud_type": faker.random_element(["Unauthorized Transaction", "Phishing", "Card Skimming", "Identity Theft"]),
            "transaction_details": faker.sentence(),
            "reported_date": faker.date_time_this_year(),
            "attachments": ["evidence.pdf"],
            "status": "Under Review",
            "created_at": datetime.now()
        })
    db.fraud_reports.insert_many(data)
    print(f"✓ Seeded {n} fraud reports")

def seed_credit_card_applications(n=20):
    """Seed credit card applications collection"""
    data = []
    for _ in range(n):
        data.append({
            "applicant_name": faker.name(),
            "email": faker.email(),
            "application_date": faker.date_time_this_year(),
            "status": "Pending",
            "attachments": ["PAN_Card.pdf", "Address_Proof.pdf"],
            "created_at": datetime.now()
        })
    db.credit_card_applications.insert_many(data)
    print(f"✓ Seeded {n} credit card applications")

def seed_loan_requests(n=20):
    """Seed loan requests collection"""
    data = []
    for _ in range(n):
        data.append({
            "customer_name": faker.name(),
            "email": faker.email(),
            "loan_amount": faker.random_int(50000, 500000),
            "purpose": faker.sentence(),
            "status": "Pending",
            "created_at": datetime.now()
        })
    db.loan_requests.insert_many(data)
    print(f"✓ Seeded {n} loan requests")

def seed_support_tickets(n=20):
    """Seed support tickets collection"""
    data = []
    for _ in range(n):
        data.append({
            "customer_name": faker.name(),
            "email": faker.email(),
            "issue": faker.sentence(),
            "status": "Open",
            "created_at": datetime.now()
        })
    db.support_tickets.insert_many(data)
    print(f"✓ Seeded {n} support tickets")

def seed_limit_extensions(n=20):
    """Seed limit extensions collection"""
    data = []
    for _ in range(n):
        data.append({
            "customer_name": faker.name(),
            "email": faker.email(),
            "current_limit": faker.random_int(50000, 200000),
            "requested_limit": faker.random_int(200000, 500000),
            "status": "Pending",
            "created_at": datetime.now()
        })
    db.limit_extensions.insert_many(data)
    print(f"✓ Seeded {n} limit extensions")

if __name__ == "__main__":
    print("\n" + "="*70)
    print("🌱 SEEDING DATABASE")
    print("="*70 + "\n")
    
    # Clear existing collections
    print("Clearing existing collections...")
    for collection_name in db.list_collection_names():
        db[collection_name].delete_many({})
    print("✓ Cleared all collections\n")
    
    # Seed all collections
    seed_credit_applications(20)
    seed_fraud_reports(20)
    seed_credit_card_applications(20)
    seed_loan_requests(20)
    seed_support_tickets(20)
    seed_limit_extensions(20)
    
    print("\n" + "="*70)
    print("✅ DATABASE SEEDING COMPLETE")
    print("="*70)
    
    # Verify
    print("\n📊 Collections Summary:")
    for collection_name in sorted(db.list_collection_names()):
        count = db[collection_name].count_documents({})
        print(f"  • {collection_name}: {count} documents")
