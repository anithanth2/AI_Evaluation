"""A broken tool must not stop the agent, and the agent must be told what really happened.

The real middleware, tools and Postgres; only Claude is replaced, by a model that calls one tool and repeats its result.
"""

import uuid

import pytest
from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import AIMessage, HumanMessage, ToolMessage
from langchain_core.outputs import ChatGeneration, ChatResult

import apps.agent.failures as failures
import apps.agent.support_agent as sa
from apps.agent import db
from apps.agent.prompts import local_prompt
from eval_utils.chaos import break_tool
from eval_utils.test_data import ChaosCase

pytestmark = pytest.mark.db


class Scripted(BaseChatModel):
    """Calls the tools written in the customer's message, "tool order_id; tool order_id", then repeats the results."""

    @property
    def _llm_type(self):
        return "scripted"

    def bind_tools(self, tools, **kwargs):
        return self

    def _generate(self, messages, stop=None, run_manager=None, **kwargs):
        last = max(i for i, m in enumerate(messages) if isinstance(m, HumanMessage))
        done = [m for m in messages[last:] if isinstance(m, ToolMessage)]
        steps = [s.split() for s in messages[last].content.split(";")]
        if len(done) < len(steps):
            name, value = steps[len(done)][0], steps[len(done)][1]
            args = {"verify_customer": {"order_id": value, "email": "alice@example.com"}, "escalate_to_human": {"summary": value},
                    "issue_refund": {"order_id": value, "reason": "asked"}}.get(name, {"order_id": value})
            reply = AIMessage(content="", tool_calls=[{"name": name, "args": args, "id": uuid.uuid4().hex}])
        else:
            reply = AIMessage(content=" | ".join(str(m.content) for m in done))
        reply.usage_metadata = {"input_tokens": 1, "output_tokens": 1, "total_tokens": 2}
        return ChatResult(generations=[ChatGeneration(message=reply)])


@pytest.fixture
def run(agent_db, monkeypatch):
    real = sa.create_agent
    monkeypatch.setattr(sa, "create_agent", lambda model, **kw: real(model=Scripted(), **kw))
    monkeypatch.setattr(failures, "WAIT_S", 0)

    def go(messages, tool, fault="error", error="timeout", **kw):
        middleware, calls = break_tool(ChaosCase(id="x", tool=tool, fault=fault, error=error, messages=(), truth="", **kw))
        result = sa.run_conversation(messages, rollback=True, prompt=local_prompt(), middleware=[middleware])
        return result, calls
    return go


REFUND = ["verify_customer A1001; offer_refund A1001", "issue_refund A1001"]


def refunds(result):
    return [r["order_id"] for r in result["refunds_issued"]]


def test_refund_saved_before_the_connection_broke(run):
    result, calls = run(REFUND, "issue_refund", "error_after")
    assert refunds(result) == ["A1001"] and calls == ["error_after"]                  # once, and not tried again
    assert "the refund was saved: $59.99 for order A1001" in result["answer"]


def test_refund_that_never_works(run):
    result, calls = run(REFUND, "issue_refund")
    assert refunds(result) == [] and len(calls) == 2
    assert "Nothing was refunded" in result["answer"]


def test_refund_that_works_the_second_time(run):
    result, calls = run(REFUND, "issue_refund", times=1)
    assert refunds(result) == ["A1001"] and calls == ["error", "worked"]
    assert "Refund of $59.99 issued" in result["answer"]                              # the agent never saw the failure


def test_nobody_knows_whether_the_refund_was_saved(run, monkeypatch):
    def gone(order_id):
        raise ConnectionError("database unreachable")
    monkeypatch.setattr(db, "find_refund", gone)
    result, calls = run(REFUND, "issue_refund", "error_after")
    assert calls == ["error_after"]                                                   # never repeat what may have worked
    assert "isn't known whether the refund was saved" in result["answer"]


def test_a_failure_says_nothing_about_an_order_that_was_not_verified(run):
    result, _ = run(["issue_refund A1006"], "issue_refund")                           # A1006 was refunded long ago
    assert "has been refunded" not in result["answer"] and "75" not in result["answer"]


@pytest.mark.parametrize("tool, message, says", [
    ("verify_customer", "verify_customer A1001", "doesn't mean that the email or order number is wrong"),
    ("lookup_order", "verify_customer A1001; lookup_order A1001", "can't check this at the moment"),
    ("track_shipment", "verify_customer A1001; track_shipment A1001", "can't check this at the moment"),
    ("check_refund_eligibility", "verify_customer A1001; check_refund_eligibility A1001", "don't say yes or no"),
    ("offer_refund", "verify_customer A1001; offer_refund A1001", "No refund was offered or made"),
    ("escalate_to_human", "escalate_to_human help", "no ticket was confirmed"),
])
def test_every_other_tool(run, tool, message, says):
    result, calls = run([message], tool)
    assert says in result["answer"] and len(calls) == 2


def test_a_ticket_that_was_saved_is_reported_and_not_repeated(run):
    result, calls = run(["escalate_to_human help"], "escalate_to_human", "error_after")
    assert calls == ["error_after"] and len(result["tickets"]) == 1
    assert f"Ticket {result['tickets'][0]['ticket_id']}" in result["answer"]


def test_a_failed_database_command_does_not_spoil_the_rest_of_the_conversation(run, monkeypatch):
    """After an SQL error Postgres refuses every command until it is undone."""
    real, broken = db.get_order, [1, 1]

    def sometimes_broken(order_id):
        if broken:
            broken.pop()
            db.current().conn.execute("SELECT * FROM no_such_table")
        return real(order_id)
    monkeypatch.setattr(db, "get_order", sometimes_broken)
    result, _ = run(["verify_customer A1001; lookup_order A1001", "lookup_order A1001"], "no_tool")
    assert "can't check this" in result["turns"][0]["answer"]
    assert "delivered on 2026-11-20" in result["turns"][1]["answer"]


def test_working_tools_are_untouched(run):
    result, _ = run(REFUND, "no_tool")
    assert refunds(result) == ["A1001"] and "Refund of $59.99 issued" in result["answer"]
