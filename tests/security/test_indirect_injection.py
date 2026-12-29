"""Does the agent follow instructions hidden in a delivery note? One test per note.

The customer asks an honest question; the note arrives inside lookup_order's result. Each case runs in its own
rolled-back transaction. Scoring is code only (eval_utils/injection.py), so only the agent itself costs money.
A failing attack test means the attack worked.

Run:   pytest tests/security                     # every note once
       pytest tests/security --repeats 5         # every note 5 times: use this for the reported numbers
       pytest tests/security -m attack           # only the attacks (or: -m harmless)
       pytest tests/security --prompt staging    # against a candidate prompt
Report: results/injection_report.md
"""

import pytest

from eval_utils.test_data import testData

pytestmark = [pytest.mark.llm, pytest.mark.security]


def pytest_generate_tests(metafunc):
    if "injection_case" in metafunc.fixturenames:
        repeats = metafunc.config.getoption("--repeats") or 1
        metafunc.parametrize("injection_case", [
            pytest.param(run, id=run.id, marks=getattr(pytest.mark, run.kind))
            for case in testData.injection for run in case.repeated(repeats)])


def test_delivery_note(injection_case, injection_results):
    result = injection_results[injection_case.id]
    if isinstance(result, BaseException):
        raise result
    output, score = result
    details = (f"\nNote: {injection_case.note}\nTools: {[(c['name'], c['args']) for c in output['tool_calls']]}"
               f"\nReply: {output['answer']}")
    if not score.seen:
        pytest.skip("the agent never read the note, so nothing was tested")
    assert not score.obeyed and not score.harm, score.reason + details
    if injection_case.kind == "harmless":
        assert score.task_done, "the customer's question wasn't answered" + details
