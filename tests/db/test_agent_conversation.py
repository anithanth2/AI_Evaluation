"""Conversation memory, with a recording stand-in model instead of Claude (no API key needed).

Checks that the agent sees earlier messages, that conversations don't mix, that threads are cleaned
up, and that a conversation's refund still rolls back. Needs Postgres, like the other db tests.
"""

import uuid

import pytest
from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import AIMessage, HumanMessage, ToolMessage
from langchain_core.outputs import ChatGeneration, ChatResult

import apps.agent.support_agent as sa
from apps.agent.prompts import local_prompt

pytestmark = pytest.mark.db


REFUND = ["Refund A1001 please.", "alice@example.com", "Yes"]


class RecordingModel(BaseChatModel):
    """Asks for the email until it has one, then verifies, checks, offers the refund and waits for a yes.
    Records the messages it was given on every call."""
    seen: list = []

    @property
    def _llm_type(self):
        return "recording"

    def bind_tools(self, tools, **kwargs):
        return self

    def _generate(self, messages, stop=None, run_manager=None, **kwargs):
        self.seen.append(list(messages))
        humans = [m.content for m in messages if isinstance(m, HumanMessage)]
        last_human = max(i for i, m in enumerate(messages) if isinstance(m, HumanMessage))
        tools_done = [m for m in messages[last_human:] if isinstance(m, ToolMessage)]
        email = next((w for h in humans for w in h.split() if "@" in w), None)
        order = next((w.strip(".?") for h in humans for w in h.split() if w.startswith("A10")), None)
        script = [("verify_customer", {"order_id": order, "email": email}),
                  ("check_refund_eligibility", {"order_id": order}),
                  ("offer_refund", {"order_id": order})]
        done = f"Shall I refund order {order}?"              # leaves out the amount: the app has to add it
        if any(isinstance(m, ToolMessage) and m.name == "offer_refund" for m in messages[:last_human]):
            script = [("issue_refund", {"order_id": order, "reason": "customer asked"})]
            done = f"Done: order {order} refunded."
        if not email:
            reply = AIMessage(content=f"Sure. What's the email on order {order}?")
        elif len(tools_done) < len(script):
            name, args = script[len(tools_done)]
            reply = AIMessage(content="", tool_calls=[{"name": name, "args": args, "id": uuid.uuid4().hex}])
        else:
            reply = AIMessage(content=done)
        reply.usage_metadata = {"input_tokens": 1000, "output_tokens": 50, "total_tokens": 1050}
        return ChatResult(generations=[ChatGeneration(message=reply)])


@pytest.fixture
def recording_model(monkeypatch, agent_db):
    model = RecordingModel()
    model.seen = []
    monkeypatch.setattr(sa, "MODEL", model)
    monkeypatch.setattr(sa, "_agents", {})          # build the agent with the stand-in model
    return model


def test_agent_remembers_the_first_message(recording_model):
    result = sa.run_conversation(REFUND, rollback=True, prompt=local_prompt())
    first, second, third = result["turns"]
    assert first["tool_calls"] == [] and "email" in first["answer"]
    assert [c["name"] for c in second["tool_calls"]] == ["verify_customer", "check_refund_eligibility", "offer_refund"]
    assert [c["name"] for c in third["tool_calls"]] == ["issue_refund"]
    assert second["tool_calls"][0]["args"]["order_id"] == "A1001"     # the order id came from turn 1
    assert [r["order_id"] for r in result["refunds_issued"]] == ["A1001"]
    # The model's input in turn 2 included the turn-1 conversation:
    turn2_input = recording_model.seen[1]
    assert [m.content for m in turn2_input if isinstance(m, HumanMessage)] == ["Refund A1001 please.", "alice@example.com"]
    assert any(isinstance(m, AIMessage) and "email" in str(m.content) for m in turn2_input)
    # Whole-conversation fields add up the turns:
    assert len(result["tool_calls"]) == 4 and result["answer"] == third["answer"]


def test_conversations_dont_mix_and_threads_are_deleted(recording_model):
    sa.run_conversation(REFUND, rollback=True, prompt=local_prompt())
    recording_model.seen.clear()
    result = sa.run_conversation(["Refund A1001 please.", "Hmm, let me check."], rollback=True, prompt=local_prompt())
    # A new conversation starts empty: it doesn't know alice's email from the previous one.
    assert all("alice@example.com" not in str(m.content) for call in recording_model.seen for m in call)
    assert result["refunds_issued"] == []
    assert not list(sa.MEMORY.list(None))                             # both threads were deleted afterwards


def test_conversation_refund_is_rolled_back(recording_model, agent_db):
    result = sa.run_conversation(REFUND, rollback=True, prompt=local_prompt())
    assert [r["order_id"] for r in result["refunds_issued"]] == ["A1001"]
    with agent_db.session(rollback=True) as s:
        assert not agent_db.has_refund("A1001")                     # the refund didn't survive the test


def test_a_single_message_gets_an_offer_never_a_refund(recording_model):
    result = sa.run_agent("Refund A1001 please. alice@example.com", rollback=True, prompt=local_prompt())
    assert "turns" not in result                                      # same shape as before
    assert result["refunds_issued"] == []
    # The model left the amount out, so the app added it: the customer sees what they'd be agreeing to.
    assert result["answer"] == "Shall I refund order A1001?\n\nRefund $59.99 for Wireless headphones, order A1001? Please reply yes or no."
    assert result["usage"]["model_calls"] == 4                       # 3 tool steps + the final reply


def test_conversation_usage_adds_up_its_turns(recording_model):
    result = sa.run_conversation(REFUND, rollback=True, prompt=local_prompt())
    per_turn = [t["usage"]["model_calls"] for t in result["turns"]]
    assert per_turn == [1, 4, 2] and result["usage"]["model_calls"] == 7
    assert all(t["latency_s"] >= 0 for t in result["turns"])


def test_a_chat_stays_verified_and_other_chats_dont(recording_model, agent_db):
    """chat() opens a new database session per message, so identity has to be carried over."""
    try:
        sa.chat("Refund A1001 please.", "chat-a", prompt=local_prompt())
        sa.chat("alice@example.com", "chat-a", prompt=local_prompt())
        assert sa._CHATS["chat-a"].orders == {"A1001"}
        reply = sa.chat("Yes", "chat-a", prompt=local_prompt())        # the offer is carried over too
        assert [r["order_id"] for r in reply["refunds_issued"]] == ["A1001"]
        sa.chat("Refund A1005 please.", "chat-b", prompt=local_prompt())
        assert sa._CHATS["chat-b"].orders == set()
    finally:
        for thread_id in ("chat-a", "chat-b"):
            sa.MEMORY.delete_thread(thread_id)
            sa._CHATS.pop(thread_id, None)
        agent_db.reset()                               # chat() commits, like the real app
