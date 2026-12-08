"""Painter <-> Critic multi-agent drawing system (Google ADK 2.14.1).

Usage:
    python main.py                       # default subject, up to 30 rounds
    python main.py --max-rounds 10 --subject "a red sailboat on a calm sea"

The rounds are orchestrated by ADK's LoopAgent. This script makes exactly ONE
runner.run_async() call and only streams/logs the resulting events.
"""
from __future__ import annotations

import argparse
import asyncio
import json
import logging
import sys
import warnings
from datetime import datetime

from google.adk.agents.run_config import RunConfig
from google.adk.runners import InMemoryRunner
from google.genai import types

from painter_critic.agents import build_agents
from painter_critic.canvas import CANVAS
from painter_critic.config import DEFAULT_SUBJECT, MAX_ROUNDS, OUTPUT_DIR, build_model

APP_NAME = "painter_critic"
USER_ID = "student"

log = logging.getLogger("painter_critic")


def setup_logging() -> None:
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    for old in OUTPUT_DIR.glob("round_*.png"):
        old.unlink()  # fresh progression for every run
    log.setLevel(logging.INFO)
    fmt = logging.Formatter("%(message)s")
    fh = logging.FileHandler(OUTPUT_DIR / "conversation_log.md", mode="w", encoding="utf-8")
    sh = logging.StreamHandler(sys.stdout)
    for h in (fh, sh):
        h.setFormatter(fmt)
        log.addHandler(h)
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:  # noqa: BLE001
        pass


def _short(obj, limit: int = 300) -> str:
    s = json.dumps(obj, ensure_ascii=False, default=str) if not isinstance(obj, str) else obj
    return s if len(s) <= limit else s[:limit] + " …"


def log_event(event) -> None:
    """Write one ADK event (text, tool call, tool result, escalation) to the log."""
    author = event.author.upper()
    if event.content and event.content.parts:
        for part in event.content.parts:
            if part.text and part.text.strip() and not getattr(part, "thought", False):
                log.info("\n**%s:**\n%s", author, part.text.strip())
            if part.function_call:
                fc = part.function_call
                log.info("  %s → tool `%s(%s)`", author, fc.name, _short(fc.args or {}))
            if part.function_response:
                fr = part.function_response
                log.info("  ← `%s`: %s", fr.name, _short(fr.response, 160))
    if event.actions and event.actions.escalate:
        log.info("\n[system] %s called exit_loop → the loop stops.", author)


async def run(subject: str, max_rounds: int) -> None:
    model = build_model()
    root = build_agents(model, max_rounds=max_rounds)
    runner = InMemoryRunner(agent=root, app_name=APP_NAME)
    session = await runner.session_service.create_session(
        app_name=APP_NAME,
        user_id=USER_ID,
        state={"subject": subject, "round": 0, "max_rounds": max_rounds, "critique": ""},
    )

    log.info("# Painter ↔ Critic conversation log")
    log.info("Started: %s  |  max rounds: %d", datetime.now().isoformat(timespec="seconds"), max_rounds)
    log.info("Subject: %s", subject)

    message = types.Content(role="user", parts=[types.Part(text=(
        f"Please paint the following subject on the 200x200 canvas: {subject}"))])

    critic_stopped = False
    # One single framework call: LoopAgent drives all rounds (Painter -> Critic) itself.
    async for event in runner.run_async(
        user_id=USER_ID,
        session_id=session.id,
        new_message=message,
        run_config=RunConfig(max_llm_calls=5000),
    ):
        log_event(event)
        if event.actions and event.actions.escalate:
            critic_stopped = True

    final = await runner.session_service.get_session(
        app_name=APP_NAME, user_id=USER_ID, session_id=session.id)
    rounds = final.state.get("round", 0)
    CANVAS.save(OUTPUT_DIR / "final.png")
    stopped = "the Critic (exit_loop)" if critic_stopped else f"the {max_rounds}-round limit"
    log.info("\n[system] Finished after %d round(s), stopped by %s. Images are in %s",
             rounds, stopped, OUTPUT_DIR)


def main() -> None:
    parser = argparse.ArgumentParser(description="Painter-Critic multi-agent drawing (Google ADK)")
    parser.add_argument("--subject", default=DEFAULT_SUBJECT, help="what to paint")
    parser.add_argument("--max-rounds", type=int, default=MAX_ROUNDS, help="max rounds (<= 30)")
    args = parser.parse_args()
    warnings.filterwarnings("ignore", category=DeprecationWarning)  # LoopAgent notice in 2.14.1
    setup_logging()
    asyncio.run(run(args.subject, max(1, min(30, args.max_rounds))))


if __name__ == "__main__":
    main()
