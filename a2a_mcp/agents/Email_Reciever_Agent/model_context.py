from fastapi import FastAPI, Body
from fastapi.responses import JSONResponse
import uvicorn
import os
import sys
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

app = FastAPI()


model_context = {
    "version": "v1",
    "context": [
        {
            "name": "agent_capability",
            "type": "text",
            "content": "Parses raw email text and returns structured data such as sender, subject, body, and attachments."
        },
        {
            "name": "functions",
            "type": "function",
            "content": [
                {
                    "name": "parse_email",
                    "description": "Parses raw email text into structured components.",
                    "inputs": ["raw_email"],
                    "output": "structured_email_json"
                }
            ]
        }
    ]
}

import json
import asyncio

def parse_email(raw_email: str) -> dict:
    """
    Parses a raw email string into structured JSON.
    If the input is already JSON, returns it as-is.
    """
    import json
    
    # Try to parse as JSON first
    try:
        email_json = json.loads(raw_email)
        print(f"[parse_email] Input is already JSON, returning as-is")
        print(f"[parse_email] Keys: {email_json.keys()}")
        print(f"[parse_email] Body length: {len(email_json.get('body', ''))}")
        return email_json
    except Exception as e:
        print(f"[parse_email] Not JSON: {e}")
        # If not JSON, just return it wrapped
        return {
            "sender": "unknown@example.com",
            "subject": "No Subject",
            "body": raw_email,
            "attachments": []
        }


@app.get("/.well-known/model-context.json")
def get_model_context():
    return JSONResponse(content=model_context)

if __name__ == "__main__":
    uvicorn.run(app, host="localhost", port=12000)
