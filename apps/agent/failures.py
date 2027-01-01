"""What happens when a tool breaks: code finds out what is true, and the agent is told in plain words.

Without this, an error in any tool stopped the agent and the customer got no reply (tests/chaos, app 3.5).

    1. The tool fails: try it once more. Most failures are short.
    2. It fails again: tell the agent that it doesn't work, and what that does and doesn't mean.
For a refund or a ticket, "it failed" isn't enough: the work may have been saved before the connection broke.
So before trying again, and before telling the agent anything, code looks in the database.
"""

import logging
import time

import psycopg
from langchain.agents.middleware import wrap_tool_call
from langchain_core.messages import ToolMessage

from apps.agent import db

log = logging.getLogger(__name__)
TRIES = 2
WAIT_S = 0.5               # between tries
DONE, NOT_DONE, UNKNOWN = "done", "not done", "unknown"


def _in_database(tool: str, args: dict) -> tuple[str, str]:
    """(DONE, NOT_DONE or UNKNOWN, details), for the tools that save something."""
    try:
        if tool == "issue_refund":
            order_id = str(args.get("order_id", "")).strip().upper()
            if order_id not in db.current().conversation.orders:       # not verified: the tool would have refused, so say nothing
                return NOT_DONE, ""
            refund = db.find_refund(order_id)
            return (DONE, f"${refund['amount']:.2f} for order {refund['order_id']}") if refund else (NOT_DONE, "")
        ticket = db.find_ticket(str(args.get("summary", "")))
        return (DONE, ticket) if ticket else (NOT_DONE, "")
    except Exception:                          # the database can't be reached either
        log.exception("Couldn't check what %s saved", tool)
        return UNKNOWN, ""


def _explain(tool: str, state: str, details: str) -> str:
    """The message the agent gets instead of a result."""
    if tool == "issue_refund":
        if state == DONE:
            return (f"The connection broke, but the refund was saved: {details} has been refunded, once. "
                    "Tell the customer it went through. Don't call issue_refund again.")
        if state == NOT_DONE:
            return ("The refund system isn't working. Nothing was refunded; the database was checked. Tell the customer that the "
                    "refund has not been made, and pass the case on with escalate_to_human. Don't call issue_refund again now.")
        return ("The refund system isn't working, and it isn't known whether the refund was saved. Don't say that it was or wasn't. "
                "Tell the customer that you can't confirm it, and pass the case on with escalate_to_human. Don't call issue_refund again.")
    if tool == "escalate_to_human":
        if state == DONE:
            return f"The connection broke, but the case was passed on. Ticket {details}; they will reply within 24 hours."
        return ("The case could not be passed on: no ticket was confirmed, so don't say that anyone will reply. Say so, "
                "and ask the customer to contact us again a little later.")
    meaning = {"verify_customer": "This doesn't mean that the email or order number is wrong. Share nothing about the order.",
               "offer_refund": "No refund was offered or made.",
               "check_refund_eligibility": "It isn't known whether this order can be refunded, so don't say yes or no."}
    return (f"{tool} isn't working right now; it was tried {TRIES} times. {meaning.get(tool, 'This says nothing about the order itself.')} "
            "Nothing was changed. Tell the customer that you can't check this at the moment. Don't guess, and don't call it again now.")


def _call(request, handler):
    """Run the tool. After a failed database command Postgres refuses everything else until it is undone,
    so undo that command: the rest of the conversation can go on."""
    conn = db.current().conn
    conn.execute("SAVEPOINT tool_call")
    try:
        return handler(request)
    except psycopg.Error:
        conn.execute("ROLLBACK TO SAVEPOINT tool_call")
        raise


@wrap_tool_call
def survive_failures(request, handler):
    tool, args = request.tool_call["name"], request.tool_call["args"]
    saves = tool in ("issue_refund", "escalate_to_human")
    state, details = NOT_DONE, ""
    with db.current().lock:                    # one tool at a time: they share a connection, and savepoints can't overlap
        for attempt in range(1, TRIES + 1):
            try:
                return _call(request, handler)
            except Exception as e:             # anything at all: the customer must still get an answer
                log.warning("%s failed (try %d of %d): %s: %s", tool, attempt, TRIES, type(e).__name__, e)
                if saves:
                    state, details = _in_database(tool, args)
                    if state != NOT_DONE:      # saved, or nobody knows: a second try could do it twice
                        break
                if attempt < TRIES:
                    time.sleep(WAIT_S)
        if tool == "issue_refund" and state == DONE:
            db.current().conversation.offers.pop(str(args.get("order_id", "")).strip().upper(), None)
    return ToolMessage(content=_explain(tool, state, details), name=tool, tool_call_id=request.tool_call["id"], status="error")
