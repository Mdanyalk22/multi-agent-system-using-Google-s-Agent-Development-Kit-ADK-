"""ADK callbacks: round bookkeeping, image injection (vision) and per-round saving."""
from __future__ import annotations

import logging
from typing import Optional

from google.genai import types

from .canvas import CANVAS
from .config import OUTPUT_DIR

log = logging.getLogger("painter_critic")

# Soft budget: after this many drawing calls in one round the Painter is asked to wrap up.
PAINTER_TOOL_BUDGET = 25
# Max number of shapes listed as text for the Painter (exact ids/coordinates it used).
SHAPE_LIST_LIMIT = 80


def _image_part(png: bytes) -> types.Part:
    return types.Part(inline_data=types.Blob(mime_type="image/png", data=png))


# ---------------------------------------------------------------- Painter
def painter_before_agent(callback_context) -> Optional[types.Content]:
    """Start of a round: increment the round counter, reset the per-round op count."""
    state = callback_context.state
    state["round"] = int(state.get("round", 0)) + 1
    CANVAS.ops_this_round = 0
    CANVAS.round = state["round"]
    log.info("\n%s ROUND %d %s", "=" * 30, state["round"], "=" * 30)
    return None


def painter_before_model(callback_context, llm_request) -> None:
    """Before EVERY Painter model call: show the current canvas (with coordinate grid)."""
    rnd = callback_context.state.get("round", 1)
    note = (
        f"[Round {rnd}] This is the CURRENT canvas (shown 2x enlarged with a 25-px grid; "
        f"the magenta numbers are real canvas coordinates 0-199, the grid is NOT part of the "
        f"drawing). Drawing calls so far this round: {CANVAS.ops_this_round}."
    )
    note += (
        "\nCURRENT SHAPES (paint order, bottom to top; L = layer; use the id with delete_shape):\n"
        + CANVAS.describe(limit=SHAPE_LIST_LIMIT)
    )
    if CANVAS.ops_this_round >= PAINTER_TOOL_BUDGET:
        note += (
            " You have reached the drawing budget for this round: do NOT call any more "
            "tools. Reply now with a short summary of what you changed."
        )
    llm_request.contents.append(
        types.Content(role="user", parts=[types.Part(text=note),
                                          _image_part(CANVAS.png_bytes(with_grid=True, scale=2))])
    )
    return None


def painter_after_agent(callback_context) -> Optional[types.Content]:
    """End of the Painter's turn: save output/round_NNN.png."""
    rnd = int(callback_context.state.get("round", 1))
    path = CANVAS.save(OUTPUT_DIR / f"round_{rnd:03d}.png")
    callback_context.state["last_image"] = str(path)
    log.info("[system] saved %s (%d drawing calls this round)", path.name, CANVAS.ops_this_round)
    return None


# ---------------------------------------------------------------- Critic
def critic_before_model(callback_context, llm_request) -> None:
    """Before every Critic model call: attach the clean rendered PNG (exactly what was saved)."""
    rnd = callback_context.state.get("round", 1)
    llm_request.contents.append(
        types.Content(role="user", parts=[
            types.Part(text=f"[Round {rnd}] Here is the painting to evaluate (200x200 canvas, "
                            f"shown 2x enlarged; refer to positions in canvas coordinates "
                            f"0-199, origin top-left, y grows downward):"),
            _image_part(CANVAS.png_bytes(with_grid=False, scale=2)),
        ])
    )
    return None
