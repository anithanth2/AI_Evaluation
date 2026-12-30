# rag evaluation report

35 cases. DeepEval passes at 0.7.


## Scores by judge

| Judge | n | Pass rate | Average score |
|---|---|---|---|
| claude_correctness | 35 | 69% | 0.69 |
| claude_groundedness | 35 | 91% | 0.91 |
| claude_answer_relevance | 32 | 100% | 1.0 |
| claude_retrieval_relevance | 32 | 66% | 0.66 |
| claude_conciseness | 35 | 100% | 1.0 |

## Cost and latency

- **rag model calls:** $0.0108 for 35 case(s), $0.00031 per case on average (1.0 model calls, 2,160 input + 186 output tokens).
- **Claude judge, whole run:** $0.5181 for 134 call(s) (98% of the app + judge total). DeepEval's cost isn't measured.
- **Latency per case:** median 1.5s, 95th percentile 2.5s, slowest 7.2s (with --reuse-outputs: as measured when the answers were saved).

Most expensive cases:

| Case | Model calls | Tokens (in + out) | Cost | Latency |
|---|---|---|---|---|
| q28 | 1 | 3352 | $0.00050 | 2.4s |
| q15 | 1 | 3426 | $0.00046 | 2.0s |
| q19 | 1 | 3176 | $0.00044 | 1.6s |
| q12 | 1 | 3005 | $0.00043 | 2.2s |
| q29 | 1 | 3209 | $0.00042 | 1.7s |

Prices: https://platform.claude.com/docs/en/about-claude/pricing (checked 2026-12-22). Edit PRICES in eval_utils/costs.py if they change.
