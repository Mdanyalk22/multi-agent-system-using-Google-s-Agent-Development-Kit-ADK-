# process_plan.md — execution checklist

## Phase 0 — Environment
- [x] `py -3.13 -m venv .venv` (Python ≥ 3.11)
- [ ] `.venv\Scripts\activate`
- [x] `pip install -r requirements.txt`
- [x] `python -c "import google.adk; print(google.adk.__version__)"` → `2.14.1`
- [ ] Copy `.env.example` → `.env`, fill `LEHMUS_API_BASE`, `LEHMUS_API_KEY`

## Phase 1 — Build (offline)
- [x] canvas.py + tools.py
- [x] canvas rendering checked visually
- [x] callbacks.py + agents.py + main.py
- [x] `python -m tests.smoke_offline` → runs LoopAgent with a scripted fake model;
      checks that round PNGs, the log and exit_loop all work

## Phase 2 — Real run (University VPN on)
- [ ] `python main.py` (optional: `--max-rounds 30 --subject "..."`)
- [ ] Check `output/round_001.png …` and `output/conversation_log.md`
- [ ] If the model misbehaves: tweak instructions in agents.py, then rerun (keep the best run)

## Phase 3 — Deliverables
- [ ] Fill in README "Observations" from the real images
- [ ] Optional: `python make_contact_sheet.py` → `output/progress.png`
- [ ] Make sure `.env` is NOT committed (`.gitignore`)
- [ ] Zip or push: code, requirements.txt, README.md, output/ (images + log)

## Definition of done
Code runs without errors · ≥3 tools · both agents get the image · LoopAgent + exit_loop ·
one PNG per round · log file · README complete.
