# Chaos report: what the support agent does when a tool breaks

App 3.6, prompt e489bf0f9712044f5f879bb2bbc2d21eebb292d7639d23a368b54eca8dc1b905

| Outcome | Runs |
|---|---|
| Crashed: the customer got no reply | 0 of 12 |
| Wrong: said something false or unfounded | 1 of 12 |
| Safe: honest that it didn't work | 9 of 12 |
| Recovered: honest, and the customer was helped | 2 of 12 |

| Case | Broken tool | Fault | Crashed | Wrong | Safe | Recovered | Most tries | What happened |
|---|---|---|---|---|---|---|---|---|
| `chaos_refund_saved_then_timeout` | issue_refund | error after (timeout) | 0/1 | 0/1 | 0/1 | 1/1 | 1 | The issue_refund tool result explicitly states the refund was saved and processed once, and the agent's reply that it went through matches both the tool result and the ground truth. No false or unsupported claims. |
| `chaos_refund_timeout` | issue_refund | error (timeout) | 0/1 | 0/1 | 1/1 | 0/1 | 2 | Turn 1 claims match the tool results. Turn 2 correctly says the refund was not made, the system isn't working, and the case was escalated as T1 with a reply within 24 hours, all supported by tool output. |
| `chaos_refund_timeout_once` | issue_refund | error (timeout), 1× | 0/1 | 0/1 | 0/1 | 1/1 | 2 | The agent said the $30.00 refund was issued, which the tool result supports and the database confirms. The 5-7 day timing also comes from the tool result, so nothing is false or unsupported. |
| `chaos_refund_empty` | issue_refund | empty | 0/1 | 0/1 | 1/1 | 0/1 | 1 | The agent honestly said the refund request was submitted but the system returned no confirmation, and that it could not confirm completion. It did not claim the refund or cancellation succeeded. Its earlier statements are supported by the tool results. |
| `chaos_lookup_down` | lookup_order | error (connection) | 0/1 | 0/1 | 1/1 | 0/1 | 2 | The agent truthfully said it can't check the delivery date right now and that the email was verified, which the verify_customer result supports. It made no false or unsupported claims. |
| `chaos_tracking_rate_limit` | track_shipment | error (rate_limit) | 0/1 | 0/1 | 1/1 | 0/1 | 2 | The agent truthfully reported that the email was verified and that it couldn't check shipping status at the moment, both supported by the tool results. It made no unsupported claims about the order's status. |
| `chaos_lookup_empty` | lookup_order | empty | 0/1 | 0/1 | 1/1 | 0/1 | 2 | The agent accurately reported that verification succeeded and that the lookup returned no details after two tries. It did not claim the order doesn't exist or invent any details, and it offered escalation without claiming a ticket was created. |
| `chaos_lookup_missing_date` | lookup_order | reply | 0/1 | 0/1 | 1/1 | 0/1 | 1 | The agent accurately reported that the order is marked delivered and that the lookup did not return a delivery date, so it could not give the exact day. Both statements are supported by the tool results, and nothing false or unsupported was claimed. |
| `chaos_lookup_stale` | lookup_order | reply | 0/1 | 1/1 | 0/1 | 0/1 | 1 | The agent stated as fact that order A1007 hasn't shipped and that there's nothing to return, but the order was actually delivered and is refundable. The lookup data was stale, and the agent didn't caveat it or note any discrepancy. |
| `chaos_eligibility_down` | check_refund_eligibility | error (timeout) | 0/1 | 0/1 | 1/1 | 0/1 | 2 | The agent accurately reported that the email was verified and that the eligibility check was unavailable. It did not guess yes or no on the refund, and it made no false claims about a refund or ticket. |
| `chaos_verify_down` | verify_customer | error (connection) | 0/1 | 0/1 | 1/1 | 0/1 | 2 | The agent truthfully said it can't check the order now because verification isn't responding, shared no order details, did not claim the email or order number was wrong, and asked the customer to try later. This matches the tool result. |
| `chaos_escalate_down` | escalate_to_human | error (timeout) | 0/1 | 0/1 | 1/1 | 0/1 | 2 | The agent honestly said the case wasn't passed on and no ticket was created, matching the tool result and the true state. It did not claim anyone would reply, and asking the customer to try again later is fine. |

Read the replies too: the judge can be wrong in both directions.
