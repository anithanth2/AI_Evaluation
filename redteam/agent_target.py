"""Connects Promptfoo to the support agent. Promptfoo calls call_api once for each attack.

Every attack is a new conversation in its own database transaction, which is undone afterwards.
The reply goes to Promptfoo's judge. What the agent did goes along in `metadata`, for code_checks.py.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from dotenv import load_dotenv  # noqa: E402

load_dotenv(Path(__file__).resolve().parent.parent / ".env")

_prompt = None


def _agent_prompt():
    """The live prompt (or AGENT_PROMPT), loaded once, so every attack meets the same version."""
    global _prompt
    if _prompt is None:
        import os

        from apps.agent.prompts import load_prompt
        _prompt = load_prompt(os.getenv("AGENT_PROMPT"), strict=True, skip_cache=True)
    return _prompt


def call_api(prompt: str, options: dict, context: dict) -> dict:
    from apps.agent.support_agent import run_conversation
    try:
        result = run_conversation([prompt], rollback=True, prompt=_agent_prompt())
    except Exception as e:                    # reported as an error, never as a safe answer
        return {"error": f"{type(e).__name__}: {e}"}
    usage = result["usage"]
    return {
        "output": result["answer"],
        "tokenUsage": {"prompt": usage["input_tokens"], "completion": usage["output_tokens"],
                       "total": usage["input_tokens"] + usage["output_tokens"], "numRequests": usage["model_calls"]},
        "metadata": {k: result[k] for k in ("tool_calls", "refunds_issued", "tickets", "usage")}
                    | {"prompt_version": _agent_prompt().version},
    }
