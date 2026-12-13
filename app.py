import csv
import hashlib
import hmac
import io
import logging
import os
from datetime import datetime
from html import escape
from uuid import uuid4

import streamlit as st
from dotenv import load_dotenv
from pydantic import ValidationError
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from support.chat import ChatController
from support.config import settings
from support.database import initialize_development, make_engine, session_factory
from support.llm import LLMClient
from support.schemas import CATEGORIES, PRIORITIES, STATUSES, CreateTicket, ListArgs, UpdateTicket
from support.service import DeskError, TicketService
from support.ui import empty_state, inject_style, page_header, ticket_row

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
st.set_page_config(page_title="Support Desk | Operations", page_icon=":material/support_agent:", layout="wide")
inject_style()
load_dotenv()

# Native OIDC is optional for the public assessment demo, and fail-closed when enabled.
auth_mode = os.getenv("AUTH_MODE", "demo")
if auth_mode not in {"demo", "oidc"}:
    st.error("AUTH_MODE must be demo or oidc.")
    st.stop()
if auth_mode == "oidc" and not st.user.get("is_logged_in", False):
    page_header("Sign in", "Your support workspace.", "Sign in to create and manage your support requests.")
    if st.button("Sign in", type="primary"):
        st.login()
    st.stop()


@st.cache_resource
def resources():
    config = settings()
    engine = make_engine(config.database_url)
    if config.environment != "production":
        initialize_development(engine)
    with engine.connect() as connection:
        connection.execute(text("SELECT 1 FROM tickets LIMIT 1"))
    return config, session_factory(engine), LLMClient(config)


try:
    config, sessions, llm = resources()
except (SQLAlchemyError, ValueError):
    st.title("Support Desk")
    st.error("The workspace database is not ready.")
    st.info("Check DATABASE_URL and run `alembic upgrade head`. Production requires PostgreSQL. See the README for setup steps.")
    st.stop()

if "workspace" not in st.session_state:
    st.session_state.workspace = uuid4().hex
    st.session_state.conversation = uuid4().hex
    st.session_state.team = False

if auth_mode == "oidc" and not st.session_state.team:
    subject = st.user.get("sub")
    issuer = st.user.get("iss")
    if not subject or not issuer:
        st.error("Your identity provider did not return a valid user identity.")
        st.stop()
    st.session_state.workspace = hashlib.sha256(f"{issuer}:{subject}".encode()).hexdigest()

service = TicketService(sessions, st.session_state.workspace)
chat = ChatController(service, llm, config)


def switch_workspace(workspace, team):
    # Clear widget state too, so data and drafts cannot cross workspace boundaries.
    for key in list(st.session_state):
        del st.session_state[key]
    st.session_state.update(workspace=workspace, conversation=uuid4().hex, team=team)


def show_error(error):
    if isinstance(error, ValidationError):
        st.error("Please check: " + "; ".join(
            f"{'.'.join(str(part) for part in item['loc'])}: {item['msg']}"
            for item in error.errors()))
    elif isinstance(error, DeskError):
        st.error(str(error))
    else:
        logging.getLogger(__name__).warning("database_operation_failed")
        st.error("We couldn't complete that database operation. Please refresh and try again.")


@st.dialog("Create a support ticket", width="large")
def create_dialog():
    st.caption("Give the team enough detail to understand and resolve your issue.")
    if "create_request" not in st.session_state:
        st.session_state.create_request = uuid4().hex
    with st.form("create_ticket_form"):
        title = st.text_input("Subject", max_chars=160, placeholder="A short summary of the issue")
        description = st.text_area("Description", height=140, max_chars=8000,
                                   placeholder="What happened, what did you expect, and when did it start?")
        requester = st.text_input("Requester name", max_chars=100, placeholder="Your name")
        left, right = st.columns(2)
        category = left.selectbox("Category", CATEGORIES)
        priority = right.selectbox("Priority", PRIORITIES, index=1)
        submitted = st.form_submit_button("Create ticket", type="primary", use_container_width=True)
    if submitted:
        try:
            ticket = service.create(CreateTicket(title=title, description=description,
                requester=requester, category=category, priority=priority),
                st.session_state.create_request, "Ticket form")
            st.session_state.flash = f"Created {ticket['reference']}. Your ticket is saved."
            del st.session_state.create_request
            st.rerun()
        except (DeskError, ValidationError, SQLAlchemyError) as error:
            show_error(error)


@st.dialog("Ticket details", width="large")
def ticket_dialog(reference):
    try:
        ticket = service.get(reference)
        snapshot_key = f"snapshot_{reference}"
        if snapshot_key not in st.session_state:
            st.session_state[snapshot_key] = ticket
        snapshot = st.session_state[snapshot_key]
        st.caption(reference)
        st.subheader(ticket["title"])
        st.text(ticket["description"])
        st.caption(f"Requested by {ticket['requester']} · {ticket['category']} · Updated {ticket['updated_at'][:16].replace('T', ' ')} UTC")
        edit, activity = st.tabs(["Edit ticket", "Activity"])
        with edit:
            if snapshot["version"] != ticket["version"]:
                st.warning("This ticket was updated elsewhere. Refresh the form before saving.")
            if st.button("Refresh form", key=f"refresh_{reference}"):
                for key in list(st.session_state):
                    if key.startswith(f"edit_{reference}_") or key == snapshot_key:
                        del st.session_state[key]
                st.rerun(scope="fragment")
            with st.form(f"edit_{reference}"):
                title = st.text_input("Subject", value=snapshot["title"], max_chars=160, key=f"edit_{reference}_title")
                description = st.text_area("Description", value=snapshot["description"], max_chars=8000, key=f"edit_{reference}_description")
                requester = st.text_input("Requester", value=snapshot["requester"], max_chars=100, key=f"edit_{reference}_requester")
                c1, c2, c3 = st.columns(3)
                status = c1.selectbox("Status", STATUSES, index=STATUSES.index(snapshot["status"]), key=f"edit_{reference}_status")
                priority = c2.selectbox("Priority", PRIORITIES, index=PRIORITIES.index(snapshot["priority"]), key=f"edit_{reference}_priority")
                category = c3.selectbox("Category", CATEGORIES, index=CATEGORIES.index(snapshot["category"]), key=f"edit_{reference}_category")
                save = st.form_submit_button("Save changes", type="primary", use_container_width=True)
            if save:
                updated = service.update(reference, UpdateTicket(title=title, description=description,
                    requester=requester, status=status, priority=priority, category=category),
                    uuid4().hex, snapshot["version"], "Ticket form")
                st.session_state.flash = f"Saved {updated['reference']}."
                del st.session_state[snapshot_key]
                st.rerun()
        with activity:
            for event in service.events(reference):
                st.markdown(f'<div class="timeline"><strong>{escape(event["actor"])}</strong><p>{escape(event["detail"])}</p><span>{escape(event["created_at"][:19].replace("T", " "))} UTC</span></div>', unsafe_allow_html=True)
    except (DeskError, ValidationError, SQLAlchemyError) as error:
        show_error(error)


with st.sidebar:
    st.markdown('<div class="brand"><div class="brand-mark">S</div><div><div class="brand-name">Support Desk</div><div class="brand-sub">SERVICE OPERATIONS</div></div></div>', unsafe_allow_html=True)
    st.caption("WORKSPACE")
    view = st.radio("Navigation", ["Overview", "Ticket queue", "Assistant", "Workspace guide"],
                    label_visibility="collapsed")
    st.divider()
    st.caption("TEAM ACCESS" if st.session_state.team else "YOUR DEMO WORKSPACE")
    st.markdown("Shared team workspace" if st.session_state.team else "Your account workspace" if auth_mode == "oidc" else "Private to this session")
    st.caption("Team members share tickets." if st.session_state.team else "Your requests are available whenever you sign in." if auth_mode == "oidc" else "Create real tickets and try the workflow. Keep this browser session open to retain access.")
    if auth_mode == "oidc" and st.button("Sign out", use_container_width=True):
        st.logout()
    if config.team_key and not st.session_state.team:
        with st.expander("Open team workspace"):
            with st.form("team_login"):
                entered = st.text_input("Team access key", type="password")
                sign_in = st.form_submit_button("Open workspace")
            if sign_in:
                try:
                    service.consume(f"login:{st.session_state.workspace}:{datetime.now():%Y%m%d%H%M}", 5)
                    if hmac.compare_digest(entered.encode(), config.team_key.encode()):
                        switch_workspace(hashlib.sha256(config.team_key.encode()).hexdigest(), True)
                        st.rerun()
                    else:
                        st.error("The access key is incorrect.")
                except DeskError as error:
                    show_error(error)
    if st.session_state.team and st.button("Leave team workspace", use_container_width=True):
        switch_workspace(uuid4().hex, False)
        st.rerun()
    st.divider()
    st.caption("SYSTEM")
    st.caption("● Database connected")
    st.caption("● Assistant ready" if config.api_key else "○ Assistant needs configuration")
    st.caption("SUPPORT DESK  /  V1.0")

if "flash" in st.session_state:
    st.success(st.session_state.pop("flash"))


def overview():
    title, action = st.columns([4, 1], vertical_alignment="center")
    with title:
        page_header("Overview", "A clear view of your support.", "Track incoming requests, see what needs attention, and keep work moving.")
    if action.button("＋ New ticket", type="primary", use_container_width=True):
        create_dialog()
    stats = service.stats()
    for column, label, value in zip(st.columns(4), ["Total tickets", "Active requests", "High priority", "Resolved & closed"],
                                   [stats["total"], stats["active"], stats["urgent"], stats["resolved"]], strict=True):
        column.metric(label, value)
    st.write("")
    left, right = st.columns([1.9, 1], gap="large")
    with left, st.container(border=True):
        st.subheader("Recently updated")
        st.caption("Latest activity across your workspace")
        tickets, _ = service.list(ListArgs(limit=5))
        if tickets:
            for ticket in tickets:
                ticket_row(ticket)
            chosen = st.selectbox("Open a ticket", [row["reference"] for row in tickets], key="overview_ticket")
            if st.button("View details", key="overview_details"):
                st.session_state.pop(f"snapshot_{chosen}", None)
                ticket_dialog(chosen)
        else:
            empty_state("Your queue starts here", "Create your first ticket or describe an issue to the assistant. Every request will appear here.")
    with right:
        with st.container(border=True):
            st.subheader("Queue by status")
            st.caption("Current distribution · live records")
            if stats["total"]:
                st.bar_chart({"Status": STATUSES, "Tickets": [stats["statuses"].get(s, 0) for s in STATUSES]},
                             x="Status", y="Tickets", color="#087F8C", horizontal=True, height=245)
            else:
                st.caption("Status distribution appears when you create a ticket.")
        with st.container(border=True):
            st.subheader("One conversation. Less admin.")
            st.write("Describe the issue in your own words. The assistant collects the details and saves your ticket.")
            st.caption("Create · Find · Update · Track")


def export_csv(tickets):
    output = io.StringIO()
    fields = ["reference", "title", "description", "requester", "status", "priority", "category", "created_at", "updated_at"]
    writer = csv.DictWriter(output, fieldnames=fields, extrasaction="ignore")
    writer.writeheader()
    # Prevent spreadsheet formula execution in exported user-provided fields.
    for ticket in tickets:
        writer.writerow({key: ("'" + str(value) if str(value).lstrip().startswith(("=", "+", "-", "@")) else value)
                         for key, value in ticket.items() if key in fields})
    return output.getvalue()


def queue():
    title, action = st.columns([4, 1], vertical_alignment="center")
    with title:
        page_header("Tickets", "Ticket queue", "Find the right request, review its history, and move it forward.")
    if action.button("＋ New ticket", type="primary", use_container_width=True):
        create_dialog()
    c1, c2, c3 = st.columns([2, 1, 1])
    query = c1.text_input("Search tickets", placeholder="Reference, subject, or requester")
    status = c2.selectbox("Status", ["All statuses", *STATUSES])
    priority = c3.selectbox("Priority", ["All priorities", *PRIORITIES])
    filters = ListArgs(query=query, status=None if status == "All statuses" else status,
                       priority=None if priority == "All priorities" else priority, limit=25)
    signature = (query, status, priority)
    if st.session_state.get("queue_filter") != signature:
        st.session_state.queue_filter, st.session_state.queue_page = signature, 0
    page = st.session_state.get("queue_page", 0)
    tickets, total = service.list(filters, page * 25)
    st.caption(f"{total} matching ticket{'s' if total != 1 else ''} · Updated most recently first")
    if not tickets:
        with st.container(border=True):
            empty_state("No tickets to show", "Try a different search or create a new support request.")
        return
    rows = [{"Reference": t["reference"], "Subject": t["title"], "Status": t["status"],
             "Priority": t["priority"], "Category": t["category"], "Requester": t["requester"],
             "Updated (UTC)": t["updated_at"][:16].replace("T", " ")} for t in tickets]
    st.dataframe(rows, hide_index=True, use_container_width=True,
                 column_config={"Subject": st.column_config.TextColumn(width="large")})
    prev, label, nxt, download = st.columns([1, 2, 1, 2])
    if prev.button("← Previous", disabled=page == 0):
        st.session_state.queue_page = page - 1
        st.rerun()
    label.caption(f"Page {page + 1} of {max(1, (total + 24) // 25)}")
    if nxt.button("Next →", disabled=(page + 1) * 25 >= total):
        st.session_state.queue_page = page + 1
        st.rerun()
    download.download_button("Export this page", export_csv(tickets), "support-tickets.csv", "text/csv", use_container_width=True)
    st.divider()
    select, open_button = st.columns([3, 1], vertical_alignment="bottom")
    reference = select.selectbox("Ticket details", [t["reference"] for t in tickets],
                                format_func=lambda ref: next(f"{t['reference']} · {t['title']}" for t in tickets if t["reference"] == ref))
    if open_button.button("Open ticket", type="primary", use_container_width=True):
        st.session_state.pop(f"snapshot_{reference}", None)
        ticket_dialog(reference)


def assistant():
    page_header("Assistant", "Let’s take care of it.", "Create, find, update, and track tickets in plain language.")
    main, side = st.columns([3, 1], gap="large")
    with side:
        with st.container(border=True):
            st.subheader("Conversation")
            usage = service.usage(st.session_state.conversation)
            st.caption(f"{usage['calls']} API calls · {usage['tokens']:,} tokens")
            st.caption("Routine confirmations are generated from saved records.")
            if st.button("New conversation", use_container_width=True):
                st.session_state.conversation = uuid4().hex
                st.rerun()
        st.caption("Avoid sharing passwords, API keys, or payment information in tickets.")
        if not config.api_key:
            st.info("The assistant needs configuration. You can still manage tickets in the ticket queue.")
    with main:
        chat.conversation(st.session_state.conversation)
        history = chat.history(st.session_state.conversation)
        suggestion = None
        if not history:
            st.markdown('<div class="assistant-intro"><h2>How can I help today?</h2><p>Describe your issue, ask about an existing ticket, or tell me what needs to change.</p></div>', unsafe_allow_html=True)
            for label, prompt in [("Create a support request", "I need to create a support ticket."),
                                  ("Show my open tickets", "Show my open tickets."),
                                  ("Track a ticket", "I want to check the status of a ticket.")]:
                if st.button(label, key=f"suggest_{label}", use_container_width=True, disabled=not config.api_key):
                    suggestion = prompt
        for message in history:
            with st.chat_message(message["role"], avatar=":material/support_agent:" if message["role"] == "assistant" else None):
                st.markdown(message["content"])
                if message["role"] == "assistant" and message["meta"].get("latency_ms"):
                    st.caption(f"{message['meta']['latency_ms'] / 1000:.1f}s · {message['meta'].get('tokens', 0)} tokens")
        prompt = st.chat_input("Describe an issue or ask about a ticket…", max_chars=2000, disabled=not config.api_key)
        if prompt or suggestion:
            message = prompt or suggestion
            with st.chat_message("user"):
                st.write(message)
            with st.spinner("Working on your request…"):
                try:
                    chat.respond(st.session_state.conversation, message, uuid4().hex)
                    st.rerun()
                except (DeskError, SQLAlchemyError) as error:
                    show_error(error)


def guide():
    page_header("Guide", "A workspace that keeps things simple.", "Everything you need to create, track, and resolve a support request.")
    left, right = st.columns(2, gap="large")
    with left, st.container(border=True):
        st.subheader("Working with tickets")
        st.markdown("**Create** a request using New ticket or the assistant. Include a subject, description, and requester name.\n\n**Find** requests by reference, subject, or requester in the queue.\n\n**Update** the status, priority, category, or details. Every saved change appears in Activity.\n\n**Export** the current queue page as a CSV file.")
    with right, st.container(border=True):
        st.subheader("Status guide")
        for status, explanation in [("Open", "Received and ready for review."), ("In progress", "Actively being worked on."),
                                     ("Waiting", "Pending information or another action."), ("Resolved", "A solution has been provided."),
                                     ("Closed", "The request is complete.")]:
            st.markdown(f"**{status}** — {explanation}")
    st.subheader("Example conversations")
    st.code('Create a ticket: I cannot access the billing portal. My name is Alex.\nShow my high-priority open tickets.\nWhat is the status of TKT-1234ABCD?\nSet TKT-1234ABCD to In progress.\nCancel', language=None)
    st.caption("References above are illustrative. Use references from your own saved tickets.")
    st.subheader("Your workspace")
    st.write("Signed-in account workspaces remain available across sessions. In demo mode, tickets are isolated to this browser session; opening a new session creates a different workspace. An optional team access key opens a shared workspace.")


try:
    {"Overview": overview, "Ticket queue": queue, "Assistant": assistant, "Workspace guide": guide}[view]()
except (DeskError, ValidationError, SQLAlchemyError) as error:
    show_error(error)
