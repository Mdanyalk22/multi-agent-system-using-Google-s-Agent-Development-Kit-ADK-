# architecture.md

## Design pattern
**Iterative refinement / Generator–Critic loop**, implemented with ADK workflow agents:

```
Runner (InMemoryRunner) ── one run_async() call
└── LoopAgent "art_studio"  (max_iterations=30)
    ├── LlmAgent "painter"   tools: 6 drawing tools
    │     before_model_callback → inject canvas PNG (with grid) + round info
    │     after_agent_callback  → save output/round_NNN.png
    └── LlmAgent "critic"    tools: exit_loop (ADK built-in)
          before_model_callback → inject clean canvas PNG
          output_key = "critique"  → read by painter next round
```

Why this pattern: a round is exactly *generate → evaluate*; the loop runs until a
quality condition holds. `LoopAgent` gives this natively, `max_iterations` enforces the
30-round cap and `exit_loop` (sets `escalate=True`) lets the Critic end the loop.
No custom Python loop is needed.

## Mermaid
```mermaid
flowchart LR
    U[User: subject prompt] --> L{{LoopAgent max 30}}
    L --> P[Painter LlmAgent]
    P -- tool calls --> C[(Canvas 200x200)]
    C -- PNG + grid --> P
    P -- after_agent: save round_NNN.png --> F[(output/)]
    P --> K[Critic LlmAgent]
    C -- PNG clean --> K
    K -- output_key=critique --> S[(session.state)]
    S -- {critique} in instruction --> P
    K -- exit_loop --> E([Stop])
    K -- feedback --> L
```

## Modules
| File | Responsibility |
|------|----------------|
| `painter_critic/config.py` | Load `.env`, build `LiteLlm` model, constants (size, max rounds, paths) |
| `painter_critic/canvas.py` | Layered `Canvas` (shapes with id + layer 0-3, rendered to RGB 200×200), PNG bytes, grid overlay |
| `painter_critic/tools.py` | 6 drawing tools + delete_shape (typed, docstrings → ADK tool schema) |
| `painter_critic/callbacks.py` | Image injection, round saving, round counter |
| `painter_critic/agents.py` | Painter, Critic, LoopAgent definitions + instructions |
| `main.py` | CLI: build runner, run once, stream events to console + log file |

## Data flow / state
| State key | Writer | Reader |
|-----------|--------|--------|
| `subject` | main.py (initial session state) | both instructions `{subject}` |
| `round` | painter `before_agent_callback` (increments) | callbacks, instructions |
| `critique` | critic `output_key` | painter instruction `{critique?}` |

The canvas itself lives in a process-local `Canvas` object (tools mutate it); images
are sent to the model as `google.genai.types.Part(inline_data=Blob(mime_type="image/png"))`,
which LiteLLM converts to an OpenAI `image_url` (base64 data URL) for Gemma 4.

## Tools (Painter)
| Tool | Why |
|------|-----|
| `fill_background(color)` | Paint the whole canvas / reset in one call |
| `draw_rectangle(x1,y1,x2,y2,color,filled)` | Walls, windows, doors, ground strips |
| `draw_ellipse(cx,cy,rx,ry,color,filled)` | Sun, tree crown, clouds |
| `draw_line(x1,y1,x2,y2,color,width)` | Outlines, trunks, rays, fences |
| `draw_polygon(points,color,filled)` | Roofs, hills, irregular shapes |
| `draw_pixels(points,color)` | Small details, batched (many pixels per call) |

All coordinates are clamped to 0..199; colours accept names or `#RRGGBB`. Each tool
returns a short status string so the model gets textual confirmation too.

## Context control
`include_contents="none"` on both agents: each agent sees only its own current turn
plus the instruction (with `{subject}`, `{round}`, `{critique}`) and the injected image.
This keeps tokens flat over 30 rounds; the image *is* the memory of the drawing.

## Revision after real-model trials (2026-12-08)
- **Layered canvas + `delete_shape`**: on the flat canvas Gemma covered its foreground
  when it repainted the sky, and "moving" left duplicates. Shapes now carry a layer
  (0 sky, 1 landscape, 2 objects, 3 details) and an id; the image is re-rendered bottom-up.
- **Shape list in the Painter's prompt** (ids + exact coordinates) next to the grid image.
- **Small steps**: at most 3 tool calls per response, then look at the canvas again.
- **Stricter Critic**: checks that parts connect and contrast; stops only from round 5
  at score 9, or 8 with no structural problems left.
- **LiteLLM `num_retries=5, timeout=180`**: survives short VPN hiccups.
