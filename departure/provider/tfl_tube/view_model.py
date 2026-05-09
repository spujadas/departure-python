import logging
from typing import List

import departure.board.view_model as view_model
import departure.board.contents as contents
import departure.commons.helpers as helpers


logger = logging.getLogger(__name__)


# pylint: disable=abstract-method
class ViewModelTflTube(view_model.ViewModel):
    pass


class ViewModelContentsTflTube(view_model.ViewModelContents):
    def pixels_header(self, station_name: str, station_max_width: int, line_name: str):
        return self.board_text.colour_text_tabbed_row_pixels(
            [
                [station_name, "purple", station_max_width],
                [],
                [f"{line_name}", "purple"],
            ]
        )

    def contents_header(
        self, station_name: str, station_max_width: int, line_name: str
    ):
        return self.pixels_header(station_name, station_max_width, line_name)

    def pixels_single_line(self, train, pos: str):
        return self.board_text.colour_text_tabbed_row_pixels(
            [
                [pos, "orange"],
                [train["towards"], "orange"],
                [helpers.arrival_time_en(train["time_to_station"]), "orange"],
            ]
        )

    def sort_next_trains(self, next_trains: dict):
        if next_trains is None:
            return None
        return sorted(next_trains.values(), key=lambda a: a["time_to_station"])

    def contents_1st_train(self, next_trains: dict):
        # "No service" if no service
        if len(next_trains) == 0:
            return self.board_text.colour_text_pixels([["No service", "orange"]])

        # otherwise: 1st train
        return self.pixels_single_line(next_trains[0], "1")

    def contents_2nd_train(self, next_trains: dict):
        # nothing if fewer than 2 trains
        if len(next_trains) < 2:
            return [], (0, 0)

        # otherwise: 2nd train
        return self.pixels_single_line(next_trains[1], "2")

    def contents_following_trains(self, next_trains: dict, row_height: int):
        # nothing if fewer than 3 trains
        if len(next_trains) < 3:
            return [], (0, 0)

        # 3rd train if only 3 trains
        if len(next_trains) == 3:
            return self.pixels_single_line(next_trains[2], "3")

        # 3rd-4th trains if more than 3 trains
        return self.board_text.colour_text_tabbed_rows_pixels(
            [
                [
                    ["3", "orange"],
                    [next_trains[2]["towards"], "orange"],
                    [
                        helpers.arrival_time_en(next_trains[2]["time_to_station"]),
                        "orange",
                    ],
                ],
                [
                    ["4", "orange"],
                    [next_trains[3]["towards"], "orange"],
                    [
                        helpers.arrival_time_en(next_trains[3]["time_to_station"]),
                        "orange",
                    ],
                ],
            ],
            row_height=row_height,
        )


# pylint: disable=abstract-method
class ViewModelContentsTflTube_192_32_3(ViewModelContentsTflTube):
    def __init__(self):
        self.board_text = contents.BoardText(
            font=contents.read_bdf_font("fonts/10pt_regular.bdf"),
            colour_map={
                "orange": (255, 204, 0),
                "red": (255, 0, 0),
                "green": (0, 255, 0),
                "white": (255, 255, 255),
            },
            tabs=[[0, "l"], [10, "l"], [191, "r"]],
        )

        self.display_width = 192
        self.row_height = 11

    def next_content(self, data: dict) -> List[view_model.SectionUpdate]:
        S = view_model.SectionAnimation
        if data is None or data["trains"] is None:
            return [view_model.SectionUpdate(i, [], (0, 0)) for i in range(3)]

        next_trains = self.sort_next_trains(data["trains"])
        p0, s0 = self.contents_1st_train(next_trains)
        p1, s1 = self.contents_2nd_train(next_trains)
        p2, s2 = self.contents_following_trains(next_trains, self.row_height)
        a2 = S.SCROLL_V if len(next_trains) > 3 else S.STATIC

        return [
            view_model.SectionUpdate(0, p0, s0),
            view_model.SectionUpdate(1, p1, s1),
            view_model.SectionUpdate(2, p2, s2, a2),
        ]


class ViewModelWebSocketTflTube(view_model.ViewModelWebSocket):
    pass


class ViewModelTflTube_192_32_3_WebSocket(view_model.ViewModel):
    def __init__(self, ws):
        self.view_model_contents = ViewModelContentsTflTube_192_32_3()
        self.view_model_renderer = ViewModelWebSocketTflTube(ws, row_height=11)


# pylint: disable=abstract-method
class ViewModelContentsTflTube_256_51_4(ViewModelContentsTflTube):
    def __init__(self):
        self.board_text = contents.BoardText(
            font=contents.read_bdf_font("fonts/10pt_regular.bdf"),
            colour_map={
                "orange": (255, 204, 0),
                "red": (255, 0, 0),
                "green": (0, 255, 0),
                "white": (255, 255, 255),
                "purple": (255, 0, 255),
            },
            tabs=[[0, "l"], [10, "l"], [255, "r"]],
        )

        self.station_max_width = 156
        self.display_width = 256
        self.row_height = 13

    def next_content(self, data: dict) -> List[view_model.SectionUpdate]:
        S = view_model.SectionAnimation
        if data is None or data["trains"] is None:
            return [view_model.SectionUpdate(i, [], (0, 0)) for i in range(4)]

        next_trains = self.sort_next_trains(data["trains"])
        p0, s0 = self.contents_header(
            data["request"]["station_name"],
            self.station_max_width,
            data["request"]["line_name"],
        )
        p1, s1 = self.contents_1st_train(next_trains)
        p2, s2 = self.contents_2nd_train(next_trains)
        p3, s3 = self.contents_following_trains(next_trains, self.row_height)
        a3 = S.SCROLL_V if len(next_trains) > 3 else S.STATIC

        return [
            view_model.SectionUpdate(0, p0, s0),
            view_model.SectionUpdate(1, p1, s1),
            view_model.SectionUpdate(2, p2, s2),
            view_model.SectionUpdate(3, p3, s3, a3),
        ]


class ViewModelTflTube_256_51_4_WebSocket(view_model.ViewModel):
    def __init__(self, ws):
        self.view_model_contents = ViewModelContentsTflTube_256_51_4()
        self.view_model_renderer = ViewModelWebSocketTflTube(ws, row_height=13)
