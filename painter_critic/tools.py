"""Drawing tools for the Painter agent.

ADK turns each function into a tool: the type hints and the docstring become the
schema the model sees. Every drawing tool rasterises many pixels at once onto a
layer of the 200x200 canvas and returns the new shape's id. Coordinates are
clamped to 0..199.

Layers (painted bottom to top): 0 = sky/background, 1 = landscape (hills, ground),
2 = objects (house, tree, sun), 3 = details (windows, door, outlines, texture).
"""
from __future__ import annotations

from .canvas import CANVAS, LAYER_NAMES


def _ok(layer: int, desc: str, paint) -> str:
    shape = CANVAS.add(layer, desc, paint)
    CANVAS.ops_this_round += 1
    return f"OK: created shape id={shape.id} on layer {shape.layer} ({LAYER_NAMES[shape.layer]}): {desc}"


def _err(e: Exception) -> str:
    return f"ERROR: {e}. Check the arguments and try again."


def fill_background(color: str) -> str:
    """Fill the whole canvas with one colour on layer 0 (sky/background). It never covers shapes on higher layers.

    Args:
        color: Colour name (e.g. 'skyblue') or hex '#RRGGBB'.
    """
    try:
        c = CANVAS.color(color)
        n = CANVAS.size - 1
        return _ok(0, f"fill_background {color}", lambda d: d.rectangle([0, 0, n, n], fill=c))
    except Exception as e:  # noqa: BLE001
        return _err(e)


def draw_rectangle(x1: int, y1: int, x2: int, y2: int, color: str, filled: bool = True, layer: int = 2) -> str:
    """Draw an axis-aligned rectangle from corner (x1,y1) to corner (x2,y2). x grows right, y grows DOWN.

    Args:
        x1: Left x (0-199).
        y1: Top y (0-199).
        x2: Right x (0-199).
        y2: Bottom y (0-199).
        color: Colour name or '#RRGGBB'.
        filled: True for a solid rectangle, False for a 1-px outline.
        layer: 0 sky, 1 landscape, 2 objects, 3 details.
    """
    try:
        c = CANVAS.color(color)
        xs = sorted((CANVAS.clamp(x1), CANVAS.clamp(x2)))
        ys = sorted((CANVAS.clamp(y1), CANVAS.clamp(y2)))
        box = [xs[0], ys[0], xs[1], ys[1]]
        if filled:
            paint = lambda d: d.rectangle(box, fill=c)  # noqa: E731
        else:
            paint = lambda d: d.rectangle(box, outline=c, width=1)  # noqa: E731
        return _ok(layer, f"rectangle ({box[0]},{box[1]})-({box[2]},{box[3]}) {color}"
                          f"{'' if filled else ' outline'}", paint)
    except Exception as e:  # noqa: BLE001
        return _err(e)


def draw_ellipse(cx: int, cy: int, rx: int, ry: int, color: str, filled: bool = True, layer: int = 2) -> str:
    """Draw an ellipse or circle centred at (cx,cy) with horizontal radius rx and vertical radius ry.

    Args:
        cx: Centre x (0-199).
        cy: Centre y (0-199).
        rx: Horizontal radius in pixels (use rx == ry for a circle).
        ry: Vertical radius in pixels.
        color: Colour name or '#RRGGBB'.
        filled: True for a solid shape, False for an outline.
        layer: 0 sky, 1 landscape, 2 objects, 3 details.
    """
    try:
        c = CANVAS.color(color)
        rx, ry = max(1, abs(int(rx))), max(1, abs(int(ry)))
        box = [cx - rx, cy - ry, cx + rx, cy + ry]
        if filled:
            paint = lambda d: d.ellipse(box, fill=c)  # noqa: E731
        else:
            paint = lambda d: d.ellipse(box, outline=c, width=1)  # noqa: E731
        return _ok(layer, f"ellipse centre=({cx},{cy}) rx={rx} ry={ry} {color}"
                          f"{'' if filled else ' outline'}", paint)
    except Exception as e:  # noqa: BLE001
        return _err(e)


def draw_line(x1: int, y1: int, x2: int, y2: int, color: str, width: int = 1, layer: int = 3) -> str:
    """Draw a straight line from (x1,y1) to (x2,y2).

    Args:
        x1: Start x (0-199).
        y1: Start y (0-199).
        x2: End x (0-199).
        y2: End y (0-199).
        color: Colour name or '#RRGGBB'.
        width: Line thickness in pixels (1-20).
        layer: 0 sky, 1 landscape, 2 objects, 3 details.
    """
    try:
        c = CANVAS.color(color)
        w = max(1, min(20, int(width)))
        pts = [(CANVAS.clamp(x1), CANVAS.clamp(y1)), (CANVAS.clamp(x2), CANVAS.clamp(y2))]
        return _ok(layer, f"line {pts[0]}-{pts[1]} {color} width={w}",
                   lambda d: d.line(pts, fill=c, width=w))
    except Exception as e:  # noqa: BLE001
        return _err(e)


def draw_polygon(points: list[list[int]], color: str, filled: bool = True, layer: int = 2) -> str:
    """Draw a polygon through a list of [x, y] points, e.g. a triangle roof [[40,100],[80,60],[120,100]].

    Args:
        points: At least 3 points, each [x, y].
        color: Colour name or '#RRGGBB'.
        filled: True for a solid polygon, False for an outline.
        layer: 0 sky, 1 landscape, 2 objects, 3 details.
    """
    try:
        c = CANVAS.color(color)
        pts = [(CANVAS.clamp(p[0]), CANVAS.clamp(p[1])) for p in points]
        if len(pts) < 3:
            raise ValueError("a polygon needs at least 3 points")
        if filled:
            paint = lambda d: d.polygon(pts, fill=c)  # noqa: E731
        else:
            paint = lambda d: d.polygon(pts, outline=c)  # noqa: E731
        return _ok(layer, f"polygon {[list(p) for p in pts]} {color}", paint)
    except Exception as e:  # noqa: BLE001
        return _err(e)


def draw_pixels(points: list[list[int]], color: str, size: int = 1, layer: int = 3) -> str:
    """Set MANY individual pixels (or small square dots) at once, for fine details like flowers, grass or texture.

    Args:
        points: List of [x, y] positions. Send many points in one call.
        color: Colour name or '#RRGGBB'.
        size: Dot size in pixels (1-5); each point becomes a size x size square.
        layer: 0 sky, 1 landscape, 2 objects, 3 details.
    """
    try:
        c = CANVAS.color(color)
        s = max(1, min(5, int(size)))
        boxes = []
        for p in points:
            x, y = CANVAS.clamp(p[0]), CANVAS.clamp(p[1])
            boxes.append([x, y, min(x + s - 1, 199), min(y + s - 1, 199)])

        def paint(d):
            for b in boxes:
                d.rectangle(b, fill=c)

        return _ok(layer, f"{len(boxes)} dots {color} size={s} near ({boxes[0][0]},{boxes[0][1]})"
                   if boxes else f"0 dots {color}", paint)
    except Exception as e:  # noqa: BLE001
        return _err(e)


def delete_shape(shape_id: int) -> str:
    """Remove a shape you drew earlier (by its id) and repaint what was underneath. Use it to undo a mistake or, followed by a new drawing call, to MOVE or RESIZE an object.

    Args:
        shape_id: The id shown in the shape list / returned when the shape was created.
    """
    removed = CANVAS.delete(int(shape_id))
    if removed is None:
        return f"ERROR: no shape with id={shape_id}. Check the current shape list."
    CANVAS.ops_this_round += 1
    return f"OK: deleted shape id={removed.id} ({removed.desc})"


PAINTER_TOOLS = [fill_background, draw_rectangle, draw_ellipse, draw_line, draw_polygon,
                 draw_pixels, delete_shape]
