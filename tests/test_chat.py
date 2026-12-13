import json
from dataclasses import replace
from uuid import uuid4

import pytest

from support.chat import ChatController
from support.config import Settings
from support.llm import Completion
from support.service import DeskError

CONFIG = Settings("sqlite://", "test-key", "https://example.invalid/v1", "test-model", "development", "", 100, 10)


class FakeLLM:
    def __init__(self, responses):
        self.responses = iter(responses)
        self.calls = []

    def complete(self, messages, tools):
        self.calls.append(messages)
        response = next(self.responses)
        if isinstance(response, Exception):
            raise response
        return response


def operation(name, **arguments):
    return Completion("", [{"function": {"name": name, "arguments": json.dumps(arguments)}}], 80, 100)


def test_real_ticket_one_call_and_turn_deduplication(service):
    client = FakeLLM([operation("create_ticket", title="Sign-in error", description="I cannot sign into the dashboard.", requester="Alex")])
    controller = ChatController(service, client, CONFIG)
    conversation, request = uuid4().hex, uuid4().hex
    answer = controller.respond(conversation, "My name is Alex. Create a ticket", request)
    assert "Created **TKT-" in answer and service.list()[1] == 1
    assert controller.respond(conversation, "My name is Alex. Create a ticket", request) == answer
    assert len(client.calls) == 1 and service.usage(conversation)["calls"] == 1


def test_missing_fields_retained_for_followup(service):
    client = FakeLLM([operation("create_ticket", title="Sign-in error"), operation("create_ticket", title="Sign-in error", description="Sign-in fails on the dashboard.", requester="Alex")])
    controller = ChatController(service, client, CONFIG)
    conversation = uuid4().hex
    answer = controller.respond(conversation, "Create a sign-in ticket", uuid4().hex)
    assert "description" in answer and "requester" in answer
    assert controller.conversation(conversation)["arguments"]["title"] == "Sign-in error"
    assert service.list()[1] == 0
    controller.respond(conversation, "My name is Alex, sign-in fails on the dashboard", uuid4().hex)
    assert service.list()[1] == 1 and controller.conversation(conversation) == {}


def test_invented_requester_is_rejected_before_ticket_creation(service):
    client = FakeLLM([operation("create_ticket", title="Billing portal error", description="The billing portal does not load.", requester="Invented Person")])
    controller = ChatController(service, client, CONFIG)
    conversation = uuid4().hex
    answer = controller.respond(conversation, "The billing portal does not load. Create a ticket.", uuid4().hex)
    assert "name" in answer and service.list()[1] == 0
    assert "requester" not in controller.conversation(conversation)["arguments"]


def test_unknown_and_out_of_scope_tools(service):
    client = FakeLLM([operation("execute_sql", sql="DELETE FROM tickets"), operation("get_ticket", reference="TKT-1234ABCD")])
    controller = ChatController(service, client, CONFIG)
    conversation = uuid4().hex
    assert "unsupported" in controller.respond(conversation, "Delete records", uuid4().hex)
    assert "not found" in controller.respond(conversation, "Read another ticket", uuid4().hex)
    assert service.list()[1] == 0


def test_multiple_tools_rejected_before_write(service):
    response = operation("create_ticket", title="Valid title", description="A sufficiently detailed issue", requester="Alex")
    response.tool_calls *= 2
    controller = ChatController(service, FakeLLM([response]), CONFIG)
    assert "one ticket operation" in controller.respond(uuid4().hex, "Create two tickets", uuid4().hex)
    assert service.list()[1] == 0


def test_provider_failure_does_not_create_ticket(service):
    controller = ChatController(service, FakeLLM([DeskError("Provider is unavailable")]), CONFIG)
    assert "unavailable" in controller.respond(uuid4().hex, "Create a ticket", uuid4().hex)
    assert service.list()[1] == 0


def test_no_key_no_provider_call(service):
    client = FakeLLM([])
    controller = ChatController(service, client, replace(CONFIG, api_key=""))
    assert "API key" in controller.respond(uuid4().hex, "Create a ticket", uuid4().hex)
    assert client.calls == []


def test_cancel_consumes_no_api_call(service):
    client = FakeLLM([operation("create_ticket", title="Sign-in issue")])
    controller = ChatController(service, client, CONFIG)
    conversation = uuid4().hex
    controller.respond(conversation, "Create a ticket", uuid4().hex)
    assert "cancelled" in controller.respond(conversation, "Cancel", uuid4().hex)
    assert len(client.calls) == 1 and controller.conversation(conversation) == {}


def test_cross_workspace_conversation_rejected(service):
    from support.models import Conversation
    conversation = uuid4().hex
    with service.sessions.begin() as session:
        session.add(Conversation(id=conversation, workspace="another-workspace"))
    with pytest.raises(DeskError, match="another workspace"):
        ChatController(service, FakeLLM([]), CONFIG).respond(conversation, "Hello", uuid4().hex)


def test_chat_get_search_and_update_use_saved_records(service):
    from support.schemas import CreateTicket
    ticket = service.create(CreateTicket(title="Portal is unavailable", description="The portal returns a server error.", requester="Alex"), "create")
    reference = ticket["reference"]
    client = FakeLLM([operation("get_ticket", reference=reference), operation("list_tickets", status="Open"),
                      operation("update_ticket", reference=reference, changes={"status": "Resolved"})])
    controller = ChatController(service, client, CONFIG)
    conversation = uuid4().hex
    assert "Portal is unavailable" in controller.respond(conversation, f"Show {reference}", uuid4().hex)
    assert "Found **1**" in controller.respond(conversation, "List open tickets", uuid4().hex)
    assert "Resolved" in controller.respond(conversation, f"Resolve {reference}", uuid4().hex)
    assert service.get(reference)["status"] == "Resolved" and len(client.calls) == 3
