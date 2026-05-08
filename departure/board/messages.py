"""
Shared message types for the departure board WebSocket protocol.

These are the Python-side equivalents of the Go structs in messages/messages.go.
Both sides use msgpack for serialisation, so field names must match exactly.
"""

from __future__ import annotations
from dataclasses import dataclass, field, asdict
from typing import List, Optional

import msgpack

import departure.board.movement as mv


# ---------------------------------------------------------------------------
# Wire message types
# ---------------------------------------------------------------------------


@dataclass
class NoMovement:
    x_offset_init: int = 0
    y_offset_init: int = 0


@dataclass
class StaticContent:
    total_duration: int = 0
    x_offset_init: int = 0
    y_offset_init: int = 0


@dataclass
class ScrollingContent:
    step_duration: int = 50
    total_steps: int = 0
    delta_x_per_step: int = 0
    delta_y_per_step: int = 0
    x_offset_init: int = 0
    y_offset_init: int = 0


@dataclass
class Movement:
    no_movement: Optional[NoMovement] = None
    static_content: Optional[StaticContent] = None
    scrolling_content: Optional[ScrollingContent] = None


@dataclass
class BoardSectionContent:
    pixels: bytes = b""
    w: int = 0
    h: int = 0
    repeat_x: bool = False
    repeat_y: bool = False


@dataclass
class BoardSectionUpdateRequest:
    section_index: int = 0
    content: BoardSectionContent = field(default_factory=BoardSectionContent)
    movements: List[Movement] = field(default_factory=list)
    continue_movement: bool = False


@dataclass
class BoardSectionsUpdateRequest:
    requests: List[BoardSectionUpdateRequest] = field(default_factory=list)


@dataclass
class SectionStatus:
    section_index: int = 0
    status: str = "ok"


@dataclass
class BoardSectionsUpdateResponse:
    statuses: List[SectionStatus] = field(default_factory=list)


# ---------------------------------------------------------------------------
# Serialisation helpers
# ---------------------------------------------------------------------------


def encode(request: BoardSectionsUpdateRequest) -> bytes:
    return msgpack.packb(asdict(request), use_bin_type=True)


def decode_response(data: bytes) -> BoardSectionsUpdateResponse:
    d = msgpack.unpackb(data, raw=False)
    return BoardSectionsUpdateResponse(
        statuses=[SectionStatus(**s) for s in d.get("statuses", [])]
    )


def decode_request(data: bytes) -> BoardSectionsUpdateRequest:
    d = msgpack.unpackb(data, raw=False)
    return _request_from_dict(d)


def _request_from_dict(d: dict) -> BoardSectionsUpdateRequest:
    return BoardSectionsUpdateRequest(
        requests=[_section_update_from_dict(r) for r in d.get("requests", [])]
    )


def _section_update_from_dict(d: dict) -> BoardSectionUpdateRequest:
    c = d.get("content", {})
    return BoardSectionUpdateRequest(
        section_index=d.get("section_index", 0),
        content=BoardSectionContent(
            pixels=c.get("pixels", b""),
            w=c.get("w", 0),
            h=c.get("h", 0),
            repeat_x=c.get("repeat_x", False),
            repeat_y=c.get("repeat_y", False),
        ),
        movements=[_movement_from_dict(m) for m in d.get("movements", [])],
        continue_movement=d.get("continue_movement", False),
    )


def _movement_from_dict(d: dict) -> Movement:
    nm = d.get("no_movement")
    sc = d.get("static_content")
    scroll = d.get("scrolling_content")
    return Movement(
        no_movement=NoMovement(**nm) if nm else None,
        static_content=StaticContent(**sc) if sc else None,
        scrolling_content=ScrollingContent(**scroll) if scroll else None,
    )


# ---------------------------------------------------------------------------
# Pixel buffer conversion
# ---------------------------------------------------------------------------


def pixels_to_bytes(pixels, width: int, height: int) -> bytes:
    """Convert a sparse pixel list [(x, y, (r, g, b)), ...] to a flat RGB
    byte buffer of length width*height*3, suitable for wire transmission."""
    buf = bytearray(width * height * 3)
    for x, y, colour in pixels:
        if 0 <= x < width and 0 <= y < height:
            idx = (y * width + x) * 3
            buf[idx] = colour[0]
            buf[idx + 1] = colour[1]
            buf[idx + 2] = colour[2]
    return bytes(buf)


def bytes_to_pixels(pixel_bytes: bytes, width: int, height: int):
    """Convert a flat RGB byte buffer back to a sparse pixel list.
    Black pixels (0,0,0) are omitted as an optimisation."""
    pixels = []
    for y in range(height):
        row = y * width * 3
        for x in range(width):
            idx = row + x * 3
            r, g, b = pixel_bytes[idx], pixel_bytes[idx + 1], pixel_bytes[idx + 2]
            if r or g or b:
                pixels.append((x, y, (r, g, b)))
    return pixels


# ---------------------------------------------------------------------------
# Movement reconstruction (for Python board servers receiving updates)
# ---------------------------------------------------------------------------


def build_movement(movement_list: List[Movement]):
    """Convert a list of wire Movement objects to a departure.board.movement
    object, for use by the Python board servers (pygame/SDL2)."""
    if not movement_list:
        return None

    def build_one(m: Movement):
        if m.no_movement is not None:
            return mv.NoMovement(
                x_offset_init=m.no_movement.x_offset_init,
                y_offset_init=m.no_movement.y_offset_init,
            )
        if m.static_content is not None:
            return mv.StaticContent(
                total_duration=m.static_content.total_duration,
                x_offset_init=m.static_content.x_offset_init,
                y_offset_init=m.static_content.y_offset_init,
            )
        if m.scrolling_content is not None:
            sc = m.scrolling_content
            return mv.ScrollingContent(
                step_duration=sc.step_duration,
                total_steps=sc.total_steps,
                delta_x_per_step=sc.delta_x_per_step,
                delta_y_per_step=sc.delta_y_per_step,
                x_offset_init=sc.x_offset_init,
                y_offset_init=sc.y_offset_init,
            )
        return None

    if len(movement_list) == 1:
        return build_one(movement_list[0])

    segments = [build_one(m) for m in movement_list]
    if any(s is None for s in segments):
        return None
    return mv.MovementCycle(segments)
