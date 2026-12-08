"""200x200 layered digital canvas backed by Pillow.

Every drawing operation is stored as a *shape* (id, layer, description, paint
function). The visible image is rasterised from all shapes, sorted by layer and
then by creation order. This gives the Painter what a real digital artist has:
- layers: repainting the sky (layer 0) never covers the house (layer 2);
- undo/move: a shape can be deleted by id and redrawn elsewhere without leaving traces.
The output is still an ordinary 200x200 RGB PNG.
"""
from __future__ import annotations

import io
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

from PIL import Image, ImageColor, ImageDraw, ImageFont

CANVAS_SIZE = 200
LAYER_NAMES = {0: "sky/background", 1: "landscape", 2: "objects", 3: "details"}


@dataclass
class Shape:
    id: int
    layer: int
    desc: str
    paint: Callable[[ImageDraw.ImageDraw], None]
    round: int


class Canvas:
    """Holds the drawing. One instance is shared by the Painter's tools and the callbacks."""

    def __init__(self, size: int = CANVAS_SIZE, background: str = "white") -> None:
        self.size = size
        self.background = background
        self.shapes: list[Shape] = []
        self._next_id = 1
        self._cache: Image.Image | None = None
        self.ops_this_round = 0
        self.round = 0

    # ---------- helpers ----------
    def clamp(self, v: float) -> int:
        return max(0, min(self.size - 1, int(round(v))))

    @staticmethod
    def color(value: str) -> tuple[int, int, int]:
        """Parse '#RRGGBB', 'RRGGBB', 'rgb(r,g,b)' or a CSS colour name. Raises ValueError."""
        value = (value or "").strip().strip("'\"` ").strip()  # models sometimes add quotes
        if len(value) == 6 and all(c in "0123456789abcdefABCDEF" for c in value):
            value = "#" + value
        return ImageColor.getrgb(value)[:3]

    @staticmethod
    def layer(value: int) -> int:
        return max(0, min(3, int(value)))

    # ---------- shape management ----------
    def add(self, layer: int, desc: str, paint: Callable[[ImageDraw.ImageDraw], None]) -> Shape:
        shape = Shape(self._next_id, self.layer(layer), desc, paint, self.round)
        self._next_id += 1
        self.shapes.append(shape)
        self._cache = None
        return shape

    def delete(self, shape_id: int) -> Shape | None:
        for i, s in enumerate(self.shapes):
            if s.id == shape_id:
                self._cache = None
                return self.shapes.pop(i)
        return None

    def describe(self, limit: int = 80) -> str:
        """Current shapes in paint order (bottom to top), one per line."""
        ordered = sorted(self.shapes, key=lambda s: (s.layer, s.id))
        lines = [f"id={s.id} L{s.layer}: {s.desc}" for s in ordered]
        if len(lines) > limit:
            lines = [f"... {len(lines) - limit} older shapes not listed ..."] + lines[-limit:]
        return "\n".join(lines) if lines else "(canvas is empty)"

    # ---------- rendering ----------
    @property
    def image(self) -> Image.Image:
        if self._cache is None:
            img = Image.new("RGB", (self.size, self.size), self.background)
            draw = ImageDraw.Draw(img)
            for s in sorted(self.shapes, key=lambda s: (s.layer, s.id)):
                s.paint(draw)
            self._cache = img
        return self._cache

    def png_bytes(self, with_grid: bool = False, scale: int = 1) -> bytes:
        if with_grid:
            img = self.grid_view(scale)
        elif scale > 1:
            img = self.image.resize((self.size * scale, self.size * scale), Image.NEAREST)
        else:
            img = self.image
        buf = io.BytesIO()
        img.save(buf, format="PNG")
        return buf.getvalue()

    def grid_view(self, scale: int = 2) -> Image.Image:
        """Upscaled copy with a labelled 25-px coordinate grid (for the Painter only)."""
        s = self.size * scale
        img = self.image.resize((s, s), Image.NEAREST).convert("RGB")
        d = ImageDraw.Draw(img, "RGBA")
        font = ImageFont.load_default()
        for v in range(0, self.size + 1, 25):
            p = min(v * scale, s - 1)
            alpha = 150 if v % 50 == 0 else 70
            d.line([(p, 0), (p, s)], fill=(128, 128, 128, alpha), width=1)
            d.line([(0, p), (s, p)], fill=(128, 128, 128, alpha), width=1)
            if v < self.size:
                d.text((p + 2, 1), str(v), fill=(255, 0, 255, 255), font=font)
                if v:
                    d.text((1, p + 1), str(v), fill=(255, 0, 255, 255), font=font)
        return img

    def save(self, path: Path) -> Path:
        path.parent.mkdir(parents=True, exist_ok=True)
        self.image.save(path, format="PNG")
        return path


# Shared instance used by the tools and the callbacks.
CANVAS = Canvas()
