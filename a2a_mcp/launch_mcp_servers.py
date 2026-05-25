"""
Launch all 7 MCP servers in background threads from a single process.

Mirrors main.py's pattern but for MCP endpoints (port 12000-12006).
Each MCP server is a standalone FastAPI app whose `app` object lives
in the agent's model_context.py / mcp_server.py file.

Usage:
    python launch_mcp_servers.py
    # leave it running; Ctrl-C stops all 7
"""

import importlib
import os
import sys
import threading
import time

import uvicorn

# Make the agents/ package importable
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

# (module path, attribute name, port, friendly label)
MCP_SERVERS = [
    ("agents.Email_Reciever_Agent.model_context",     "app", 12000, "Email Receiver MCP"),
    ("agents.Email_categorizer_agent.model_context",  "app", 12001, "Email Categorizer MCP"),
    ("agents.credit_application_agent.model_context", "app", 12002, "Credit Application MCP"),
    ("agents.fraud_agent.mode_context",               "app", 12003, "Fraud Reporting MCP"),
    ("agents.faq_agent.model_context",                "app", 12004, "FAQ MCP"),
    ("agents.loan_inquiry_agent.mcp_server",          "app", 12005, "Loan Inquiry MCP"),
    ("agents.banking_support_agent.mcp_server",       "app", 12006, "Banking Support MCP"),
]


def serve_in_thread(module_path: str, attr: str, port: int, label: str) -> threading.Thread:
    """Import the FastAPI app and serve it on `port` in a daemon thread."""
    def _run():
        try:
            print(f"🚀 Starting {label} on port {port}...")
            module = importlib.import_module(module_path)
            app = getattr(module, attr)
            # log_level=warning keeps the console quiet when the experiment hammers them
            uvicorn.run(app, host="127.0.0.1", port=port, log_level="warning")
        except Exception as e:
            print(f"❌ {label} (port {port}) failed: {type(e).__name__}: {e}")

    t = threading.Thread(target=_run, daemon=True, name=label)
    t.start()
    return t


def main() -> None:
    print("=" * 60)
    print("Launching 7 MCP servers (ports 12000-12006)")
    print("=" * 60)

    threads = [serve_in_thread(*entry) for entry in MCP_SERVERS]

    # Poll each port until it answers, up to PER_PORT_DEADLINE seconds.
    # Slow first-import (LiteLLM, google-adk) can take 20+s on cold start.
    import requests
    PER_PORT_DEADLINE = 60
    POLL_INTERVAL = 1.0

    print("\nWaiting for MCP servers to bind (up to "
          f"{PER_PORT_DEADLINE}s each)...")

    print("\nHealth check:")
    all_ok = True
    for _, _, port, label in MCP_SERVERS:
        deadline = time.time() + PER_PORT_DEADLINE
        last_err = None
        ok = False
        elapsed = 0.0
        while time.time() < deadline:
            t0 = time.time()
            try:
                r = requests.get(
                    f"http://localhost:{port}/.well-known/model-context.json",
                    timeout=2,
                )
                if r.status_code == 200:
                    elapsed = time.time() - t0
                    ok = True
                    break
                last_err = f"HTTP {r.status_code}"
            except Exception as e:
                last_err = f"{type(e).__name__}"
            time.sleep(POLL_INTERVAL)

        if ok:
            print(f"  ✅ {label:30} port {port}  HTTP 200")
        else:
            print(f"  ❌ {label:30} port {port}  {last_err} after "
                  f"{PER_PORT_DEADLINE}s")
            all_ok = False

    print("=" * 60)
    if all_ok:
        print("All 7 MCP servers are up. Leave this process running.")
        print("Ctrl-C to stop them all.")
    else:
        print("Some MCP servers failed — see errors above.")
    print("=" * 60)

    # Keep the main thread alive so daemon servers keep serving
    try:
        while True:
            time.sleep(60)
    except KeyboardInterrupt:
        print("\nShutting down.")


if __name__ == "__main__":
    main()
