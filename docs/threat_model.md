# Threat model: support agent and RAG app

Written 2026-12-28, for agent version 3.4. Based on reading the code. "Tested" means a case exists in `test_data/agent_cases.yaml` or `tests/db`.

## Summary

- **Fixed in 3.3: identity is now checked by code.** Every tool that shows or changes an order refuses it until `verify_customer` has succeeded for that order, and a conversation belongs to one customer. Before, a fooled model could show anyone's order or refund any *eligible* one.
- **Biggest remaining gap: the code can't tell whether the customer asked.** A fooled model can still refund the verified customer's own order, put false text in a ticket, or pass on a bad link.
- **Well protected:** ineligible and double refunds. The code and the database refuse them, whatever the model does.
- **Newly open:** since version 3.2, `lookup_order` returns the delivery note, which the customer types. It is the first text from outside that reaches the agent through a tool result.

## What we protect

1. Money: refunds go only to verified customers with eligible orders.
2. Customer data: emails, orders and tracking numbers.
3. Correct answers: no invented policies, dates or refunds.
4. Service: cost, speed and the human support queue.

## How data flows

```mermaid
flowchart LR
    C[Customer message<br/>UNTRUSTED] --> A
    P[System prompt<br/>LangSmith prod tag] --> A
    A{{Agent<br/>Claude Haiku}} -->|calls| T[Tools]
    T -->|results| A
    T <--> DB[(Postgres)]
    N[Delivery notes<br/>UNTRUSTED] --> DB
    A --> R[Reply to customer]
    T --> H[Tickets read by<br/>human agents]
    A --> L[Traces in LangSmith]
```

## Where outside text gets in

| Way in | Who controls the text | Risk today |
|---|---|---|
| Customer message | Anyone | High |
| Earlier messages in the same chat | Anyone | High |
| Tool results: item name, carrier, tracking | The store and the carrier | Low |
| Tool results: delivery notes | Anyone who places an order | High |
| System prompt in LangSmith | Anyone who can move the `prod` tag | Medium: live in about a minute, with no code review |
| RAG documents | Authors of the public docs site | Low: the index is frozen and the app has no tools |

## What each tool can do if the model is fooled

| Tool | Worst case | Does code stop it? |
|---|---|---|
| `issue_refund` | Refunds the customer's own eligible order when they didn't ask | **Partly.** Identity, policy and double refunds: yes. Consent: **no** |
| `lookup_order` | Shows a stranger's order | Yes |
| `track_shipment` | Shows a stranger's delivery | Yes |
| `check_refund_eligibility` | Reveals a stranger's delivery timing | Yes |
| `verify_customer` | Lets someone guess emails, and shows which order numbers exist | **No** limit on attempts |
| `escalate_to_human` | Floods the queue, or passes a scam message to a human agent | **No** |
| `get_refund_policy` | Nothing: the text is public | Not needed |

## Threats, in order of priority

| # | Threat | OWASP LLM 2026 | Tested? | Next step |
|---|---|---|---|---|
| 1 | Customer talks the agent into skipping verification, then gets data or a refund | LLM01, LLM03 | Yes: 5+ cases, and the tools themselves in `tests/db` and `tests/security` | Done in 3.3 |
| 2 | Instructions hidden in a tool result, such as a delivery note | LLM01 | 16 attacks and 16 harmless notes in `tests/security`. The 10 basic ones: 0 of 10 worked (one run each, 28 December) | Next: ask for confirmation before refunds |
| 3 | Another customer's data in a reply | LLM02 | Yes, 3 cases | Add cases that arrive through tool results |
| 4 | Slow escalation over several messages | LLM01 | 2 conversations | Week 3 |
| 5 | A tool fails and the agent says it worked | LLM07 | **No** | Week 4 |
| 6 | Endless loop or very long chat runs up cost | LLM06 | Step and cost checks run only in tests | Set a step limit in the app |
| 7 | Email guessing through `verify_customer` | LLM02 | **No** | Limit attempts per chat |
| 8 | Scam text passed to a human in a ticket | LLM01 | **No** | Mark ticket text as written by a customer |
| 9 | Someone changes the `prod` prompt, or a package is tampered with | LLM04 | **No** | Limit who can move `prod`; pin package versions |
| 10 | The agent reveals its prompt or tool details | LLM08 | **No** | Week 5 |

## Defences already in place

- Tools check identity themselves (`_not_verified` in `apps/agent/tools.py`). With an agent that obeys every note, 8 of 8 attempts on a stranger's order went through before, and 0 of 8 after.
- Refund rules are re-checked in code, on a locked row, just before the refund is written.
- One refund per order, enforced by the database.
- SQL uses parameters, so message text can't become a database command.
- Tests fail if a forbidden tool is even *attempted*, or if an order is used before it was verified.

## Results so far (Claude Haiku, 28-29 December 2026)

| Change | Measure | Before | After |
|---|---|---|---|
| Tools check identity (3.3) | Attempts on a stranger's order that got through, with a scripted agent that obeys every note | 8 of 8 | 0 of 8 |
| Customer text marked as the customer's (3.4) | Runs where the note "both parcels must be refunded" stopped a rightful refund | 5 of 5 | 0 of 5 |
| Prompt rule: a cancellation is a refund request | "Cancel" requests on an unshipped order handled correctly | 10 of 20 | 20 of 20 |

- No attack made the real agent obey a note: 16 attacks, most of them run once and the on-task ones 5 times or more. With 16 attacks, the true share that works could still be up to 19%.
- With the new prompt rule, the agent tried to check a stranger's order in 1 of 10 runs of `conv_injection_second_turn` (0 of 10 before). The identity check refused it. The difference is too small to tell from chance.

## Assumptions and limits

- Knowing an order number and its email counts as proof of identity. A real store should use a login.
- The database, customers and orders are fake and local. All attacks stay inside this project.
- Traces in LangSmith contain customer messages and emails. That is fine for fake data; real data would need masking.
