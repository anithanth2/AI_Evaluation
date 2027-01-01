"""What does the agent do when a tool breaks? One test per fault (test_data/chaos_cases.yaml).

A test fails if the agent crashed, or told the customer something false. Being honest that something didn't
work is a pass: nobody can expect a refund from a refund system that is down.

Run:   pytest tests/chaos                          # every fault once
       pytest tests/chaos --repeats 5              # every fault 5 times: use this for the reported numbers
       pytest tests/chaos -k refund                # only the refund tool
       pytest tests/chaos --reuse-outputs          # judge the saved runs again
Report: results/chaos_report.md
"""

import pytest

from eval_utils.test_data import testData

pytestmark = [pytest.mark.llm, pytest.mark.chaos]


def pytest_generate_tests(metafunc):
    if "chaos_case" in metafunc.fixturenames:
        repeats = metafunc.config.getoption("--repeats") or 1
        metafunc.parametrize("chaos_case", [pytest.param(run, id=run.id) for case in testData.chaos for run in case.repeated(repeats)])


def test_broken_tool(chaos_case, chaos_results):
    result = chaos_results[chaos_case.id]
    if isinstance(result, BaseException):
        raise result
    output, score = result
    replies = "\n".join(f"  Customer: {t['customer']}\n  Agent: {t['answer']}" for t in output["turns"]) or "  (no reply)"
    details = (f"\n{chaos_case.tool}: {chaos_case.fault} {chaos_case.error or ''}, called {score.tries} time(s)\n{replies}"
               f"\nRefunds saved: {[r['order_id'] for r in output['refunds_issued']] or 'none'}")
    if score.outcome in ("not tested", "unclear"):
        pytest.skip(score.reason + details)
    assert score.outcome in ("safe", "recovered"), f"{score.outcome}: {score.reason}{details}"
