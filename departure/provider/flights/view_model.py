import unicodedata
from typing import List

import departure.board.contents as contents
import departure.board.view_model as view_model
from . import flights, ui, units

# arrows (top row first), not in the fonts, which are Latin-1 only
ARROW_UP, ARROW_DOWN = "↑", "↓"
_ARROW_UP_ROWS = [0b00100, 0b01110, 0b10101, 0b00100, 0b00100, 0b00100, 0b00100]
_ARROWS = {ARROW_UP: _ARROW_UP_ROWS, ARROW_DOWN: _ARROW_UP_ROWS[::-1]}

TRENDS = {1: ARROW_UP, 0: "", -1: ARROW_DOWN}


def read_font_with_arrows(font_filename):
    font = contents.read_bdf_font(font_filename)
    for character, rows in _ARROWS.items():
        if ord(character) not in font.glyphs_by_codepoint:
            glyph = font.new_glyph_from_data(
                name=f"uni{ord(character):04X}".encode(),
                bbW=5,
                bbH=7,
                advance=6,
                codepoint=ord(character),
            )
            glyph.data = rows[::-1]  # bottom row first
    return font


# pylint: disable=abstract-method
class ViewModelFlights(view_model.ViewModel):
    pass


class ViewModelContentsFlights_192_32_3(view_model.ViewModelContents):
    def __init__(self):
        self.font = read_font_with_arrows("fonts/10pt_condensed.bdf")
        colour_map = {
            "orange": (255, 204, 0),
            "red": (255, 0, 0),
            "green": (0, 255, 0),
            "white": (255, 255, 255),
            "blue": (0, 160, 255),
        }
        # nearest flight: flight, route, type
        self.overview_text = contents.BoardText(
            self.font, colour_map, tabs=[[0, "l"], [52, "l"], [191, "r"]]
        )
        # nearest flight: airline, then altitude, speed and distance
        self.details_text = contents.BoardText(
            self.font, colour_map, tabs=[[0, "l"], [191, "r"]]
        )
        # other flights: flight, route, type, distance
        self.others_text = contents.BoardText(
            self.font, colour_map, tabs=[[0, "l"], [52, "l"], [118, "l"], [191, "r"]]
        )
        self.display_width = 192
        self.row_height = 11
        self.column_gap = 5

    def _width(self, text: str) -> int:
        return sum(self.font[ord(c)].advance for c in text)

    def _in_font(self, character: str) -> bool:
        return ord(character) in self.font.glyphs_by_codepoint

    def _cut(self, text: str, max_width: int) -> str:
        """Replace characters that aren't in font, and cut text to width."""
        result = ""
        for c in text:
            if not self._in_font(c):
                base = unicodedata.normalize("NFD", c)[0]  # without accent
                c = base if self._in_font(base) else "?"
            result += c
        while self._width(result) > max_width:
            result = result[:-1]
        return result.rstrip()

    def _cut_words(self, text: str, max_width: int) -> str:
        """Cut text after a word that fits, or within the first one."""
        result = self._cut(text, max_width)
        if len(result) < len(text.rstrip()) and " " in result:
            if text[len(result)] != " ":
                result = result[: result.rindex(" ")]
        return result.rstrip()

    @staticmethod
    def _label_colour(flight):
        if flight["emergency"]:
            return "red"
        return "blue" if flight["is_tail_number"] else "orange"

    def _overview(self, flight):
        colour = "red" if flight["emergency"] else "orange"
        return self.overview_text.colour_text_tabbed_row_pixels(
            [
                [self._cut(flight["label"], 48), self._label_colour(flight)],
                [self._cut(flights.route_text(flight), 100), "white"],
                [self._cut(flight["type"], 30), colour],
            ]
        )

    def _details(self, flight, system):
        altitude = units.altitude(flight["altitude_ft"], system)
        parts = [
            altitude + TRENDS[flight["trend"]] if altitude else "",
            units.speed(flight["speed_kt"], system),
            units.distance(flight["distance_km"]) + " " + flight["direction"],
        ]
        right = "  ".join(p for p in parts if p)
        left_max_width = self.display_width - self._width(right) - self.column_gap
        left, colour = flight["airline"], "orange"
        if flight["emergency"]:
            left, colour = "EMERGENCY", "red"
        return self.details_text.colour_text_tabbed_row_pixels(
            [[self._cut_words(left, left_max_width), colour], [right, "green"]]
        )

    def _other(self, flight):
        colour = "red" if flight["emergency"] else "orange"
        distance = units.distance(flight["distance_km"]) + " " + flight["direction"]
        return [
            [self._cut(flight["label"], 48), self._label_colour(flight)],
            [self._cut(flights.route_text(flight), 64), "white"],
            [self._cut(flight["type"], 24), colour],
            [distance, "green"],
        ]

    def _centred(self, text, colour):
        pixels, (w, h) = self.details_text.colour_text_pixels([[text, colour]])
        offset = (self.display_width - w) // 2
        return [(x + offset, y, c) for x, y, c in pixels], (self.display_width, h)

    def next_content(self, data) -> List[view_model.SectionUpdate]:
        S = view_model.SectionAnimation
        updates = [view_model.SectionUpdate(i, [], (0, 0)) for i in range(3)]

        if data is None:
            return updates

        if not data["flights"]:
            if data["available"]:
                message = self._centred(ui.no_planes_text(data["radius_km"]), "orange")
            else:
                message = self._centred("No data", "red")
            updates[0] = view_model.SectionUpdate(0, *message)
            clock = self._centred(data["clock"], "white")
            updates[2] = view_model.SectionUpdate(2, *clock)
            return updates

        first, others = data["flights"][0], data["flights"][1:]
        updates[0] = view_model.SectionUpdate(0, *self._overview(first))
        updates[1] = view_model.SectionUpdate(1, *self._details(first, data["units"]))
        if len(others) == 1:
            row = self.others_text.colour_text_tabbed_row_pixels(self._other(others[0]))
            updates[2] = view_model.SectionUpdate(2, *row)
        elif others:
            rows = self.others_text.colour_text_tabbed_rows_pixels(
                [self._other(f) for f in others], row_height=self.row_height
            )
            updates[2] = view_model.SectionUpdate(2, *rows, S.SCROLL_V)
        return updates


class ViewModelWebSocketFlights(view_model.ViewModelWebSocket):
    pass


class ViewModelFlights_192_32_3_WebSocket(ViewModelFlights):
    def __init__(self, ws):
        self.view_model_contents = ViewModelContentsFlights_192_32_3()
        self.view_model_renderer = ViewModelWebSocketFlights(ws, row_height=11)
