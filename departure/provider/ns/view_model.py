import logging
from typing import List

import departure.board.view_model as view_model
import departure.board.contents as contents
import departure.commons.helpers as helpers


from . import data as ns_data

logger = logging.getLogger(__name__)


class ViewModelNS(view_model.ViewModel):
    pass


class ViewModelContentsNS(view_model.ViewModelContents):
    def pixels_header(self, station_name):
        return self.board_text.colour_text_tabbed_row_pixels(
            [[station_name, "purple"], [], [], [], ["NS", "purple"]]
        )

    def contents_header(self, station_name):
        return self.pixels_header(station_name)

    def pixels_train_overview(self, train, pos: int, destination_max_width: int):
        return self.board_text.colour_text_tabbed_row_pixels(
            self.text_array_train_overview(train, pos, destination_max_width)
        )

    def text_array_train_overview(self, train, pos: int, destination_max_width: int):
        if train["actual_time"] == train["planned_time"]:
            time_colour = "green"
        else:
            time_colour = "red"

        return [
            [helpers.ordinal_en(pos), "orange"],
            [train["actual_time"], time_colour],
            [train["track"], "white"],
            [train["direction"], "orange", destination_max_width],  # 106 for 192
            [train["train_number"], "white"],
        ]

    def pixels_train_details(self, train: dict, current_station_ns_code: str):
        stops = []
        index_last_station = len(train["schedule"]) - 1

        stations_by_uic = ns_data.STATIONS_BY_UIC
        current_station_uic = ns_data.STATIONS_BY_NS_CODE[current_station_ns_code][
            "uic"
        ]
        before_current_station = True
        index_after_current_station = 0

        for i, stop in enumerate(train["schedule"]):
            # ignore stops before current stop
            if stop["stop_uic"] == current_station_uic:
                before_current_station = False
                index_after_current_station = i + 1
                continue

            if before_current_station:
                continue

            # display schedule after current station

            ## list formatting (e.g. Oxford comma)
            if i == index_after_current_station:
                pass
            elif i == index_last_station:
                stops.append([", and ", "orange"])
            else:
                stops.append([", ", "orange"])

            ## resolve name
            if stop["stop_uic"] in stations_by_uic:
                stop_name = stations_by_uic[stop["stop_uic"]]["name_medium"]
            else:  # don't attempt to resolve using UIC if stop is outside NL
                stop_name = f"{stop['stop_name']}"
            stops.append([f"{stop_name} ", "orange"])

            if stop["actual_time"] == stop["planned_time"]:
                time_colour = "green"
            else:
                time_colour = "red"

            stops.append([f'({stop["actual_time"]})', time_colour])

        return self.board_text.colour_text_pixels(
            [["Calling at: ", "orange"]]
            + stops
            + [[" (" + train["train_category"] + ")", "orange"]]
        )

    def contents_1st_train_overview(
        self, trains: list, current_station_ns_code: str, destination_max_width: int
    ):
        if len(trains) == 0:  # "No service" if no service
            return self.board_text.colour_text_pixels([["No service", "orange"]])
        else:  # otherwise: 1st train
            return self.pixels_train_overview(trains[0], 1, destination_max_width)

    def contents_1st_train_details(self, trains: list, current_station_ns_code: str):
        if len(trains) == 0:  # nothing if no service
            return [], (0, 0)
        else:  # otherwise: calling points of 1st train
            return self.pixels_train_details(trains[0], current_station_ns_code)

    def contents_following_trains_overview(
        self, trains: list, row_height: int, destination_max_width: int
    ):
        if len(trains) < 2:  # nothing if fewer than 2 trains
            return [], (0, 0)

        if len(trains) == 2:  # 2nd train (if only 2 trains)
            return self.pixels_train_overview(trains[1], 2, destination_max_width)

        # default: 2nd train onwards (if more than 2 trains)
        return self.board_text.colour_text_tabbed_rows_pixels(
            [
                self.text_array_train_overview(train, i + 2, destination_max_width)
                for i, train in enumerate(trains[1:])
            ],
            row_height=row_height,
        )


# pylint: disable=abstract-method
class ViewModelContentsNS_192_32_3(ViewModelContentsNS):
    def __init__(self):
        self.board_text = contents.BoardText(
            font=contents.read_bdf_font("fonts/10pt_condensed.bdf"),
            colour_map={
                "orange": (255, 204, 0),
                "red": (255, 0, 0),
                "green": (0, 255, 0),
                "white": (255, 255, 255),
            },
            tabs=[[0, "l"], [20, "l"], [58, "r"], [62, "l"], [191, "r"]],
        )

    def next_content(self, data: dict) -> List[view_model.SectionUpdate]:
        S = view_model.SectionAnimation
        if data is None or data["trains"] is None:
            return [
                view_model.SectionUpdate(0, [], (0, 0)),
                view_model.SectionUpdate(1, [], (0, 0), S.SCROLL_H, 192),
                view_model.SectionUpdate(2, [], (0, 0)),
            ]

        station_code = data["request"]["station_ns_code"]
        p0, s0 = self.contents_1st_train_overview(data["trains"], station_code, 106)
        p1, s1 = self.contents_1st_train_details(data["trains"], station_code)
        p2, s2 = self.contents_following_trains_overview(data["trains"], 11, 106)
        a2 = S.SCROLL_V if len(data["trains"]) > 2 else S.STATIC

        return [
            view_model.SectionUpdate(0, p0, s0),
            view_model.SectionUpdate(1, p1, s1, S.SCROLL_H, 192),
            view_model.SectionUpdate(2, p2, s2, a2),
        ]


class ViewModelWebSocketNS(view_model.ViewModelWebSocket):
    pass


class ViewModelNS_192_32_3_WebSocket(view_model.ViewModel):
    def __init__(self, ws):
        self.view_model_contents = ViewModelContentsNS_192_32_3()
        self.view_model_renderer = ViewModelWebSocketNS(ws, row_height=11)


# pylint: disable=abstract-method
class ViewModelContentsNS_256_51_4(ViewModelContentsNS):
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
            tabs=[[0, "l"], [28, "l"], [66, "r"], [70, "l"], [255, "r"]],
        )

    def next_content(self, data: dict) -> List[view_model.SectionUpdate]:
        S = view_model.SectionAnimation
        if data is None or data["trains"] is None:
            return [
                view_model.SectionUpdate(0, [], (0, 0)),
                view_model.SectionUpdate(1, [], (0, 0)),
                view_model.SectionUpdate(2, [], (0, 0), S.SCROLL_H, 256),
                view_model.SectionUpdate(3, [], (0, 0)),
            ]

        station_code = data["request"]["station_ns_code"]
        p0, s0 = self.contents_header(data["request"]["station_name"])
        p1, s1 = self.contents_1st_train_overview(data["trains"], station_code, 106)
        p2, s2 = self.contents_1st_train_details(data["trains"], station_code)
        p3, s3 = self.contents_following_trains_overview(data["trains"], 13, 106)
        a3 = S.SCROLL_V if len(data["trains"]) > 2 else S.STATIC

        return [
            view_model.SectionUpdate(0, p0, s0),
            view_model.SectionUpdate(1, p1, s1),
            view_model.SectionUpdate(2, p2, s2, S.SCROLL_H, 256),
            view_model.SectionUpdate(3, p3, s3, a3),
        ]


class ViewModelNS_256_51_4_WebSocket(view_model.ViewModel):
    def __init__(self, ws):
        self.view_model_contents = ViewModelContentsNS_256_51_4()
        self.view_model_renderer = ViewModelWebSocketNS(ws, row_height=13)
