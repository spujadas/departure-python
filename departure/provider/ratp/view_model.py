import logging
from typing import List

import departure.board.view_model as view_model
import departure.board.contents as contents
import departure.commons.helpers as helpers

logger = logging.getLogger(__name__)


class ViewModelRatp(view_model.ViewModel):  # pylint: disable=abstract-method
    pass


class ViewModelContentsRatp(view_model.ViewModelContents):
    def pixels_header(self, station_name: str, station_max_width: int, line_name: str):
        return self.board_text.colour_text_tabbed_row_pixels(
            [
                [station_name, "purple", station_max_width],
                [],
                [],
                [f"RATP ligne {line_name}", "purple"],
            ]
        )

    def contents_header(
        self, station_name: str, station_max_width: int, line_name: str
    ):
        return self.pixels_header(station_name, station_max_width, line_name)

    def text_array_mission_overview(
        self, mission, pos: int, metro_bus_destination_max_width: int
    ):
        # metro, bus
        if mission["code"] is None:
            return [
                [helpers.ordinal_fr(pos), "orange"],
                [mission["destinationName"], "orange", metro_bus_destination_max_width],
                ["", "orange"],
                [mission["message"], "white"],
            ]

        # RER
        return [
            [helpers.ordinal_fr(pos), "orange"],
            [mission["code"], "white"],
            [mission["message"] + " - " + mission["destinationName"], "orange"],
        ]

    def pixels_mission_overview(
        self, mission, pos: str, metro_bus_destination_max_width: int
    ):
        return self.board_text.colour_text_tabbed_row_pixels(
            self.text_array_mission_overview(
                mission, pos, metro_bus_destination_max_width
            )
        )

    def contents_1st_mission(
        self, departures: dict, metro_bus_destination_max_width: int
    ):
        # "Pas de service" if no service
        if len(departures["missions"]) == 0:
            return self.board_text.colour_text_pixels([["Pas de service", "orange"]])

        # otherwise: 1st mission
        return self.pixels_mission_overview(
            departures["missions"][0], 1, metro_bus_destination_max_width
        )

    def contents_2nd_mission(
        self, departures: dict, metro_bus_destination_max_width: int
    ):
        # nothing if fewer than 2 trains
        if len(departures["missions"]) < 2:
            return [], (0, 0)

        # otherwise: 2nd mission
        return self.pixels_mission_overview(
            departures["missions"][1], 2, metro_bus_destination_max_width
        )

    def contents_following_missions(
        self,
        departures: dict,
        display_width: int,
        row_height: int,
        metro_bus_destination_max_width: int,
    ):
        # disruptions if any
        if departures["perturbations"]:
            (content_pixels, content_pixels_size) = self.board_text.colour_text_pixels(
                [[departures["perturbations"], "red"]]
            )

            # adjust space before repeating
            content_pixels_size = (
                content_pixels_size[0] + display_width,
                content_pixels_size[1],
            )

            return (content_pixels, content_pixels_size)

        # nothing if fewer than 3 trains
        if len(departures["missions"]) < 3:
            return [], (0, 0)

        # 3rd train (if only 3 trains)
        if len(departures["missions"]) == 3:
            return self.pixels_mission_overview(
                departures["missions"][2], 3, metro_bus_destination_max_width
            )

        # 3rd train onwards (if more than 3 trains)
        return self.board_text.colour_text_tabbed_rows_pixels(
            [
                self.text_array_mission_overview(
                    mission, i + 3, metro_bus_destination_max_width
                )
                for i, mission in enumerate(departures["missions"][2:])
            ],
            row_height=row_height,
        )


class ViewModelContentsRatp_192_32_3(
    ViewModelContentsRatp
):  # pylint: disable=abstract-method
    def __init__(self):
        self.board_text = contents.BoardText(
            font=contents.read_bdf_font("fonts/10pt_condensed.bdf"),
            colour_map={
                "orange": (255, 204, 0),
                "red": (255, 0, 0),
                "green": (0, 255, 0),
                "white": (255, 255, 255),
            },
            tabs=[[0, "l"], [18, "l"], [42, "l"], [191, "r"]],
        )

        self.metro_bus_destination_max_width = 144
        self.display_width = 192
        self.row_height = 11

    def _following_animation(self, departures) -> view_model.SectionAnimation:
        S = view_model.SectionAnimation
        if departures["perturbations"]:
            return S.SCROLL_H
        if len(departures["missions"]) > 3:
            return S.SCROLL_V
        return S.STATIC

    def next_content(self, data: dict) -> List[view_model.SectionUpdate]:
        S = view_model.SectionAnimation
        if data is None or data["departures"] is None:
            return [view_model.SectionUpdate(i, [], (0, 0)) for i in range(3)]

        d = data["departures"]
        p0, s0 = self.contents_1st_mission(d, self.metro_bus_destination_max_width)
        p1, s1 = self.contents_2nd_mission(d, self.metro_bus_destination_max_width)
        p2, s2 = self.contents_following_missions(
            d, self.display_width, self.row_height, self.metro_bus_destination_max_width
        )
        a2 = self._following_animation(d)

        return [
            view_model.SectionUpdate(0, p0, s0),
            view_model.SectionUpdate(1, p1, s1),
            view_model.SectionUpdate(2, p2, s2, a2),
        ]


class ViewModelWebSocketRatp(view_model.ViewModelWebSocket):
    pass


class ViewModelRatp_192_32_3_WebSocket(view_model.ViewModel):
    def __init__(self, ws):
        self.view_model_contents = ViewModelContentsRatp_192_32_3()
        self.view_model_renderer = ViewModelWebSocketRatp(ws, row_height=11)


class ViewModelContentsRatp_256_51_4(
    ViewModelContentsRatp
):  # pylint: disable=abstract-method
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

        self.metro_bus_destination_max_width = 200
        self.station_max_width = 156
        self.display_width = 256
        self.row_height = 13

    def _following_animation(self, departures) -> view_model.SectionAnimation:
        S = view_model.SectionAnimation
        if departures["perturbations"]:
            return S.SCROLL_H
        if len(departures["missions"]) > 3:
            return S.SCROLL_V
        return S.STATIC

    def next_content(self, data) -> List[view_model.SectionUpdate]:
        S = view_model.SectionAnimation
        if data is None or data["departures"] is None:
            return [view_model.SectionUpdate(i, [], (0, 0)) for i in range(4)]

        d = data["departures"]
        p0, s0 = self.contents_header(
            d["station_name"], self.station_max_width, d["line_code"]
        )
        p1, s1 = self.contents_1st_mission(d, self.metro_bus_destination_max_width)
        p2, s2 = self.contents_2nd_mission(d, self.metro_bus_destination_max_width)
        p3, s3 = self.contents_following_missions(
            d, self.display_width, self.row_height, self.metro_bus_destination_max_width
        )
        a3 = self._following_animation(d)

        return [
            view_model.SectionUpdate(0, p0, s0),
            view_model.SectionUpdate(1, p1, s1),
            view_model.SectionUpdate(2, p2, s2),
            view_model.SectionUpdate(3, p3, s3, a3),
        ]


class ViewModelRatp_256_51_4_WebSocket(view_model.ViewModel):
    def __init__(self, ws):
        self.view_model_contents = ViewModelContentsRatp_256_51_4()
        self.view_model_renderer = ViewModelWebSocketRatp(ws, row_height=13)
