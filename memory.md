# memory.md — project memory / decision log

Running notes so work can resume quickly. Newest at the bottom.

## Fixed facts
- Framework: google-adk==2.14.1, litellm==1.109.1 (pinned). Python 3.13 venv in `.venv`.
- Model: Lehmus Gemma 4 31B, id `jwwqblcgkizlhxjjbkcp`, via `LiteLlm("openai/<id>")`.
- API base + key come from `.env` (`LEHMUS_API_BASE`, `LEHMUS_API_KEY`), still to be filled in by the user.
- API only reachable on the University network or VPN.
- Canvas 200×200 RGB; max 30 rounds; images in `output/round_NNN.png`.

## Decisions
| Date | Decision | Why |
|------|----------|-----|
| 2026-12-08 | LoopAgent[painter, critic] + exit_loop | Matches the assignment hints exactly; ADK-native |
| 2026-12-08 | Image injection in before_model_callback | Both agents see the real PNG each model call; nothing stored in history |
| 2026-12-08 | Grid overlay only on the Painter's view | Painter needs coordinates; Critic judges the clean art |
| 2026-12-08 | include_contents="none" + state handoff | Constant context size over 30 rounds |
| 2026-12-08 | Subject: sunset countryside house + tree | Simple shapes, room for refinement |

## Status log
- 2026-12-08: docs written; venv + deps installing; code next.
- 2026-12-08: all code written. ADK 2.14.1 API verified (LlmAgent, LoopAgent, exit_loop,
  callbacks, include_contents). LiteLLM converts inline_data → image_url (verified).
  `python -m tests.smoke_offline` PASSES (3 rounds, PNGs saved, exit_loop stops the loop).
- NEXT: user adds API base/key to `.env` → run `python main.py` on VPN → fill README §5.
- 2026-12-08: real API works (key in .env, VPN). Trial 1 (flat canvas) degraded in later rounds →
  switched to a layered canvas + delete_shape + shape list + ≤3 calls/step. Trial with 4 rounds:
  clear improvement, Critic exited at round 4 → stop rule made stricter (round ≥ 5, score 9, or 8
  with no structural problems). Colour parser now strips quotes. VPN drop once → litellm retries.
- Full 30-round run started (console → output_console.txt, log → output/conversation_log.md).
