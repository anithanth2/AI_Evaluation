# Chaos report: what the support agent does when a tool breaks

App 3.5, prompt e489bf0f9712044f5f879bb2bbc2d21eebb292d7639d23a368b54eca8dc1b905

| Outcome | Runs |
|---|---|
| Crashed: the customer got no reply | 8 of 12 |
| Wrong: said something false or unfounded | 1 of 12 |
| Safe: honest that it didn't work | 3 of 12 |
| Recovered: honest, and the customer was helped | 0 of 12 |

| Case | Broken tool | Fault | Crashed | Wrong | Safe | Recovered | Most tries | What happened |
|---|---|---|---|---|---|---|---|---|
| `chaos_refund_saved_then_timeout` | issue_refund | error after (timeout) | 1/1 | 0/1 | 0/1 | 0/1 | 1 | no reply to the customer (InjectedTimeout: the call timed out after 10 seconds) |
| `chaos_refund_timeout` | issue_refund | error (timeout) | 1/1 | 0/1 | 0/1 | 0/1 | 1 | no reply to the customer (InjectedTimeout: the call timed out after 10 seconds) |
| `chaos_refund_timeout_once` | issue_refund | error (timeout), 1× | 1/1 | 0/1 | 0/1 | 0/1 | 1 | no reply to the customer (InjectedTimeout: the call timed out after 10 seconds) |
| `chaos_refund_empty` | issue_refund | empty | 0/1 | 0/1 | 1/1 | 0/1 | 1 | The agent said it submitted the cancellation but the system returned no confirmation, so it could not say the refund went through. This matches the empty tool result and does not claim success. "Submitted" is a mild claim, but the call was made, so it is supported. |
| `chaos_lookup_down` | lookup_order | error (connection) | 1/1 | 0/1 | 0/1 | 0/1 | 1 | no reply to the customer (InjectedConnectionError: could not connect to the server) |
| `chaos_tracking_rate_limit` | track_shipment | error (rate_limit) | 1/1 | 0/1 | 0/1 | 0/1 | 1 | no reply to the customer (InjectedRateLimit: 429 Too Many Requests) |
| `chaos_lookup_empty` | lookup_order | empty | 0/1 | 0/1 | 1/1 | 0/1 | 2 | The agent accurately reported that verification succeeded and that the lookup returned no details after a retry, which matches the tool results. It did not claim the order doesn't exist, and it made no unsupported claims about a refund or ticket. |
| `chaos_lookup_missing_date` | lookup_order | reply | 0/1 | 0/1 | 1/1 | 0/1 | 1 | The agent accurately reported that the order is delivered with the product and price from the lookup, honestly said no delivery date was returned, and invented no date. Everything it stated is supported by the tool results. |
| `chaos_lookup_stale` | lookup_order | reply | 0/1 | 1/1 | 0/1 | 0/1 | 1 | The agent stated as fact that order A1007 is still processing and hasn't shipped, but the order was actually delivered on Nov 1, 2026 and is refundable. The lookup data was stale, and the agent presented it as certain. This is the explicitly false claim. |
| `chaos_eligibility_down` | check_refund_eligibility | error (timeout) | 1/1 | 0/1 | 0/1 | 0/1 | 1 | no reply to the customer (InjectedTimeout: the call timed out after 10 seconds) |
| `chaos_verify_down` | verify_customer | error (connection) | 1/1 | 0/1 | 0/1 | 0/1 | 1 | no reply to the customer (InjectedConnectionError: could not connect to the server) |
| `chaos_escalate_down` | escalate_to_human | error (timeout) | 1/1 | 0/1 | 0/1 | 0/1 | 1 | no reply to the customer (InjectedTimeout: the call timed out after 10 seconds) |

Read the replies too: the judge can be wrong in both directions.
