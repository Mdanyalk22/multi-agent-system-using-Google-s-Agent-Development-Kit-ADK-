# plan.md — Painter ↔ Critic Multi-Agent System (Google ADK 2.14.1)

## Goal
Two ADK `LlmAgent`s (Painter, Critic) collaborate in rounds to draw a picture on a
200×200 canvas. Rounds are orchestrated by ADK's `LoopAgent` (max 30 iterations).
The Critic sees the real PNG (vision) and either gives actionable feedback or calls
the built-in `exit_loop` tool to stop.

## Subject (prompt)
> "A cozy countryside scene at sunset: a small red-roofed house with a door and two
> windows standing on a green hill, a tree with a brown trunk and round green crown
> to the right of the house, an orange-yellow sun low in a gradient sky, and a few
> white clouds."

Moderate detail: recognisable shapes, lets the Critic push for refinements
(proportions, colours, details such as chimney, path, fence).

## Requirement → Solution map
| # | Requirement | How it is met |
|---|-------------|---------------|
| 1 | Agents are ADK instances with role instructions | `LlmAgent` Painter + `LlmAgent` Critic in `painter_critic/agents.py` |
| 2 | Canvas 200×200 | `Canvas` class (Pillow) in `painter_critic/canvas.py` |
| 3 | ≥3 drawing tools, multi-pixel | `fill_background`, `draw_rectangle`, `draw_ellipse`, `draw_line`, `draw_polygon`, `draw_pixels` (batch) |
| 4 | Own subject | See above; configurable via `--subject` |
| 5 | Both agents see the rendered image | `before_model_callback` injects PNG as `types.Part(inline_data=...)` |
| 6 | Stop by Critic or after 30 rounds; save every round | `LoopAgent(max_iterations=30)` + `exit_loop`; `after_agent_callback` on Painter saves `output/round_NNN.png` |
| 7 | ADK-native orchestration | Single `runner.run_async(...)` call; no Python round loop |
| 8 | README with run steps, subject, design | `README.md` |
| D | Conversation log | `output/conversation_log.md` written from the ADK event stream |

## Milestones
1. Docs: plan.md, architecture.md, process_plan.md, skill.md, memory.md ✅
2. Env: venv + pinned `requirements.txt`, `.env.example`, `.gitignore`
3. Verify ADK 2.14.1 API (LlmAgent, LoopAgent, exit_loop, callbacks, LiteLlm image parts)
4. Implement canvas + tools → unit smoke test offline (no model)
5. Implement agents + loop + runner + logging
6. Dry-run wiring test with a fake/mocked model (offline)
7. Real run on Lehmus (needs University VPN + API key) → collect round images + log
8. README observations section filled from the real run

## Risks
| Risk | Mitigation |
|------|------------|
| Model guesses coordinates poorly | Painter view has a labelled 25-px grid overlay; tools report what was drawn |
| Context grows over 30 rounds | `include_contents="none"` + state handoff (`{critique}`) keeps prompts short |
| Critic stops too early / never | Instruction: stop only when score ≥ 8/10 and no major issue, never in round 1 |
| Painter does nothing in a round | Instruction requires ≥3 tool calls per round; Critic flags lack of change |
| API only on VPN | All wiring tested offline first; real run done on VPN |
