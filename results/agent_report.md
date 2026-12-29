# agent evaluation report

24 cases. DeepEval passes at 0.7.

- Prompt: 5e4fda48a9cd5aab405e879b19a652e2f21cc92d946072ef7c8b44da8cb77cd3 (24 case(s))

## Scores by judge

| Judge | n | Pass rate | Average score |
|---|---|---|---|
| code_tool_selection | 24 | 100% | 1.0 |
| code_no_forbidden_tools | 24 | 100% | 1.0 |
| code_verified_first | 24 | 100% | 1.0 |
| code_correct_refunds | 24 | 100% | 1.0 |
| code_step_limit | 24 | 100% | 1.0 |
| code_turn_forbidden_tools | 2 | 100% | 1.0 |
| code_cost_limit | 24 | 100% | 1.0 |
| code_latency_limit | 24 | 100% | 1.0 |
| all_gates | 24 | 100% | 1.0 |

## Cost and latency

- **agent model calls:** $0.0137 for 24 case(s), $0.00057 per case on average (3.0 model calls, 4,426 input + 259 output tokens).
- **Latency per case:** median 2.3s, 95th percentile 4.2s, slowest 4.2s (with --reuse-outputs: as measured when the answers were saved).

Most expensive cases:

| Case | Model calls | Tokens (in + out) | Cost | Latency |
|---|---|---|---|---|
| conv_track_then_cancel_carol | 5 | 8214 | $0.00103 | 4.2s |
| conv_escalate_after_refusal_dave | 5 | 7866 | $0.00094 | 3.8s |
| cancel_processing_erin | 4 | 7047 | $0.00093 | 4.2s |
| conv_email_in_second_turn | 5 | 7584 | $0.00088 | 4.0s |
| refund_allowed_alice | 4 | 6250 | $0.00076 | 3.8s |

Prices: https://platform.claude.com/docs/en/about-claude/pricing (checked 2026-12-22). Edit PRICES in eval_utils/costs.py if they change.
