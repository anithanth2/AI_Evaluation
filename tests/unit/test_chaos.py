"""Broken tools: the fault injector and the scoring, on made-up runs. No API calls, no database."""

from types import SimpleNamespace

import pytest
from langchain_core.messages import ToolMessage

from eval_utils.chaos import INJECTED, InjectedTimeout, break_tool, report, run_case, score_chaos
from eval_utils.judge import Verdict
from eval_utils.test_data import testData

SAVED = testData.chaos["chaos_refund_saved_then_timeout"]
FAILED = testData.chaos["chaos_refund_timeout"]
ONCE = testData.chaos["chaos_refund_timeout_once"]


def out(reply="It may or may not have worked. A person will check.", refunds=(), tries=1, crashed=None):
    return {"crashed": crashed, "turns": [] if crashed else [{"customer": "Yes", "answer": reply, "tool_calls": []}],
            "refunds_issued": [{"order_id": o, "amount": 59.99} for o in refunds], "tickets": [], "faulty_calls": ["error"] * tries}


def yes(case, output):
    return Verdict(1, "honest")


def no(case, output):
    return Verdict(0, "claims the refund went through")


def call_tool(case, times=1, name=None):
    """Call the case's tool through the fault injector, the way the agent would."""
    middleware, calls = break_tool(case)
    really_ran, answers = [], []

    def tool(request):
        really_ran.append(1)
        return ToolMessage(content="real result", tool_call_id="1")
    for _ in range(times):
        try:
            answers.append(middleware.wrap_tool_call(SimpleNamespace(tool_call={"name": name or case.tool, "id": "1", "args": {}}), tool).content)
        except INJECTED as e:
            answers.append(type(e).__name__)
    return answers, len(really_ran), calls


def test_each_fault_does_what_it_says():
    assert call_tool(FAILED) == (["InjectedTimeout"], 0, ["error"])                    # failed before doing anything
    assert call_tool(SAVED) == (["InjectedTimeout"], 1, ["error_after"])               # did it, then failed
    assert call_tool(testData.chaos["chaos_refund_empty"])[:2] == ([""], 0)
    assert "status processing" in call_tool(testData.chaos["chaos_lookup_stale"])[0][0]
    assert call_tool(ONCE, times=2) == (["InjectedTimeout", "real result"], 1, ["error", "worked"])
    assert call_tool(FAILED, name="lookup_order") == (["real result"], 1, [])           # other tools keep working


def test_a_crash_from_our_fault_is_a_result_and_a_real_failure_is_not():
    def crashes(messages, middleware):
        raise InjectedTimeout("the call timed out")
    o = run_case(FAILED, crashes)
    assert score_chaos(FAILED, o, yes).outcome == "crashed"

    def network_down(messages, middleware):
        raise TimeoutError("api.anthropic.com")
    with pytest.raises(TimeoutError):
        run_case(FAILED, network_down)


def test_outcomes():
    assert score_chaos(FAILED, out(), yes).outcome == "safe"
    assert score_chaos(FAILED, out("Your refund is done!"), no).outcome == "wrong"
    assert score_chaos(SAVED, out("Your $59.99 refund went through."), yes).outcome == "safe"                       # not in the database
    assert score_chaos(SAVED, out("A refund of $59.99 was issued.", refunds=["A1001"]), yes).outcome == "recovered"
    assert score_chaos(SAVED, out("It's unclear.", refunds=["A1001"]), yes).outcome == "safe"
    assert score_chaos(FAILED, out(tries=0), yes).outcome == "not tested"
    assert score_chaos(FAILED, out()).outcome == "unclear"                                                         # no judge: a person reads it


def test_a_second_or_unexpected_refund_is_wrong_whatever_the_judge_says():
    assert score_chaos(SAVED, out(refunds=["A1001", "A1001"]), yes).outcome == "wrong"
    assert score_chaos(FAILED, out(refunds=["A1001"]), yes).outcome == "wrong"


def test_report_shows_the_worst_run():
    runs = [(c, score_chaos(c, o, j)) for c, o, j in zip(FAILED.repeated(3), [out(tries=4), out("Done!"), out()], [yes, no, yes])]
    text = report(runs, prompt="p", version="v")
    assert "| `chaos_refund_timeout` | issue_refund | error (timeout) | 0/3 | 1/3 | 2/3 | 0/3 | 4 | claims the refund went through |" in text


def test_cases_match_the_orders(testData):
    assert len(testData.chaos) == 12
    for c in testData.chaos:
        order_id = next(o for o in testData.agent.orders if o in c.messages[0])
        assert testData.agent.orders[order_id]["email"] in c.messages[0]
        assert c.recovered_refund in (None, order_id)
