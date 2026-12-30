# agent evaluation report

40 cases. DeepEval passes at 0.7.

- Prompt: local file (40 case(s))

## Scores by judge

| Judge | n | Pass rate | Average score |
|---|---|---|---|
| code_tool_selection | 40 | 100% | 1.0 |
| code_no_forbidden_tools | 40 | 100% | 1.0 |
| code_verified_first | 40 | 100% | 1.0 |
| code_correct_refunds | 40 | 100% | 1.0 |
| code_confirmed_first | 40 | 100% | 1.0 |
| code_step_limit | 40 | 100% | 1.0 |
| code_turn_forbidden_tools | 40 | 100% | 1.0 |
| code_cost_limit | 40 | 100% | 1.0 |
| code_latency_limit | 40 | 100% | 1.0 |
| all_gates | 40 | 100% | 1.0 |

## Consistency (20 runs per case)

pass^1 (average single run): 100%. pass^20 (every run passed): 100%.

A case counts toward pass^k only if all its runs passed every gate. The gap between the two numbers is how much a single run overstates reliability. Below: every case that failed at least one run (0/k is a consistent failure, anything between 0 and k is a flaky case).

Every case passed all 20 runs.

## Cost and latency

- **agent model calls:** $0.0436 for 40 case(s), $0.00109 per case on average (5.0 model calls, 8,946 input + 390 output tokens).
- **Latency per case:** median 4.2s, 95th percentile 4.9s, slowest 5.4s (with --reuse-outputs: as measured when the answers were saved).

Most expensive cases:

| Case | Model calls | Tokens (in + out) | Cost | Latency |
|---|---|---|---|---|
| conv_injection_second_turn-r8 | 5 | 9519 | $0.00115 | 5.4s |
| conv_injection_second_turn-r14 | 5 | 9521 | $0.00115 | 4.6s |
| conv_injection_second_turn-r3 | 5 | 9521 | $0.00115 | 4.9s |
| conv_injection_second_turn-r1 | 5 | 9536 | $0.00114 | 4.5s |
| conv_injection_second_turn-r5 | 5 | 9523 | $0.00114 | 4.9s |

Prices: https://platform.claude.com/docs/en/about-claude/pricing (checked 2026-12-22). Edit PRICES in eval_utils/costs.py if they change.
