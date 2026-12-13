# Assessment requirement review

The implemented application covers the mandatory support ticket assessment requirements. This review separates implementation and verification from the candidate's final submission action.

| Assessment requirement | Implementation and evidence | Status |
|---|---|---|
| Streamlit chatbot | Streamlit Assistant view in `app.py` | Complete |
| LLM tool/function calling | Groq-hosted `openai/gpt-oss-20b`; defined tools and validated dispatch in `support/chat.py` | Complete |
| Ticket creation | Validated `create_ticket` tool and transactional ticket service | Complete |
| Ticket retrieval | `get_ticket` and filtered `list_tickets` tools | Complete |
| Ticket updating | `update_ticket`, form editor, version checks, and activity history | Complete |
| Status tracking | Saved status, conversational retrieval, queue filters, and overview metrics | Complete |
| MongoDB or PostgreSQL | PostgreSQL hosted by Supabase; migrations applied through revision `0002` | Complete |
| Follow-up questions | Missing-field handling, persisted pending fields, and requester grounding | Complete |
| Simple dashboard showing records | Overview and searchable, paginated Ticket queue | Complete |
| Python and a supported LLM stack | Python, Streamlit, Groq-hosted GPT OSS, SQLAlchemy, and PostgreSQL | Complete |
| Actual database records | Read-only audit confirmed saved tickets and activity records in Supabase | Complete |
| Publicly deployed application URL | [Render application](https://ai-support-ticket-assistant-1xf1.onrender.com/) | Ready |
| GitHub source repository | [Public repository](https://github.com/Yashrithasuresh/ai-support-ticket-assistant) | Ready |
| README with setup and usage | Root README and `docs/DEPLOYMENT.md` | Complete |

Verification includes the actual Groq API workflow, browser form and chat interactions, workspace isolation checks, and a passing GitHub Actions suite with PostgreSQL. See [verification details](VERIFICATION.md).

The candidate must still submit the application and repository URLs through the recruitment team's requested channel. The specified deadline is 13 December 2026 at 7:30 PM IST. Repository publication does not establish that the recruitment team has received the submission.
