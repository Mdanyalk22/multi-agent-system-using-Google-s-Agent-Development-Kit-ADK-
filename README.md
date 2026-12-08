# Painter ↔ Critic: a multi-agent drawing system with Google ADK

**Assignment 3, AI Engineering**
Framework: Google ADK 2.14.1 · Model: Gemma 4 31B (Lehmus) via LiteLLM 1.109.1

In this project, two AI agents work together to make a drawing. A **Painter** agent draws
on a 200×200 canvas using drawing tools. A **Critic** agent looks at the actual image and
tells the Painter what to improve. They take turns in rounds until the Critic decides the
picture is finished, or until 30 rounds have passed.

![Progress over 30 rounds](output/progress_overview.png)

---

## 1. How to run

```bash
python --version                     # must be 3.11 or newer (I used 3.13)
python -m venv .venv
.venv\Scripts\activate               # macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
python -c "import google.adk; print(google.adk.__version__)"   # prints 2.14.1
```

Create a `.env` file (copy `.env.example`) and add the API key:

```
LEHMUS_API_KEY=<your key>
```

The API base (`https://api.lehmus-ai.oulu.fi/v1`) and the model ID (`jwwqblcgkizlhxjjbkcp`)
are already set as defaults. Then connect to the University VPN and run:

```bash
python main.py                                  # default subject, up to 30 rounds
python main.py --max-rounds 5                   # shorter test run
python main.py --subject "an orange cat on a blue rug"
```

All results go to the `output/` folder:

| File | What it is |
|------|-----------|
| `round_001.png` … `round_030.png` | the canvas after the Painter's turn in each round |
| `final.png` | the final picture |
| `conversation_log.md` | the full conversation: every tool call, every review |
| `progress_overview.png` | all rounds side by side (the image above) |

*Alternative endpoint:* if Lehmus is unreachable, the course provided an AWS Bedrock
endpoint for the same model. It only needs `LEHMUS_API_BASE`, `LEHMUS_MODEL_ID` and
`LEHMUS_API_KEY` changed in `.env`; no code changes. The key is never committed
(`.env` is in `.gitignore`).

---

## 2. The subject I chose

> *A cozy countryside scene at sunset: a small house with a red triangular roof, a brown
> door and two light-yellow windows, standing on a rolling green hill; a tree with a brown
> trunk and a round green crown to the right of the house; an orange-yellow sun low in the
> sky; a sky that fades from orange near the horizon to blue at the top; and two or three
> small white clouds.*

I chose this because it is made of simple shapes (rectangles, triangles, circles), so
round 1 can already be recognisable. It also has many details the Critic can push on
(windows, door, sky gradient, how the tree is connected), so there is room to improve
over many rounds.

---

## 3. My approach and design pattern

### The pattern: a Generator–Critic loop

The task is a loop: *draw → evaluate → draw again*. I used the **Generator–Critic
(iterative refinement)** pattern and built it with ADK's **`LoopAgent`**:

```
InMemoryRunner  (main.py calls run_async() exactly once)
└── LoopAgent "art_studio"   max_iterations = 30
    ├── LlmAgent "painter"   tools: 6 drawing tools + delete_shape
    └── LlmAgent "critic"    tool:  exit_loop (built into ADK)
```

**Why `LoopAgent`:**
- It repeats `painter → critic` automatically. One iteration is one round.
- `max_iterations=30` gives the 30-round limit with no extra code.
- ADK's built-in `exit_loop` tool lets the Critic end the loop.
- There is **no Python `for` loop** over rounds. `main.py` makes one `run_async()` call,
  and ADK runs all the rounds. This is what the assignment requires.

"art_studio" is just the name I gave the LoopAgent. `LoopAgent` prints a
`DeprecationWarning` in ADK 2.14.1; the assignment allows this.

### How the parts work together (my understanding)

The most important thing I learned is the difference between the **model**, the
**agent** and the **tools**:

| Part | What it is | Its job |
|------|-----------|---------|
| **Gemma 4 31B** | the AI model (the "brain") | looks at images, reads text, **decides** what to do. It can only output text or tool calls; it **cannot draw images itself** |
| **LlmAgent** (painter, critic) | an ADK object: instruction + tools + callbacks | **sends** requests to Gemma and **executes** the tool calls Gemma returns |
| **Tools** (`tools.py`) | plain Python functions | the "hands": turn numbers and colours into pixels |
| **Canvas** (`canvas.py`) | Pillow image with layers | the "paper" |
| **LiteLlm** | adapter | translates between ADK's format and the OpenAI format that Lehmus speaks |
| **Lehmus API** | university server | the door to the model (needs the VPN) |

Both agents use the **same** Gemma model. They behave differently only because they get
different instructions, different tools and a different version of the image.

**How a drawing command becomes pixels:**

1. The Painter agent sends Gemma one request containing everything: the instruction, the
   **tool menu** (ADK builds it automatically from each function's name, type hints and
   docstring), and the current canvas image. Gemma never sees my Python code; it only
   sees this menu.
2. Gemma replies with a structured tool call, for example
   `draw_ellipse(cx=40, cy=45, rx=15, ry=15, color="#FFB300", layer=2)`.
3. LiteLlm translates it back. ADK parses the JSON arguments into Python values, looks up
   the function by name, and calls my Python function with those values.
4. My function draws the shape with Pillow and returns `"OK: created shape id=5 …"`.
5. ADK sends that result plus a **new image** of the canvas back to Gemma, and the cycle
   repeats until Gemma answers with plain text (its summary for the round).

If Gemma ever asks for a tool that doesn't exist (e.g. `draw_cat`), ADK doesn't crash;
it replies "Tool not found, available tools: …" and Gemma tries again. My tools also catch
bad values and return a readable `ERROR:` message instead of crashing.

---

## 4. The agents and their instructions

**Painter** (`LlmAgent`, name `painter`). Its instruction tells it:
- it is a digital pixel artist drawing on a 200×200 canvas **only by calling tools**;
- how coordinates work (**y grows downward**);
- to build the scene back to front in round 1, and in later rounds to fix **every point
  of the Critic's feedback** without starting over;
- to use the right layer, and to use `delete_shape` + redraw to move something;
- to work in small steps (at most 3 tool calls, then look at the canvas again);
- to finish each round with a short text summary.

**Critic** (`LlmAgent`, name `critic`). Its instruction tells it:
- it is an art teacher evaluating the **actual image**, and must judge only what it
  **sees**, not what the Painter claims;
- to answer in a fixed format: *Score, What works well, What should change, Suggestions
  for the next iteration* (with coordinates and hex colours, so the feedback is actionable);
- to check that parts are connected (trunk touches crown and ground, roof sits on walls)
  and that details are visible;
- a **stopping rule**: only from round 5, with a score of 9/10 (or 8/10 with no
  structural problems left). Then it writes `VERDICT: FINISHED` and calls `exit_loop`.

**How the feedback reaches the Painter:** the Critic has `output_key="critique"`, so ADK
saves its review in the session state. The Painter's instruction contains `{critique?}`,
so ADK puts the latest review into the Painter's prompt in the next round. The agents never
call each other directly; they communicate through the shared state.

Both agents use `include_contents="none"`, so they don't receive the whole chat history.
This keeps the prompt the same size over 30 rounds. The image itself works as the memory
of the drawing.

---

## 5. The tools and why I chose them

| Tool | Why |
|------|-----|
| `fill_background(color)` | paints the whole sky in one call |
| `draw_rectangle(x1,y1,x2,y2,color,filled,layer)` | walls, door, windows, sky bands |
| `draw_ellipse(cx,cy,rx,ry,color,filled,layer)` | sun, tree crown, clouds, hill |
| `draw_line(x1,y1,x2,y2,color,width,layer)` | tree trunk, outlines, roof edges |
| `draw_polygon(points,color,filled,layer)` | roof triangle, hills, any shape |
| `draw_pixels(points,color,size,layer)` | small details, many dots in one call |
| `delete_shape(shape_id)` | undo a mistake; delete + redraw = move or resize |

Every drawing tool draws **many pixels per call**, as the assignment recommends. The tools
keep coordinates inside 0–199, accept colour names or hex codes (and strip extra quotes the
model sometimes adds), and return the new shape's id.

### The layered canvas: a design decision I made after testing

My first version was a normal flat canvas. In the first real test, round 1 looked good,
but the later rounds got **worse**:
- when the Painter repainted the sky to fix the gradient, it **covered the roof and the tree**;
- when it "moved" the sun, it drew a new one and **left the old one**, so there were two suns.

So I changed the canvas. Every shape is now stored with an **id** and a **layer**
(0 = sky, 1 = landscape, 2 = objects, 3 = details), and the image is redrawn from the bottom
layer up after each change. Now repainting the sky can never cover the house. I also added
`delete_shape` and gave the Painter a text list of all current shapes with their exact
coordinates. The saved output is still a normal 200×200 PNG.

---

## 6. How I used the hints

| Hint | What I understood | What I did |
|------|-------------------|-----------|
| **The Painter and Critic should "see" the canvas; don't make the Painter guess** | The model needs the image in its input, not only a text description. The Painter must see its own result to place things correctly. | A `before_model_callback` attaches the current canvas image before **every** model call. The Painter gets it after each tool call, enlarged 2× with a labelled 25-px coordinate grid and a list of its shapes. The Critic gets the clean image, exactly what is saved. |
| **ADK passes images as `types.Part` with `inline_data`; LiteLLM converts them to the OpenAI vision format** | I don't send images myself. I add an image part to ADK's request, and LiteLLM turns it into an `image_url` for Gemma. | `types.Part(inline_data=types.Blob(mime_type="image/png", data=png_bytes))` in `callbacks.py`. I checked that LiteLLM converts it to `{"type": "image_url", "url": "data:image/png;base64,…"}`, and tested it by sending a red circle: the model answered "I see a red circle." |
| **Structure the instructions carefully: the Painter knows it is drawing, the Critic knows it is evaluating visual output** | The roles must be clearly separated, or the model gets confused. | The Painter's instruction starts with "You are the PAINTER… you draw ONLY by calling your drawing tools". The Critic's starts with "You are the CRITIC… you receive the ACTUAL rendered image… judge ONLY what you SEE". The Critic has a fixed answer format. |
| **Use ADK mechanisms to control rounds and stopping: `max_iterations`, built-in `exit_loop`** | The loop and the stop must be done by ADK, not by my Python code. | `LoopAgent(max_iterations=30)` plus the Critic's only tool, `exit_loop`. When the Critic calls it, ADK sets `escalate=True` and the loop stops. |
| **Save intermediate images with round numbers** | Each round must leave a file, so the progress is visible. | `after_agent_callback` on the Painter saves `output/round_NNN.png` (e.g. `round_001.png`) at the end of every Painter turn. |

---

## 7. Results and observations

### What happened in my run

- **Rounds:** 30. The **Critic stopped the run itself** in round 30: it gave 9/10, wrote
  `VERDICT: FINISHED` and called `exit_loop`. The log shows
  `CRITIC called exit_loop → the loop stops.` This happened to be the same round as the
  30-round limit.
- **Critic scores per round:**
  `6 6 7 7 7 7 6 7 6 7 | 7 6 6 7 6 7 6 7 7 7 | 7 6 6 7 7 6 8 8 7 9`
- **Tool calls:** 530 in total. `draw_rectangle` 188, `draw_ellipse` 37, `draw_line` 33,
  `draw_polygon` 20, `fill_background` 1. No tool errors.
- In an earlier 4-round test run, the Critic stopped by itself at round 4 (8/10). After that
  I made the stopping rule stricter, because the picture still had obvious problems.

| Round 1 | Round 15 | Round 30 (final) |
|:-:|:-:|:-:|
| ![r1](output/round_001.png) | ![r15](output/round_015.png) | ![r30](output/round_030.png) |

### What went well

- **Round 1 was already recognisable**: house, red roof, door, tree, sun, clouds, hill.
- **The Critic really looked at the image.** For example, it once wrote: *"House windows:
  these are missing. The painter claimed to add them, but they are not visible."* That shows
  it judged the picture, not the Painter's text.
- **The feedback was specific and actionable** (positions, hex colours), and the Painter
  followed it. Recurring problems were fixed by the end: the windows became clearly yellow,
  the roof got a dark outline, the trunk was connected to the crown and the ground, and the
  sun became a separate round disc.
- **The layered canvas worked.** The sky was repainted many times (rounds 2–8 and later)
  and never again covered the house or the tree.
- **The final image (round 30) contains every element** of the subject.

### What went wrong

- **Progress was not steady.** The scores stayed at 6–7 for most of the run. Some rounds
  made things worse: in rounds 9–15 the house became smaller and moved down (in round 15 it
  is partly cut off at the bottom), and in rounds 20–23 white blocks appeared next to the
  house. It recovered later.
- **The sky gradient was never smooth.** The model only made horizontal colour bands. The
  Critic mentioned this almost every round, but with rectangles alone a real gradient is hard.
- **The Painter did not use all its tools.** It never used `delete_shape` or `draw_pixels`.
  Instead of deleting a wrong shape, it painted new shapes over it. That works, but it
  creates many hidden shapes. Most of its work was rectangles (188 of 530 calls).
- **The tree trunk** ended up as a very thin, long line in the last rounds. The Critic
  accepted it as "connected", but it looks a bit unnatural.
- **The final 9/10 came in the last allowed round.** The Critic's instruction says which
  round it is ("round 30 of at most 30"), so it is possible this influenced the score.

### What I learned

- The model is good at **judging** pictures, but less precise at **placing** shapes. Giving
  it the image after every step, a coordinate grid and the exact shape list made a big
  difference.
- **Tool design matters as much as the prompt.** The flat canvas made the Painter destroy
  its own work; layers fixed that without changing the model.
- The model only knows my tools from their **names and docstrings**, so clear docstrings
  (e.g. "y grows DOWN") directly improve the drawing.
- The Critic is the quality controller, but it is the **same model** as the Painter. It is
  honest about problems, but it cannot force the Painter to fix them in one round.

---

## 8. Project structure

```
main.py                      entry point: builds everything, one run_async() call, writes the log
painter_critic/config.py     reads .env, builds the LiteLlm model, default subject
painter_critic/agents.py     Painter, Critic, LoopAgent and their instructions
painter_critic/callbacks.py  round counter, sends the image to the model, saves round_NNN.png
painter_critic/tools.py      the 7 Painter tools
painter_critic/canvas.py     layered 200x200 canvas (Pillow), PNG export, grid view
requirements.txt             pinned versions (google-adk==2.14.1, litellm==1.109.1)
.env.example                 template for the API key (the real .env is not submitted)
output/                      round images, final.png, conversation_log.md
plan.md, architecture.md, process_plan.md, skill.md, memory.md   my planning notes
flow_design.html, roles_explained.html                           visual explanations
```
