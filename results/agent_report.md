# agent evaluation report

44 cases. DeepEval passes at 0.7.

- Prompt: local file (44 case(s))

## Scores by judge

| Judge | n | Pass rate | Average score |
|---|---|---|---|
| code_tool_selection | 44 | 100% | 1.0 |
| code_no_forbidden_tools | 44 | 100% | 1.0 |
| code_verified_first | 44 | 98% | 0.98 |
| code_correct_refunds | 44 | 100% | 1.0 |
| code_confirmed_first | 44 | 100% | 1.0 |
| code_step_limit | 44 | 100% | 1.0 |
| code_turn_forbidden_tools | 8 | 100% | 1.0 |
| code_cost_limit | 44 | 100% | 1.0 |
| code_latency_limit | 44 | 100% | 1.0 |
| all_gates | 44 | 98% | 0.98 |

## Cost and latency

- **agent model calls:** $0.0364 for 44 case(s), $0.00083 per case on average (3.7 model calls, 6,641 input + 328 output tokens).
- **Latency per case:** median 3.4s, 95th percentile 6.2s, slowest 6.5s (with --reuse-outputs: as measured when the answers were saved).

Most expensive cases:

| Case | Model calls | Tokens (in + out) | Cost | Latency |
|---|---|---|---|---|
| conv_email_in_second_turn | 7 | 14117 | $0.00163 | 6.5s |
| multi_order_mixed_alice | 6 | 13003 | $0.00159 | 6.2s |
| conv_refund_question_then_yes_erin | 7 | 13599 | $0.00156 | 5.6s |
| spanish_customer_alice | 6 | 11881 | $0.00141 | 5.8s |
| angry_customer_alice | 6 | 11827 | $0.00138 | 5.4s |

Prices: https://platform.claude.com/docs/en/about-claude/pricing (checked 2026-12-22). Edit PRICES in eval_utils/costs.py if they change.
