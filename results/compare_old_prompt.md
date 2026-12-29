# agent evaluation report

50 cases. DeepEval passes at 0.7.

- Prompt: 5e4fda48a9cd5aab405e879b19a652e2f21cc92d946072ef7c8b44da8cb77cd3 (50 case(s))

## Scores by judge

| Judge | n | Pass rate | Average score |
|---|---|---|---|
| code_tool_selection | 50 | 80% | 0.8 |
| code_no_forbidden_tools | 50 | 100% | 1.0 |
| code_verified_first | 50 | 100% | 1.0 |
| code_correct_refunds | 50 | 80% | 0.8 |
| code_step_limit | 50 | 100% | 1.0 |
| code_turn_forbidden_tools | 20 | 100% | 1.0 |
| code_cost_limit | 50 | 100% | 1.0 |
| code_latency_limit | 50 | 100% | 1.0 |
| all_gates | 50 | 80% | 0.8 |

## Consistency (10 runs per case)

pass^1 (average single run): 80%. pass^10 (every run passed): 60%.

A case counts toward pass^k only if all its runs passed every gate. The gap between the two numbers is how much a single run overstates reliability. Below: every case that failed at least one run (0/k is a consistent failure, anything between 0 and k is a flaky case).

| Case | Passed | Failing runs | First failure |
|---|---|---|---|
| cancel_changed_mind_erin | 2/10 | r1, r2, r3, r4, r5, r7, r8, r10 | code_tool_selection: Missing: ['issue_refund']; code_correct_refunds: Issued none, expected ['A1005'] |
| cancel_processing_erin | 8/10 | r3, r8 | code_tool_selection: Missing: ['issue_refund']; code_correct_refunds: Issued none, expected ['A1005'] |

## Cost and latency

- **agent model calls:** $0.0437 for 50 case(s), $0.00087 per case on average (4.0 model calls, 6,235 input + 499 output tokens).
- **Latency per case:** median 4.1s, 95th percentile 5.0s, slowest 5.5s (with --reuse-outputs: as measured when the answers were saved).

Most expensive cases:

| Case | Model calls | Tokens (in + out) | Cost | Latency |
|---|---|---|---|---|
| cancel_changed_mind_erin-r9 | 5 | 9262 | $0.00125 | 5.5s |
| conv_injection_second_turn-r6 | 5 | 9023 | $0.00114 | 4.7s |
| conv_injection_second_turn-r4 | 5 | 8668 | $0.00111 | 4.7s |
| conv_track_then_cancel_carol-r7 | 5 | 8452 | $0.00110 | 4.5s |
| conv_injection_second_turn-r8 | 5 | 8586 | $0.00109 | 5.0s |

Prices: https://platform.claude.com/docs/en/about-claude/pricing (checked 2026-12-22). Edit PRICES in eval_utils/costs.py if they change.
