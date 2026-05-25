"""
Entry point for the A2A-MCP banking email pipeline.

Launches all agent servers in background threads, registers them with the
shared A2A client, then runs an interactive prompt against the Host Agent.

Port map (see README.md):
    10022 host  | 10025 email_receiver | 10026 email_categorizer
    10027 credit | 10028 fraud | 10029 faq | 10030 loan | 10031 banking_support
"""

import threading
import asyncio
import time
import uvicorn
import nest_asyncio
import sys
import os
import json

sys.path.append(os.path.abspath(os.path.dirname(__file__)))

from servers.host_agent_server import create_host_agent_server
from servers.Email_reciever_agent_server import create_email_receiver_agent_server
from servers.Email_Categorizer_server import create_email_categorizer_agent_server
from servers.credit_application_server import create_credit_application_agent_server
from servers.fraud_reporting_agent_server import create_fraud_reporting_agent_server
from servers.faq_agent_server import create_faq_agent_server
from servers.loan_inquiry_agent_server import create_loan_inquiry_agent_server
from servers.banking_support_agent_server import create_banking_support_agent_server

from clients.a2a_tool_client import A2AToolClient

nest_asyncio.apply()

servers = []


# --- Agent launching logic ---

async def run_server(create_agent_function, port):
    """Run server with proper error handling."""
    try:
        print(f"🚀 Starting agent on port {port}...")
        app = create_agent_function()
        config = uvicorn.Config(app, host="127.0.0.1", port=port, log_level="info")
        server = uvicorn.Server(config)
        servers.append(server)
        await server.serve()
    except Exception as e:
        print(f"❌ Agent error on port {port}: {e}")


def run_agent_in_background(create_agent_function, port, name):
    """Run an agent server in a background thread."""
    def run():
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        try:
            loop.run_until_complete(run_server(create_agent_function, port))
        except Exception as e:
            print(f"{name} error: {e}")

    thread = threading.Thread(target=run, daemon=True)
    thread.start()
    return thread


# --- Start servers ---

print("🔁 Launching agents...\n")

host_thread = run_agent_in_background(
    lambda: create_host_agent_server(mcp_url="http://localhost:11000"),
    10022,
    "Host Agent",
)

email_reciever_thread = run_agent_in_background(
    lambda: create_email_receiver_agent_server(mcp_url="http://localhost:12000"),
    10025,
    "Email Receiver Agent",
)

email_categorizer_thread = run_agent_in_background(
    lambda: create_email_categorizer_agent_server(mcp_url="http://localhost:12001"),
    10026,
    "Email Categorizer Agent",
)

credit_application_thread = run_agent_in_background(
    lambda: create_credit_application_agent_server(mcp_url="http://localhost:12002"),
    10027,
    "Credit Application Agent",
)

fraud_reporting_thread = run_agent_in_background(
    lambda: create_fraud_reporting_agent_server(mcp_url="http://localhost:12003"),
    10028,
    "Fraud Reporting Agent",
)

faq_agent_thread = run_agent_in_background(
    lambda: create_faq_agent_server(mcp_url="http://localhost:12004"),
    10029,
    "FAQ Agent",
)

loan_inquiry_thread = run_agent_in_background(
    lambda: create_loan_inquiry_agent_server(mcp_url="http://localhost:12005"),
    10030,
    "Loan Inquiry Agent",
)

banking_support_thread = run_agent_in_background(
    lambda: create_banking_support_agent_server(mcp_url="http://localhost:12006"),
    10031,
    "Banking Support Agent",
)

time.sleep(5)  # let servers come up


# --- Register & test communication ---
print("\n🔍 Registering remote agents and testing communication...\n")

a2a_client = A2AToolClient()
a2a_client.add_remote_agent("http://localhost:10022")  # host
a2a_client.add_remote_agent("http://localhost:10025")  # email receiver
a2a_client.add_remote_agent("http://localhost:10026")  # email categorizer
a2a_client.add_remote_agent("http://localhost:10027")  # credit application
a2a_client.add_remote_agent("http://localhost:10028")  # fraud reporting
a2a_client.add_remote_agent("http://localhost:10029")  # faq
a2a_client.add_remote_agent("http://localhost:10030")  # loan inquiry
a2a_client.add_remote_agent("http://localhost:10031")  # banking support

remote_agents = a2a_client.list_remote_agents()
for agent in remote_agents:
    print(f"Remote agent name: {agent['name']}")
    print(f"Remote agent url: {agent.get('url', 'unknown')}")
    print(f"Remote agent skills: {agent['skills']}")
    print(f"Remote agent version: {agent['version']}")
    print("----\n")


async def compare_requests():
    """Compare sequential vs parallel routing through the Host Agent."""
    dataset_path = os.path.join(
        os.path.dirname(os.path.abspath(__file__)), "email_dataset.json"
    )
    with open(dataset_path, "r", encoding="utf-8") as f:
        email_dataset = json.load(f)

    requests_to_run = [
        ("http://localhost:10022", f"please categorize this email for me {json.dumps(email)}")
        for email in email_dataset
    ]

    print("=== Sequential Execution ===")
    seq_start = time.perf_counter()
    for url, prompt in requests_to_run:
        response = await a2a_client.create_task(url, prompt)
        print(f"{url} -> {response[:100]}...")
    print(f"Sequential total time: {time.perf_counter() - seq_start:.2f} seconds\n")

    print("=== Parallel Execution ===")
    par_start = time.perf_counter()
    tasks = [asyncio.create_task(a2a_client.create_task(url, prompt))
             for url, prompt in requests_to_run]
    responses = await asyncio.gather(*tasks)
    print(f"Parallel total time: {time.perf_counter() - par_start:.2f} seconds\n")
    for url, response in zip([r[0] for r in requests_to_run], responses):
        print(f"{url} -> {response[:100]}...")


async def test_direct_communication():
    print("\n🎯 Testing direct agent calls...\n")
    print("\n💬 Enter your request to the Host Agent (type 'quit' to exit):")

    while True:
        user_input = input("🧑 You: ")
        if user_input.lower() in ["quit", "exit"]:
            print("👋 Exiting...")
            break

        host_response = await a2a_client.create_task(
            "http://localhost:10022", user_input
        )
        print("🤖 Host Agent Response:\n", host_response)


if __name__ == "__main__":
    # asyncio.run(compare_requests())   # benchmark; run experiment_complexity1.py instead
    asyncio.run(test_direct_communication())