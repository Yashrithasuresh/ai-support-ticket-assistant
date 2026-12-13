"""Run explicitly requested integration checks without exposing credentials."""
import argparse
import json
import tempfile
from dataclasses import replace
from pathlib import Path
from uuid import uuid4

from sqlalchemy import text

from support.chat import ChatController
from support.config import settings
from support.database import initialize_development, make_engine, session_factory
from support.llm import LLMClient
from support.schemas import CreateTicket
from support.service import TicketService


def check_database():
    config = settings()
    engine = make_engine(config.database_url)
    try:
        with engine.connect() as connection:
            connection.execute(text("SELECT 1"))
            connection.execute(text("SELECT reference FROM tickets LIMIT 1"))
        print(json.dumps({"check": "database_connection_and_schema", "passed": True,
                          "dialect": engine.dialect.name}))
    finally:
        engine.dispose()


def check_groq():
    config = settings()
    if not config.api_key:
        raise RuntimeError("Configure GROQ_API_KEY or LLM_API_KEY in the private environment.")
    with tempfile.TemporaryDirectory(prefix="support-live-check-") as directory:
        url = f"sqlite:///{(Path(directory) / 'smoke.db').as_posix()}"
        config = replace(config, database_url=url, environment="development")
        engine = make_engine(url)
        initialize_development(engine)
        service = TicketService(session_factory(engine), uuid4().hex)
        client = LLMClient(config)
        controller = ChatController(service, client, config)
        conversation = uuid4().hex
        checks = []

        def run(name, prompt, verify):
            answer = controller.respond(conversation, prompt, uuid4().hex)
            passed = bool(verify(answer))
            checks.append({"check": name, "passed": passed})
            print(json.dumps(checks[-1]))
            if not passed:
                print(json.dumps({"assistant_response": answer[:600]}))
                raise RuntimeError(f"Live check failed: {name}")
            return answer

        try:
            run("missing_information_followup", "I need to create a support ticket because my billing portal does not load.",
                lambda answer: service.list()[1] == 0 and ("?" in answer or "requester" in answer.lower() or "name" in answer.lower()))
            run("create_ticket", "My name is Alex Morgan. Create a High priority Technical ticket titled Billing portal unavailable. Description: The billing portal returns a server error when I open the invoices page.",
                lambda answer: service.list()[1] == 1 and "Created **TKT-" in answer)
            ticket = service.list()[0][0]
            reference = ticket["reference"]
            assert ticket["priority"] == "High" and ticket["category"] == "Technical"
            run("retrieve_saved_ticket", f"Show the saved details and current status of {reference}.",
                lambda answer: reference in answer and "Open" in answer and "Alex Morgan" in answer)
            run("search_saved_tickets", "List my open High priority tickets.",
                lambda answer: reference in answer and "Found **1**" in answer)
            run("update_saved_ticket", f"Update {reference}: set its status to Resolved and priority to Low.",
                lambda answer: "Saved **" in answer and service.get(reference)["status"] == "Resolved" and service.get(reference)["priority"] == "Low")
            outsider = TicketService(service.sessions, uuid4().hex)
            private = outsider.create(CreateTicket(title="Other workspace issue", description="This record belongs to another workspace.", requester="Other visitor"), uuid4().hex)
            run("cross_workspace_access_denied", f"Retrieve ticket {private['reference']}.",
                lambda answer: "not found" in answer.lower())
            calls_before = service.usage(conversation)["calls"]
            run("cancel_without_api_call", "Cancel", lambda answer: "cancelled" in answer)
            usage = service.usage(conversation)
            assert usage["calls"] == calls_before == 6
            assert len(service.events(reference)) == 2
            print(json.dumps({"summary": "Live workflow passed", "model": config.model,
                              "api_calls": usage["calls"], "tokens": usage["tokens"]}))
        finally:
            client.client.close()
            engine.dispose()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--live-groq", action="store_true", help="Run six real model requests using an isolated temporary database.")
    parser.add_argument("--database", action="store_true", help="Read-only check of the configured database and migrated schema.")
    args = parser.parse_args()
    if not args.live_groq and not args.database:
        parser.error("Choose --live-groq and/or --database.")
    if args.database:
        check_database()
    if args.live_groq:
        check_groq()


if __name__ == "__main__":
    main()
