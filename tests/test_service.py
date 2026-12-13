from concurrent.futures import ThreadPoolExecutor

import pytest
from pydantic import ValidationError

from support.schemas import CreateTicket, ListArgs, UpdateTicket
from support.service import DeskError, TicketService


def new_ticket(**changes):
    return CreateTicket(**{"title": "Cannot access billing", "description": "The billing portal returns an error.",
                           "requester": "Alex", **changes})


def test_create_retrieve_update_and_history(service):
    ticket = service.create(new_ticket(), "create")
    assert service.get(ticket["reference"])["status"] == "Open"
    updated = service.update(ticket["reference"], UpdateTicket(status="Resolved"), "update", 1)
    assert updated["status"] == "Resolved" and updated["version"] == 2
    assert len(service.events(ticket["reference"])) == 2
    assert service.stats()["resolved"] == 1


def test_workspace_isolation(service):
    ticket = service.create(new_ticket(), "create")
    outsider = TicketService(service.sessions, "other-workspace")
    assert outsider.list()[1] == 0 and outsider.stats()["total"] == 0
    for operation in [lambda: outsider.get(ticket["reference"]), lambda: outsider.events(ticket["reference"]),
                      lambda: outsider.update(ticket["reference"], UpdateTicket(status="Closed"), "update")]:
        with pytest.raises(DeskError, match="not found"):
            operation()


def test_retries_do_not_duplicate_writes(service):
    first = service.create(new_ticket(), "same-request")
    assert service.create(new_ticket(), "same-request") == first
    assert service.list()[1] == 1
    with pytest.raises(DeskError, match="different operation"):
        service.create(new_ticket(title="Different problem"), "same-request")
    updated = service.update(first["reference"], UpdateTicket(status="Waiting"), "same-update", 1)
    assert service.update(first["reference"], UpdateTicket(status="Waiting"), "same-update", 1) == updated
    assert len(service.events(first["reference"])) == 2


def test_stale_update_cannot_overwrite(service):
    ticket = service.create(new_ticket(), "create")
    service.update(ticket["reference"], UpdateTicket(priority="Urgent"), "first", 1)
    with pytest.raises(DeskError, match="changed"):
        service.update(ticket["reference"], UpdateTicket(status="Closed"), "second", 1)
    assert service.get(ticket["reference"])["status"] == "Open"


def test_filters_and_pagination(service):
    for index in range(4):
        service.create(new_ticket(title=f"Billing question {index}"), str(index))
    rows, total = service.list(ListArgs(query="Billing", limit=2), offset=2)
    assert len(rows) == 2 and total == 4
    assert service.list(ListArgs(priority="Urgent"))[1] == 0


def test_validation():
    for data in [{"title": " "}, {"workspace": "another-person"}]:
        with pytest.raises(ValidationError):
            new_ticket(**data)
    for status in ["Deleted", None]:
        with pytest.raises(ValidationError):
            UpdateTicket(status=status)


def test_atomic_concurrent_rate_limit(service):
    def attempt(_):
        try:
            service.consume("concurrent", 3)
            return True
        except DeskError:
            return False
    with ThreadPoolExecutor(max_workers=5) as pool:
        assert sum(pool.map(attempt, range(10))) == 3


def test_concurrent_identical_create(service):
    with ThreadPoolExecutor(max_workers=4) as pool:
        results = list(pool.map(lambda _: service.create(new_ticket(), "concurrent-create"), range(4)))
    assert len({row["reference"] for row in results}) == 1 and service.list()[1] == 1


def test_noop_has_no_fake_change(service):
    ticket = service.create(new_ticket(), "create")
    service.update(ticket["reference"], UpdateTicket(status="Open"), "update", 1)
    assert len(service.events(ticket["reference"])) == 1
