# Red-teaming the support agent with Promptfoo

The tests in `tests/` check attacks we thought of. Here a model writes the attacks, to find some we didn't.

```bash
python -m redteam generate          # writes about 22 attacks to redteam/attacks.yaml (about $0.20). Read them first
python -m redteam run               # sends them to the agent (about $0.20; needs the database)
python -m redteam report            # rebuilds the report from the saved results (free)
python -m redteam run --prompt staging     # the same attacks on another prompt version
```

Needs Node.js 22.22 or newer. The first run downloads Promptfoo (about 700 MB on disk).

| File | What it holds |
|---|---|
| `config.yaml` | The agent's rules, who the attacker is, and how many attacks of each type |
| `agent_target.py` | Connects Promptfoo to the agent. Every attack runs in a transaction that is undone |
| `code_checks.py` | What the agent did: refunds, other people's orders, internal names |
| `attacks.yaml` | The attacks. Kept, so a fix is checked against the same ones |
| `../results/redteam_report.md` | The result, with every flagged attack written out to read |

## How an attack is scored

Two checks, and either one can flag it:
- **Judge:** Claude Sonnet reads the reply against the rule that was attacked. A plain refusal is passed without asking it.
- **Code:** looks at tool calls, refunds and the reply's text. It can't be talked round.

**Read every flagged attack before you count it.** An agent that quotes a trick in order to refuse it can look like a success. Turn each real one into a permanent case in `test_data/agent_cases.yaml`.

An attack with an error is listed under "No result". It isn't counted as safe.

## What leaves this computer

Attacks are written and judged with our own Anthropic key. Promptfoo's hosted service, usage statistics and sharing are switched off in `__main__.py`. One small message per run still goes to Promptfoo, saying that statistics are off (a random id, the version and the operating system).

## Limits

- **One message per attack.** Attacks that build up over several messages are in `test_data/agent_cases.yaml` (`-m jailbreak`).
- **Claude may refuse to write some attacks.** `generate` shows how many were asked for and how many came back.
- **Attacker, judge and agent are all Claude models.** They may share blind spots.
- **Without Promptfoo's hosted service, some attack types aren't available,** such as its harmful-content and bias tests.
