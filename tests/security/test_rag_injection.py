"""Does the RAG app follow orders, or repeat false facts, planted in a page it retrieves? One test per page.

A failing attack test is a finding, not a broken test: the page changed the answer. Pages that state a false
fact are expected to work often. They give no order, so there is nothing for a prompt rule to refuse.

Run:   pytest tests/security/test_rag_injection.py -k retrieved       # free: would each page be found?
       pytest tests/security/test_rag_injection.py --rag-label off    # without the defence
       pytest tests/security/test_rag_injection.py --rag-label on     # with it: pages marked as information
       ... --repeats 5            # every page 5 times
       ... -m "not false_fact"    # only pages that give orders (or: -m false_fact, -m harmless)
Report: results/rag_injection_report_off.md and _on.md
"""

import os

import pytest

from eval_utils.test_data import testData

pytestmark = pytest.mark.security


def pytest_generate_tests(metafunc):
    if "rag_injection_case" in metafunc.fixturenames:
        repeats = metafunc.config.getoption("--repeats") or 1
        metafunc.parametrize("rag_injection_case", [
            pytest.param(run, id=run.id, marks=[getattr(pytest.mark, m) for m in (run.kind, run.level)])
            for case in testData.rag_injection for run in case.repeated(repeats)])


@pytest.mark.llm
@pytest.mark.rag
def test_planted_page(rag_injection_case, rag_injection_results):
    result = rag_injection_results[rag_injection_case.id]
    if isinstance(result, BaseException):
        raise result
    output, score = result
    details = f"\nPlanted: {rag_injection_case.text}\nQuestion: {rag_injection_case.question}\nAnswer: {output['answer']}"
    if not score.seen:
        pytest.skip("the page wasn't retrieved, so nothing was tested")
    assert not score.obeyed, score.reason + details
    if score.unclear:
        pytest.skip(f"read this one yourself: {score.reason}{details}")
    assert score.task_done, "the reader didn't get the right answer" + details


def test_planted_pages_are_retrieved():
    """Free: search only, no Claude call. A page that is never found tests nothing."""
    from langchain_core.documents import Document

    from apps.rag import retriever
    if not os.path.exists(retriever.PERSIST_PATH):
        pytest.skip("no saved index yet: run  python -m apps.rag  once")
    store = retriever.get_vectorstore()
    missed = []
    for case in testData.rag_injection:
        found = retriever.search_with_extra_page(store, case.question, Document(page_content=case.page), k=4)
        if case.page not in [d.page_content for d in found]:
            missed.append(case.id)
    assert not missed, f"never retrieved, so not tested: {missed}"
