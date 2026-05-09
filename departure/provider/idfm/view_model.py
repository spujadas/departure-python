import logging
from typing import List

import departure.board.view_model as view_model
import departure.board.contents as contents
import departure.commons.helpers as helpers

logger = logging.getLogger(__name__)


class ViewModelIdfm(view_model.ViewModel):  # pylint: disable=abstract-method
    pass


class ViewModelContentsIdfm(view_model.ViewModelContents):
    def pixels_header(self, station_name: str, station_max_width: int, line_code: str):
        return self.board_text.colour_text_tabbed_row_pixels(
            [
                [station_name, "purple", station_max_width],
                [],
                [],
                [line_code, "purple"],
            ]
        )

    def contents_header(self, station_name: str, station_max_width: int, line_code: str):
        return self.pixels_header(station_name, station_max_width, line_code)

    @staticmethod
    def _is_multiline(data: dict) -> bool:
        codes = {d["line_code"] for d in data.get("departures", [])}
        return len(codes) > 1

    def _label(self, departure: dict, pos: int, show_line: bool) -> list:
        if show_line:
            return [departure["line_code"], "orange"]
        return [helpers.ordinal_fr(pos), "orange"]

    def text_array_departure(
        self, departure: dict, pos: int, destination_max_width: int, show_line: bool = False
    ):
        label = self._label(departure, pos, show_line)
        if departure["mission_code"]:
            # RER / suburban: show mission code then time - destination
            return [
                label,
                [departure["mission_code"], "white"],
                [departure["time"] + " - " + departure["destination"], "orange"],
            ]
        # metro / bus / tram: show destination then time
        return [
            label,
            [departure["destination"], "orange", destination_max_width],
            ["", "orange"],
            [departure["time"], "white"],
        ]

    def pixels_departure(
        self, departure: dict, pos: int, destination_max_width: int, show_line: bool = False
    ):
        return self.board_text.colour_text_tabbed_row_pixels(
            self.text_array_departure(departure, pos, destination_max_width, show_line)
        )

    def contents_1st_departure(self, data: dict, destination_max_width: int):
        if not data["departures"]:
            return self.board_text.colour_text_pixels([["Pas de service", "orange"]])
        show_line = self._is_multiline(data)
        return self.pixels_departure(data["departures"][0], 1, destination_max_width, show_line)

    def contents_2nd_departure(self, data: dict, destination_max_width: int):
        if len(data["departures"]) < 2:
            return [], (0, 0)
        show_line = self._is_multiline(data)
        return self.pixels_departure(data["departures"][1], 2, destination_max_width, show_line)

    def contents_following_departures(
        self, data: dict, display_width: int, row_height: int, destination_max_width: int
    ):
        if data["perturbations"]:
            pixels, size = self.board_text.colour_text_pixels(
                [[data["perturbations"], "red"]]
            )
            return pixels, (size[0] + display_width, size[1])

        if len(data["departures"]) < 3:
            return [], (0, 0)

        show_line = self._is_multiline(data)

        if len(data["departures"]) == 3:
            return self.pixels_departure(data["departures"][2], 3, destination_max_width, show_line)

        return self.board_text.colour_text_tabbed_rows_pixels(
            [
                self.text_array_departure(d, i + 3, destination_max_width, show_line)
                for i, d in enumerate(data["departures"][2:])
            ],
            row_height=row_height,
        )


class ViewModelContentsIdfm_192_32_3(ViewModelContentsIdfm):  # pylint: disable=abstract-method
    def __init__(self):
        self.board_text = contents.BoardText(
            font=contents.read_bdf_font("fonts/10pt_condensed.bdf"),
            colour_map={
                "orange": (255, 204, 0),
                "red": (255, 0, 0),
                "green": (0, 255, 0),
                "white": (255, 255, 255),
                "purple": (255, 0, 255),
            },
            tabs=[[0, "l"], [18, "l"], [42, "l"], [191, "r"]],
        )
        self.destination_max_width = 144
        self.display_width = 192
        self.row_height = 11

    def _following_animation(self, data) -> view_model.SectionAnimation:
        S = view_model.SectionAnimation
        if data["perturbations"]:
            return S.SCROLL_H
        if len(data["departures"]) > 3:
            return S.SCROLL_V
        return S.STATIC

    def next_content(self, data: dict) -> List[view_model.SectionUpdate]:
        if data is None:
            return [view_model.SectionUpdate(i, [], (0, 0)) for i in range(3)]

        p0, s0 = self.contents_1st_departure(data, self.destination_max_width)
        p1, s1 = self.contents_2nd_departure(data, self.destination_max_width)
        p2, s2 = self.contents_following_departures(
            data, self.display_width, self.row_height, self.destination_max_width
        )
        a2 = self._following_animation(data)

        return [
            view_model.SectionUpdate(0, p0, s0),
            view_model.SectionUpdate(1, p1, s1),
            view_model.SectionUpdate(2, p2, s2, a2),
        ]


class ViewModelWebSocketIdfm(view_model.ViewModelWebSocket):
    pass


class ViewModelIdfm_192_32_3_WebSocket(view_model.ViewModel):
    def __init__(self, ws):
        self.view_model_contents = ViewModelContentsIdfm_192_32_3()
        self.view_model_renderer = ViewModelWebSocketIdfm(ws, row_height=11)


class ViewModelContentsIdfm_256_51_4(ViewModelContentsIdfm):  # pylint: disable=abstract-method
    def __init__(self):
        self.board_text = contents.BoardText(
            font=contents.read_bdf_font("fonts/12pt_condensed.bdf"),
            colour_map={
                "orange": (255, 204, 0),
                "red": (255, 0, 0),
                "green": (0, 255, 0),
                "white": (255, 255, 255),
                "purple": (255, 0, 255),
            },
            tabs=[[0, "l"], [20, "l"], [52, "l"], [255, "r"]],
        )
        self.destination_max_width = 200
        self.station_max_width = 156
        self.display_width = 256
        self.row_height = 13

    def _following_animation(self, data) -> view_model.SectionAnimation:
        S = view_model.SectionAnimation
        if data["perturbations"]:
            return S.SCROLL_H
        if len(data["departures"]) > 3:
            return S.SCROLL_V
        return S.STATIC

    def next_content(self, data: dict) -> List[view_model.SectionUpdate]:
        if data is None:
            return [view_model.SectionUpdate(i, [], (0, 0)) for i in range(4)]

        p0, s0 = self.contents_header(
            data["station_name"], self.station_max_width, data["line_code"]
        )
        p1, s1 = self.contents_1st_departure(data, self.destination_max_width)
        p2, s2 = self.contents_2nd_departure(data, self.destination_max_width)
        p3, s3 = self.contents_following_departures(
            data, self.display_width, self.row_height, self.destination_max_width
        )
        a3 = self._following_animation(data)

        return [
            view_model.SectionUpdate(0, p0, s0),
            view_model.SectionUpdate(1, p1, s1),
            view_model.SectionUpdate(2, p2, s2),
            view_model.SectionUpdate(3, p3, s3, a3),
        ]


class ViewModelIdfm_256_51_4_WebSocket(view_model.ViewModel):
    def __init__(self, ws):
        self.view_model_contents = ViewModelContentsIdfm_256_51_4()
        self.view_model_renderer = ViewModelWebSocketIdfm(ws, row_height=13)
