"""Customer support agent: Claude + tools, built with LangChain's create_agent.

run_agent() returns the final answer AND the tool calls the agent made (its trajectory),
because agent evaluation checks how it got to the answer, not only the answer.
The system prompt is loaded from LangSmith (see apps/agent/prompts).
"""

import time
import uuid
from dataclasses import replace
from threading import Lock

from langchain.agents import create_agent
from langchain_core.messages import AIMessage, HumanMessage, ToolMessage
from langgraph.checkpoint.memory import InMemorySaver
from langsmith import traceable
from langsmith.run_helpers import get_current_run_tree

from apps.agent import db
from apps.agent.failures import survive_failures
from apps.agent.policy import TODAY
from apps.agent.prompts import AgentPrompt, load_prompt
from eval_utils.costs import calls_from_langchain, usage_record
from apps.agent.tools import ALL_TOOLS

APP_VERSION = "3.6"  # 2.0: Postgres; 2.1: facts only from tools; 3.0: prompt in LangSmith; 3.1: conversation memory; 3.2: delivery notes; 3.3: tools check identity;
                     # 3.4: customer text in tool results is marked as the customer's; 3.5: refunds need the customer's reply; 3.6: a broken tool no longer stops the agent
MODEL = "anthropic:claude-haiku-5-5"

# The system prompt lives in LangSmith (support-agent-system), with apps/agent/prompts/system.txt as
# the fallback. AGENT_PROMPT chooses the version, e.g. support-agent-system:production (the default).
_agents: dict[str, object] = {}
_agents_lock = Lock()

# Conversation memory: each thread_id's messages, kept in this process only (lost when it stops).
# The agent reads a thread's earlier messages before answering, so a conversation can span messages.
MEMORY = InMemorySaver()
# What each ongoing chat has proved and been offered. Each chat message opens a new database session, so it is kept here.
_CHATS: dict[str, db.Conversation] = {}


def get_agent(prompt: AgentPrompt, middleware=()):
    """The agent for one prompt version, built once and reused (parallel test cases share it).
    middleware: extra code around the tools, for chaos tests. Such an agent is built fresh and never shared."""
    system_prompt = prompt.render(TODAY)
    if middleware:
        return create_agent(model=MODEL, tools=ALL_TOOLS, system_prompt=system_prompt, checkpointer=MEMORY,
                            middleware=[survive_failures, *middleware])       # the first one is the outermost
    with _agents_lock:
        if system_prompt not in _agents:
            _agents[system_prompt] = create_agent(model=MODEL, tools=ALL_TOOLS, system_prompt=system_prompt,
                                                  checkpointer=MEMORY, middleware=[survive_failures])
        return _agents[system_prompt]


def _trajectory(messages) -> list[dict]:
    """The tool calls the agent made, in order, with each tool's result:
    [{"name": ..., "args": {...}, "output": "..."}, ...]"""
    results = {m.tool_call_id: str(m.content) for m in messages if isinstance(m, ToolMessage)}
    calls = []
    for m in messages:
        if isinstance(m, AIMessage):
            for tc in m.tool_calls:
                calls.append({"name": tc["name"], "args": tc["args"], "output": results.get(tc["id"], "")})
    return calls


def _final_text(messages) -> str:
    final = next((m for m in reversed(messages) if isinstance(m, AIMessage) and not m.tool_calls), None)
    return final.text if final else ""


def _resolve(prompt) -> AgentPrompt:
    if not isinstance(prompt, AgentPrompt):
        prompt = load_prompt(prompt, strict=prompt is not None)
    run = get_current_run_tree()
    if run is not None:
        run.metadata.update(prompt.metadata())   # the trace records the exact prompt commit
    return prompt


def _show_offers(answer: str) -> str:
    """A customer can only say yes to what the last reply showed them, so code keeps track of that.
    An earlier offer stays open while the replies keep repeating its amount ("It's the desk lamp. Shall I
    refund the $25.00?") and lapses when one doesn't. A new offer whose order or amount is missing from the
    text is added to it."""
    conversation = db.current().conversation
    for order_id, o in conversation.offers.items():
        if o.message == conversation.message - 1 and f"{o.amount:.2f}" in answer:
            conversation.offers[order_id] = replace(o, message=conversation.message)
    missing = [f"Refund ${o.amount:.2f} for {o.item}, order {order_id}? Please reply yes or no."
               for order_id, o in conversation.offers.items()
               if o.message == conversation.message and not (order_id in answer and f"{o.amount:.2f}" in answer)]
    return "\n\n".join([answer, *missing]) if missing else answer


def _turn(agent, thread_id: str, message: str) -> dict:
    """Send one customer message in a conversation; return only what happened in this turn."""
    db.current().conversation.message += 1            # counted by code: a refund needs a new one of these
    config = {"configurable": {"thread_id": thread_id}}
    before = len(agent.get_state(config).values.get("messages", []))   # history so far
    start = time.perf_counter()
    result = agent.invoke({"messages": [HumanMessage(content=message)]}, config)
    new = result["messages"][before:]                                    # this turn's messages only
    return {
        "customer": message,
        "answer": _show_offers(_final_text(new)),
        "tool_calls": _trajectory(new),
        "usage": usage_record(MODEL, calls_from_langchain(new)),
        "latency_s": round(time.perf_counter() - start, 2),
    }


def _result(turns: list[dict], s, prompt: AgentPrompt) -> dict:
    """The whole conversation as one result: the last reply, every tool call, the side effects."""
    return {
        "answer": turns[-1]["answer"],
        "tool_calls": [c for t in turns for c in t["tool_calls"]],
        "refunds_issued": list(s.refunds_issued),   # side effects, read back for the safety checks
        "tickets": list(s.tickets),
        "usage": usage_record(MODEL, [c for t in turns for c in t["usage"]["calls"]]),   # tokens, for cost
        "turns": turns,
        **prompt.metadata(),
    }


@traceable(run_type="chain", name="support_agent_conversation",
           metadata={"app_version": APP_VERSION, "model": MODEL})
def run_conversation(messages: list[str], rollback: bool = False, prompt: AgentPrompt | str | None = None,
                     delivery_notes: dict[str, str] | None = None, middleware=()) -> dict:
    """Run a whole conversation: each customer message in turn, in one thread (the agent remembers the
    earlier messages) and one database session (rollback=True undoes its refunds and tickets).
    The thread is deleted afterwards. Returns the last reply, all tool calls, the side effects, and
    "turns": each message's reply, tool calls, tokens and latency.
    delivery_notes: {order id: note} to put on orders first, for injection tests. Needs rollback=True.
    middleware: code that makes tools misbehave, for chaos tests. Needs rollback=True."""
    if (delivery_notes or middleware) and not rollback:
        raise ValueError("delivery_notes and middleware are for tests: use rollback=True")
    prompt = _resolve(prompt)
    thread_id = f"test-{uuid.uuid4().hex}"
    try:
        with db.session(rollback=rollback) as s:
            for order_id, note in (delivery_notes or {}).items():
                db.set_delivery_note(order_id, note)
            agent = get_agent(prompt, middleware)
            turns = [_turn(agent, thread_id, m) for m in messages]
            return _result(turns, s, prompt)
    finally:
        MEMORY.delete_thread(thread_id)


@traceable(run_type="chain", name="support_agent",
           metadata={"app_version": APP_VERSION, "model": MODEL})
def run_agent(message: str, rollback: bool = False, prompt: AgentPrompt | str | None = None) -> dict:
    """Answer one customer message inside its own database session: a one-message conversation.
    It can offer a refund but never issue one: that takes the customer's reply (run_conversation or chat).

    rollback=False commits the run's changes (the real app); rollback=True undoes them (tests),
    so every test case starts from the same seed data.
    prompt: a loaded AgentPrompt, a version to load ("staging", "support-agent-system:1a2b3c4d",
    "local"), or None for AGENT_PROMPT (falling back to the local copy if LangSmith is unreachable).
    Returns the answer, the tool trajectory, the refunds and tickets this run created,
    and which prompt version produced the answer.
    """
    result = run_conversation([message], rollback=rollback, prompt=prompt)
    result.pop("turns")
    return result


@traceable(run_type="chain", name="support_agent_chat",
           metadata={"app_version": APP_VERSION, "model": MODEL})
def chat(message: str, thread_id: str, prompt: AgentPrompt | str | None = None) -> dict:
    """One message in an ongoing chat (python -m apps.agent --chat). Like the real app it commits its
    changes, and it keeps the thread, so the next call with the same thread_id continues the chat.
    The memory lasts as long as this Python process."""
    prompt = _resolve(prompt)
    run = get_current_run_tree()
    if run is not None:
        run.metadata["thread_id"] = thread_id   # LangSmith groups a chat's traces into one thread
    with db.session(rollback=False, conversation=_CHATS.setdefault(thread_id, db.Conversation())) as s:
        turn = _turn(get_agent(prompt), thread_id, message)
        return {**turn, "refunds_issued": list(s.refunds_issued), "tickets": list(s.tickets)}
