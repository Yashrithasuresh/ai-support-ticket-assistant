import hashlib
import json
from datetime import UTC, datetime
from uuid import uuid4

from sqlalchemy import func, or_, select, update
from sqlalchemy.exc import IntegrityError

from support.models import Message, Operation, RateBucket, Ticket, TicketEvent, now
from support.schemas import CreateTicket, ListArgs, UpdateTicket


class DeskError(Exception):
    """Safe message suitable for displaying to the user."""


def ticket_dict(ticket: Ticket) -> dict:
    return {
        "reference": ticket.reference,
        "title": ticket.title,
        "description": ticket.description,
        "requester": ticket.requester,
        "category": ticket.category,
        "priority": ticket.priority,
        "status": ticket.status,
        "version": ticket.version,
        "created_at": ticket.created_at.isoformat(),
        "updated_at": ticket.updated_at.isoformat(),
    }


class TicketService:
    def __init__(self, sessions, workspace: str):
        self.sessions = sessions
        self.workspace = workspace

    def _find(self, session, reference):
        ticket = session.scalar(select(Ticket).where(
            Ticket.workspace == self.workspace, Ticket.reference == reference.upper()
        ))
        if ticket is None:
            raise DeskError("Ticket not found in this workspace. Check the reference and try again.")
        return ticket

    def _mutation(self, request_id, payload, execute):
        operation_id = hashlib.sha256(f"{self.workspace}:{request_id}".encode()).hexdigest()
        digest = hashlib.sha256(json.dumps(payload, sort_keys=True).encode()).hexdigest()

        def saved(session):
            receipt = session.get(Operation, operation_id)
            if receipt:
                if receipt.payload_hash != digest:
                    raise DeskError("This request was already used for a different operation.")
                return receipt.result
            return None

        try:
            with self.sessions.begin() as session:
                existing = saved(session)
                if existing is not None:
                    return existing
                result = execute(session)
                session.add(Operation(id=operation_id, workspace=self.workspace,
                                      payload_hash=digest, result=result))
            return result
        except IntegrityError:
            with self.sessions() as session:
                existing = saved(session)
                if existing is not None:
                    return existing
            raise DeskError("A conflicting operation occurred. Please refresh and try again.") from None

    def create(self, data: CreateTicket, request_id: str, actor="Visitor") -> dict:
        def execute(session):
            ticket_id = uuid4().hex
            ticket = Ticket(id=ticket_id, reference=f"TKT-{ticket_id[:8].upper()}",
                            workspace=self.workspace, **data.model_dump())
            session.add(ticket)
            session.flush()
            session.add(TicketEvent(id=uuid4().hex, workspace=self.workspace,
                                    ticket_id=ticket.id, actor=actor, detail="Ticket created"))
            return ticket_dict(ticket)
        return self._mutation(request_id, {"create": data.model_dump()}, execute)

    def get(self, reference: str) -> dict:
        with self.sessions() as session:
            return ticket_dict(self._find(session, reference))

    def update(self, reference: str, changes: UpdateTicket, request_id: str,
               expected_version: int | None = None, actor="Visitor") -> dict:
        values = changes.model_dump(exclude_unset=True)
        if not values:
            raise DeskError("Choose at least one field to update.")

        def execute(session):
            ticket = self._find(session, reference)
            version = expected_version if expected_version is not None else ticket.version
            if ticket.version != version:
                raise DeskError("This ticket changed since you opened it. Refresh before saving.")
            differences = {key: value for key, value in values.items()
                           if getattr(ticket, key) != value}
            if not differences:
                return ticket_dict(ticket)
            detail = "; ".join(f"{key.replace('_', ' ').title()}: {getattr(ticket, key)} → {value}"
                               for key, value in differences.items() if key != "description")
            if "description" in differences:
                detail += ("; " if detail else "") + "Description updated"
            changed = session.execute(update(Ticket).where(
                Ticket.id == ticket.id, Ticket.workspace == self.workspace,
                Ticket.version == version
            ).values(**differences, version=version + 1, updated_at=now()))
            if changed.rowcount != 1:
                raise DeskError("Another update was saved first. Refresh and try again.")
            session.add(TicketEvent(id=uuid4().hex, workspace=self.workspace,
                                    ticket_id=ticket.id, actor=actor, detail=detail))
            session.flush()
            session.refresh(ticket)
            return ticket_dict(ticket)
        return self._mutation(request_id, {"update": reference.upper(), "changes": values,
                                          "version": expected_version}, execute)

    def list(self, filters: ListArgs | None = None, offset=0) -> tuple[list[dict], int]:
        filters = filters or ListArgs()
        clauses = [Ticket.workspace == self.workspace]
        if filters.status:
            clauses.append(Ticket.status == filters.status)
        if filters.priority:
            clauses.append(Ticket.priority == filters.priority)
        if filters.query:
            pattern = f"%{filters.query}%"
            clauses.append(or_(Ticket.title.ilike(pattern), Ticket.reference.ilike(pattern),
                               Ticket.requester.ilike(pattern)))
        with self.sessions() as session:
            total = session.scalar(select(func.count()).select_from(Ticket).where(*clauses))
            tickets = session.scalars(select(Ticket).where(*clauses).order_by(
                Ticket.updated_at.desc(), Ticket.id
            ).limit(filters.limit).offset(max(0, offset)))
            return [ticket_dict(ticket) for ticket in tickets], total

    def stats(self):
        with self.sessions() as session:
            statuses = dict(session.execute(select(Ticket.status, func.count()).where(
                Ticket.workspace == self.workspace).group_by(Ticket.status)).all())
            urgent = session.scalar(select(func.count()).select_from(Ticket).where(
                Ticket.workspace == self.workspace, Ticket.priority.in_(["High", "Urgent"]),
                Ticket.status.not_in(["Resolved", "Closed"])))
            return {"total": sum(statuses.values()), "active": sum(
                statuses.get(status, 0) for status in ["Open", "In progress", "Waiting"]),
                "resolved": statuses.get("Resolved", 0) + statuses.get("Closed", 0),
                "urgent": urgent, "statuses": statuses}

    def events(self, reference):
        with self.sessions() as session:
            ticket = self._find(session, reference)
            rows = session.scalars(select(TicketEvent).where(
                TicketEvent.workspace == self.workspace, TicketEvent.ticket_id == ticket.id
            ).order_by(TicketEvent.created_at.desc()).limit(100))
            return [{"actor": row.actor, "detail": row.detail,
                     "created_at": row.created_at.isoformat()} for row in rows]

    def consume(self, key: str, limit: int):
        """Atomic across workers. A failed provider request still consumes budget."""
        with self.sessions.begin() as session:
            row = session.execute(update(RateBucket).where(
                RateBucket.id == key, RateBucket.count < limit
            ).values(count=RateBucket.count + 1))
            if row.rowcount:
                return
            if session.get(RateBucket, key):
                raise DeskError("The chat request limit has been reached. Try again later; the ticket queue is still available.")
            try:
                with session.begin_nested():
                    session.add(RateBucket(id=key, count=1))
                    session.flush()
            except IntegrityError:
                row = session.execute(update(RateBucket).where(
                    RateBucket.id == key, RateBucket.count < limit
                ).values(count=RateBucket.count + 1))
                if not row.rowcount:
                    raise DeskError("The chat request limit has been reached. Please try later.") from None

    def reserve_chat(self, daily_limit, minute_limit):
        timestamp = datetime.now(UTC)
        self.consume(f"workspace:{self.workspace}:{timestamp:%Y%m%d%H%M}", minute_limit)
        self.consume(f"global:{timestamp:%Y%m%d}", daily_limit)

    def usage(self, conversation_id):
        with self.sessions() as session:
            messages = session.scalars(select(Message).where(
                Message.workspace == self.workspace, Message.conversation_id == conversation_id,
                Message.role == "assistant"))
            metadata = [message.meta for message in messages]
            return {"calls": sum(item.get("api_calls", 0) for item in metadata),
                    "tokens": sum(item.get("tokens", 0) for item in metadata)}
