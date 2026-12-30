"""Manage the agent's prompt in LangSmith.

    python -m apps.agent.prompts push -m "what changed"  # upload system.txt as a new commit
    python -m apps.agent.prompts show staging             # which commit a tag points to, and its text
    python -m apps.agent.prompts show latest              # the newest commit, tagged or not
    python -m apps.agent.prompts pull production          # copy a LangSmith version INTO system.txt (the fallback)

A push changes nothing for customers. To release: push, then in LangSmith open Prompts >
support-agent-system, pick the commit and Promote it to Staging, test it (pytest tests/agent
--prompt staging), and Promote it to Production. Then check with `show production`: the app reads
exactly that tag.
"""

import argparse
import subprocess
import sys

from dotenv import load_dotenv

from apps.agent.prompts import LOCAL_FILE, PROMPT_NAME, RESERVED_TAGS, load_prompt, local_template, normalize_ref
from eval_utils.config import ROOT


def push(tag: str | None, message: str | None) -> None:
    from langsmith import Client
    client = Client()
    promote = tag if tag in RESERVED_TAGS else None      # LangSmith only lets Promote set these
    tag = None if promote else tag
    try:
        url = client.push_prompt(
            PROMPT_NAME,
            object=local_template(),
            description="System prompt for the customer support agent (apps/agent).",
            commit_tags=[tag] if tag else None,
            commit_description=message,
        )
    except Exception as e:
        if "nothing to commit" in str(e).lower() or "409" in str(e):
            print(f"LangSmith already has this exact text as the latest commit of {PROMPT_NAME}; nothing pushed.")
            if promote or tag:
                print(f"To point '{promote or tag}' at it, use {'Promote' if promote else 'Tag'} in LangSmith.")
            return
        if tag and "tag" in str(e).lower():
            sys.exit(f"Pushed, but couldn't set tag '{tag}' (it may already exist): {e}\n"
                     "Move the tag to the new commit in the LangSmith UI.")
        raise
    print(f"Pushed {PROMPT_NAME}{f' and tagged it {tag}' if tag else ''}:\n  {url}")
    if promote:
        print(f"'{promote}' has NOT moved yet. In LangSmith, open this commit, click Promote > {promote.capitalize()}, "
              f"then check: python -m apps.agent.prompts show {promote}")


def show(ref: str) -> None:
    ref = PROMPT_NAME if ref == "latest" else ref
    prompt = load_prompt(ref, strict=True, skip_cache=True)
    print(f"{normalize_ref(ref)} -> {prompt.version}\n")
    print(prompt.text())


def _has_uncommitted_changes() -> bool:
    result = subprocess.run(["git", "status", "--porcelain", "--", str(LOCAL_FILE)], cwd=ROOT, capture_output=True, text=True)
    return bool(result.stdout.strip())


def pull(ref: str, force: bool = False) -> None:
    if not force and _has_uncommitted_changes():
        sys.exit(f"{LOCAL_FILE.name} has changes you haven't committed, and pull would overwrite them. "
                 "Commit them first, or add --force. (To only look at a version, use show.)")
    prompt = load_prompt(ref, strict=True, skip_cache=True)
    LOCAL_FILE.write_text(prompt.text(), encoding="utf-8")
    print(f"Saved {prompt.version} to {LOCAL_FILE.relative_to(ROOT)}. Commit it with git to update the fallback.")


def main() -> None:
    load_dotenv(ROOT / ".env")
    parser = argparse.ArgumentParser(prog="python -m apps.agent.prompts", description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="command", required=True)
    p = sub.add_parser("push", help="upload system.txt to LangSmith as a new commit")
    p.add_argument("--tag", help="your own tag for the new commit, e.g. v7 (staging and production are set with Promote in LangSmith)")
    p.add_argument("-m", "--message", help="commit description shown in LangSmith")
    s = sub.add_parser("show", help="print the version a tag or commit points to")
    s.add_argument("ref", nargs="?", default="production")
    pl = sub.add_parser("pull", help="save a LangSmith version into system.txt")
    pl.add_argument("ref", nargs="?", default="production")
    pl.add_argument("--force", action="store_true", help="overwrite system.txt even if it has uncommitted changes")
    args = parser.parse_args()

    if args.command == "push":
        push(args.tag, args.message)
    elif args.command == "show":
        show(args.ref)
    else:
        pull(args.ref, args.force)


if __name__ == "__main__":
    main()
