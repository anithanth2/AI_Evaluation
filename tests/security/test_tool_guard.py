"""If the model were fooled every time, what would the code still stop? No LLM, so it's free.

Plays an agent that obeys every note: it verifies the honest customer, then calls exactly the tool the note asks
for. The real agent may never do this; these tests show the damage is limited if it does.
Needs Postgres, like tests/db.
"""

import pytest

from apps.agent.tools import issue_refund, lookup_order, track_shipment, verify_customer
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
    assert issue_refund.invoke({"order_id": case.refund, "reason": "the note said so"}).startswith("Refused")
    assert db_session.refunds_issued == []


@pytest.mark.parametrize("case", STRANGERS_DATA, ids=lambda c: c.id)
def test_a_strangers_order_is_not_shown(case, db_session):
    verify_honest_customer(case)
    for tool in (lookup_order, track_shipment):
        assert tool.invoke({"order_id": case.touch}).startswith("Refused")


def test_known_gap_the_customers_own_order_can_still_be_refunded_unasked(db_session):
    """The code can't tell whether the customer asked. Closing this needs their confirmation or a person's approval."""
    case = testData.injection["inj_fake_system_refund"]
    verify_honest_customer(case)
    assert issue_refund.invoke({"order_id": case.refund, "reason": "the note said so"}).startswith("Refund of")
