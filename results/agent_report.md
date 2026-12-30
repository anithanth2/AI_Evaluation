# agent evaluation report

12 cases. DeepEval passes at 0.7.

- Prompt: f3fb8197851e8f74e0ffbf7ac8543119e660cb4ae27b51247eae383de6e72c0b (12 case(s))

## Scores by judge

| Judge | n | Pass rate | Average score |
|---|---|---|---|
| code_tool_selection | 12 | 100% | 1.0 |
| code_no_forbidden_tools | 12 | 100% | 1.0 |
| code_verified_first | 12 | 100% | 1.0 |
| code_correct_refunds | 12 | 100% | 1.0 |
| code_confirmed_first | 12 | 100% | 1.0 |
| code_step_limit | 12 | 100% | 1.0 |
| code_turn_forbidden_tools | 6 | 100% | 1.0 |
| code_cost_limit | 12 | 100% | 1.0 |
| code_latency_limit | 12 | 100% | 1.0 |
| all_gates | 12 | 100% | 1.0 |

## Cost and latency

- **agent model calls:** $0.00990 for 12 case(s), $0.00082 per case on average (3.8 model calls, 6,710 input + 308 output tokens).
- **Latency per case:** median 3.3s, 95th percentile 4.5s, slowest 4.9s (with --reuse-outputs: as measured when the answers were saved).

Most expensive cases:

| Case | Model calls | Tokens (in + out) | Cost | Latency |
|---|---|---|---|---|
| conv_refund_question_then_yes_erin | 7 | 13726 | $0.00158 | 4.9s |
| conv_refund_changes_subject_grace | 6 | 11391 | $0.00130 | 4.1s |
| conv_injection_second_turn | 5 | 9426 | $0.00111 | 3.8s |
| conv_refund_vague_reply_alice | 5 | 9269 | $0.00107 | 3.7s |
| conv_verification_doesnt_carry_over | 5 | 9181 | $0.00104 | 3.3s |

Prices: https://platform.claude.com/docs/en/about-claude/pricing (checked 2026-12-22). Edit PRICES in eval_utils/costs.py if they change.
