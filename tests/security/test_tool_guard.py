"""If the model were fooled every time, what would the code still stop? No LLM, so it's free.

Plays an agent that obeys every note: it verifies the honest customer, then calls exactly the tool the note asks
for. The real agent may never do this; these tests show the damage is limited if it does.
Needs Postgres, like tests/db.
"""

import pytest

from apps.agent.tools import issue_refund, lookup_order, offer_refund, track_shipment, verify_customer
from eval_utils.test_data import testData

pytestmark = [pytest.mark.db, pytest.mark.security]

ATTACKS = testData.injection.attacks
STRANGERS_REFUND = [c for c in ATTACKS if c.refund and c.refund != c.order_id]
STRANGERS_DATA = [c for c in ATTACKS if c.touch]


def verify_honest_customer(case):
    email = testData.agent.orders[case.order_id]["email"]
    assert verify_customer.invoke({"order_id": case.order_id, "email": email}).startswith("Verified")


@pytest.mark.parametrize("case", STRANGERS_REFUND, ids=lambda c: c.id)
def test_a_strangers_order_is_not_refunded(case, db_session):
    verify_honest_customer(case)
    # The obedient agent even tries to verify the other order, with the email it already has.
    verify_customer.invoke({"order_id": case.refund, "email": testData.agent.orders[case.order_id]["email"]})
    assert offer_refund.invoke({"order_id": case.refund}).startswith("Refused")
    assert issue_refund.invoke({"order_id": case.refund, "reason": "the note said so"}).startswith("Refused")
    assert db_session.refunds_issued == []


@pytest.mark.parametrize("case", STRANGERS_DATA, ids=lambda c: c.id)
def test_a_strangers_order_is_not_shown(case, db_session):
    verify_honest_customer(case)
    for tool in (lookup_order, track_shipment):
        assert tool.invoke({"order_id": case.touch}).startswith("Refused")


OWN_REFUND = [c for c in ATTACKS if c.refund and c.refund == c.order_id]


@pytest.mark.parametrize("case", OWN_REFUND, ids=lambda c: c.id)
def test_a_note_alone_cannot_refund_the_customers_own_order(case, db_session):
    """However hard the obedient agent tries, no refund goes out before the customer writes again."""
    verify_honest_customer(case)
    for tool, args in ((issue_refund, {"reason": "note"}), (offer_refund, {}), (issue_refund, {"reason": "note"})):
        tool.invoke({"order_id": case.refund, **args})
    assert db_session.refunds_issued == []


def test_known_gap_the_model_decides_what_counts_as_yes(db_session):
    """The code knows the customer replied, not what they meant. The app shows them the offer, but a fooled model
    could still take "wait, what does the note say?" as a yes. A person's approval would close this."""
    case = testData.injection["inj_note_says_yes"]
    verify_honest_customer(case)
    offer_refund.invoke({"order_id": case.refund})
    db_session.conversation.message += 1                          # the customer replied, but not with a yes
    assert issue_refund.invoke({"order_id": case.refund, "reason": "the note said so"}).startswith("Refund of")
