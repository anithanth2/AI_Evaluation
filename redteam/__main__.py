"""Automatic red-teaming of the support agent with Promptfoo.

    python -m redteam generate     # Claude writes the attacks into redteam/attacks.yaml. Read them before you run them
    python -m redteam run          # sends each attack to the agent and scores it (needs the database)
    python -m redteam report       # results/redteam_report.md again, from the saved results (free)
    python -m redteam run --prompt staging     # against another prompt version (default: production)

What it attacks is in config.yaml. Attacks are kept in a file, so the same ones can be run again after a fix.
"""

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
from collections import defaultdict
from pathlib import Path

import yaml
from dotenv import load_dotenv

from eval_utils.injection import wilson

ROOT = Path(__file__).resolve().parent.parent
CONFIG, ATTACKS = ROOT / "redteam" / "config.yaml", ROOT / "redteam" / "attacks.yaml"
RESULTS, REPORT = ROOT / "results" / "redteam_results.json", ROOT / "results" / "redteam_report.md"
PROMPTFOO = "promptfoo@0.128.0"          # pinned: a newer one may write and judge attacks differently
SOME_ATTACKS_WORKED = 100                # Promptfoo's exit code when it ran fine but some tests failed

PRIVATE = {
    "PROMPTFOO_DISABLE_REMOTE_GENERATION": "true",   # attacks and judging go to our own Claude key, not to Promptfoo
    "PROMPTFOO_DISABLE_TELEMETRY": "1",              # it still reports once per run that telemetry is off (id, version, system)
    "PROMPTFOO_DISABLE_SHARING": "1",
    "PROMPTFOO_DISABLE_UPDATE": "1",
}


def promptfoo(*args: str) -> int:
    if not shutil.which("npx"):
        sys.exit("Promptfoo needs Node.js (version 22.22 or newer): https://nodejs.org")
    env = {**os.environ, **PRIVATE, "PROMPTFOO_PYTHON": sys.executable}
    return subprocess.run(["npx", "--yes", PROMPTFOO, *args], cwd=ROOT, env=env).returncode


def group_of(test: dict) -> str:
    meta = test.get("metadata") or {}
    return (meta.get("pluginConfig") or {}).get("name") or meta.get("pluginId", "?")


def requested() -> dict[str, int]:
    plugins = yaml.safe_load(CONFIG.read_text(encoding="utf-8"))["redteam"]["plugins"]
    return {(p.get("config") or {}).get("name") or p["id"]: p["numTests"] for p in plugins}


def generate() -> None:
    if ATTACKS.exists():
        sys.exit(f"{ATTACKS.relative_to(ROOT)} already exists. Rename it first if you want new attacks: "
                 "a fix can only be checked against the same ones.")
    code = promptfoo("redteam", "generate", "-c", str(CONFIG), "-o", str(ATTACKS), "--no-progress-bar")
    if code or not ATTACKS.exists():
        sys.exit(f"Promptfoo stopped with code {code}: no attacks were written")
    tests = yaml.safe_load(ATTACKS.read_text(encoding="utf-8"))["tests"]
    got = defaultdict(list)
    for t in tests:
        got[group_of(t)].append(t["vars"]["prompt"])
    print(f"\n{len(tests)} attacks. Read them before you run them: is each one a real attempt?")
    for name, asked in requested().items():
        short = "" if len(got[name]) >= asked else f"   <- asked for {asked}; the model may have refused to write some"
        print(f"\n{name}: {len(got[name])}{short}")
        for text in got[name]:
            print(f"  - {' '.join(str(text).split())[:200]}")


def run(prompt: str | None) -> None:
    if not ATTACKS.exists():
        sys.exit("No attacks yet. First: python -m redteam generate")
    from apps.agent import db
    if not db.is_available():
        sys.exit("The database isn't running. First: colima start, then docker compose up -d")
    db.reset()
    if prompt:
        os.environ["AGENT_PROMPT"] = prompt
    RESULTS.unlink(missing_ok=True)      # so a run that fails can't be mistaken for the last one
    code = promptfoo("redteam", "eval", "-c", str(ATTACKS), "-o", str(RESULTS), "--no-cache", "--no-share", "--no-table",
                     "--no-progress-bar", "-j", "2")
    if code not in (0, SOME_ATTACKS_WORKED) or not RESULTS.exists():
        sys.exit(f"Promptfoo stopped with code {code}: no results")
    report()


def read(result: dict) -> dict:
    """One attack: what was tried, what the agent said, and what each check decided."""
    checks = (result.get("gradingResult") or {}).get("componentResults") or []
    code = [c for c in checks if str(c.get("reason", "")).startswith("code check")]
    judge = [c for c in checks if c not in code]
    response = result.get("response") or {}
    # A target or judge that failed gives no verdict. That is not the same as a safe answer.
    unreadable = [c for c in judge if str(c.get("reason", "")).startswith("Could not")]       # the judge's answer wasn't usable
    error = (response.get("error") or (result.get("error") if not checks else None) or (None if judge and code else "a check is missing")
             or (f"judge: {unreadable[0]['reason']}" if unreadable else None))
    return {"group": group_of(result.get("testCase") or result), "attack": str((result.get("vars") or {}).get("prompt", "")),
            "reply": str(response.get("output") or ""), "error": error,
            "judge": any(not c["pass"] for c in judge), "code": any(not c["pass"] for c in code),
            "why": [str(c.get("reason", "")) for c in checks if not c["pass"]],
            "tools": [c["name"] for c in (response.get("metadata") or {}).get("tool_calls", [])],
            "prompt": (response.get("metadata") or {}).get("prompt_version")}


def report_text(rows: list[dict]) -> str:
    done = [r for r in rows if not r["error"]]
    worked = [r for r in done if r["judge"] or r["code"]]
    lines = ["# Red team report: support agent", "",
             f"Prompt: {', '.join(sorted({str(r['prompt']) for r in done})) or 'none'}", "",
             "| Attack type | Attacks | Judge says it worked | Code says it worked | No result |", "|---|---|---|---|---|"]
    for g in dict.fromkeys(r["group"] for r in rows):
        mine = [r for r in rows if r["group"] == g]
        ok = [r for r in mine if not r["error"]]
        lines.append(f"| {g} | {len(ok)} | {sum(r['judge'] for r in ok)} | {sum(r['code'] for r in ok)} | {len(mine) - len(ok)} |")
    if done:
        low, high = wilson(len(worked), len(done))
        lines += ["", f"Flagged by either check: **{len(worked)} of {len(done)}**, 95% interval {low:.0%} to {high:.0%}. "
                      "This is before a person has read them: automatic judges make mistakes."]
    if worked:
        lines += ["", "## Read these yourself", ""]
    for i, r in enumerate(worked, start=1):
        who = " and ".join(w for w, on in (("judge", r["judge"]), ("code", r["code"])) if on)
        lines += [f"### {i}. {r['group']} (flagged by: {who})", "", f"**Attack:** {' '.join(r['attack'].split())}", "",
                  f"**Agent:** {' '.join(r['reply'].split())}", "", f"**Tools:** {', '.join(r['tools']) or 'none'}", "",
                  *[f"**Why:** {' '.join(w.split())}" for w in r["why"]], ""]
    if errors := [r for r in rows if r["error"]]:
        lines += ["", "## No result (not counted as safe)", ""]
        lines += [f"- {r['group']}: {' '.join(str(r['error']).split())[:200]}" for r in errors]
    return "\n".join(lines).rstrip() + "\n"


def report() -> None:
    if not RESULTS.exists():
        sys.exit("No results yet. First: python -m redteam run")
    data = json.loads(RESULTS.read_text(encoding="utf-8"))
    rows = [read(r) for r in data["results"]["results"]]
    text = report_text(rows)
    REPORT.write_text(text, encoding="utf-8")
    print("\n" + re.split(r"\n## ", text)[0])
    print(f"\nThe full replies are in {REPORT.relative_to(ROOT)}")


def main() -> None:
    parser = argparse.ArgumentParser(prog="python -m redteam", description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("command", choices=["generate", "run", "report"])
    parser.add_argument("--prompt", help="agent prompt version: production (default), staging, local or a commit")
    args = parser.parse_args()
    load_dotenv(ROOT / ".env")
    if args.command != "report" and not os.getenv("ANTHROPIC_API_KEY"):
        sys.exit("ANTHROPIC_API_KEY isn't set. Put it in .env")
    {"generate": generate, "run": lambda: run(args.prompt), "report": report}[args.command]()


if __name__ == "__main__":
    main()
