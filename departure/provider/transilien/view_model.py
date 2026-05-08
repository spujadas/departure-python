import logging
from typing import List

import departure.board.view_model as view_model
import departure.board.contents as contents
import departure.commons.helpers as helpers


logger = logging.getLogger(__name__)


class ViewModelTransilien(view_model.ViewModel):  # pylint: disable=abstract-method
    pass


class ViewModelContentsTransilien(view_model.ViewModelContents):
    def pixels_header(self, station_name: str, station_max_width: int):
        return self.board_text.colour_text_tabbed_row_pixels(
            [
                [station_name, "purple", station_max_width],
                [],
                [],
                ["Transilien", "purple"],
            ]
        )

    def contents_header(self, station_name: str, station_max_width: int):
        return self.pixels_header(station_name, station_max_width)

    def text_array_train_overview(self, train, pos: int, terminus_max_width: int):
        return [
            [helpers.ordinal_fr(pos), "orange"],
            [train["time"], "orange"],
            [train["terminus"], "orange", terminus_max_width],
            [train["mission"], "white"],
        ]

    def pixels_train_overview(self, train, pos: int, terminus_max_width: int):
        return self.board_text.colour_text_tabbed_row_pixels(
            self.text_array_train_overview(train, pos, terminus_max_width)
        )

    def contents_1st_train(self, trains: list, terminus_max_width: int):
        # "Pas de service" if no service
        if len(trains) == 0:
            return self.board_text.colour_text_pixels([["Pas de service", "orange"]])

        # otherwise: 1st train
        return self.pixels_train_overview(trains[0], 1, terminus_max_width)

    def contents_2nd_train(self, trains: list, terminus_max_width: int):
        # nothing if fewer than 2 trains
        if len(trains) < 2:
            return [], (0, 0)

        # otherwise: calling points of 1st train
        return self.pixels_train_overview(trains[1], 2, terminus_max_width)

    def contents_following_missions(
        self, trains: list, terminus_max_width: int, row_height: int
    ):
        # nothing if fewer than 3 trains
        if len(trains) < 3:
            return [], (0, 0)

        # 3rd train if only 3 trains
        if len(trains) == 2:
            return self.pixels_train_overview(trains[2], 3, terminus_max_width)

        # 3rd train onwards if more than 2 trains - limit 10
        return self.board_text.colour_text_tabbed_rows_pixels(
            [
                self.text_array_train_overview(train, i + 3, terminus_max_width)
                for i, train in enumerate(trains[2:10])
            ],
            row_height=row_height,
        )


# pylint: disable=abstract-method
class ViewModelContentsTransilien_192_32_3(ViewModelContentsTransilien):
    def __init__(self):
        self.board_text = contents.BoardText(
            font=contents.read_bdf_font("fonts/10pt_condensed.bdf"),
            colour_map={
                "orange": (255, 204, 0),
                "red": (255, 0, 0),
                "green": (0, 255, 0),
                "white": (255, 255, 255),
            },
            tabs=[[0, "l"], [19, "l"], [45, "l"], [191, "r"]],
        )

        self.terminus_max_width = 106
        self.row_height = 11

    def next_content(self, data: dict) -> List[view_model.SectionUpdate]:
        S = view_model.SectionAnimation
        if data is None or data["trains"] is None:
            return [view_model.SectionUpdate(i, [], (0, 0)) for i in range(3)]

        p0, s0 = self.contents_1st_train(data["trains"], self.terminus_max_width)
        p1, s1 = self.contents_2nd_train(data["trains"], self.terminus_max_width)
        p2, s2 = self.contents_following_missions(
            data["trains"], self.terminus_max_width, self.row_height
        )
        a2 = S.SCROLL_V if len(data["trains"]) > 2 else S.STATIC

        return [
            view_model.SectionUpdate(0, p0, s0),
            view_model.SectionUpdate(1, p1, s1),
            view_model.SectionUpdate(2, p2, s2, a2),
        ]


class ViewModelWebSocketTransilien(view_model.ViewModelWebSocket):
    pass


class ViewModelTransilien_192_32_3_WebSocket(view_model.ViewModel):
    def __init__(self, ws):
        self.view_model_contents = ViewModelContentsTransilien_192_32_3()
        self.view_model_renderer = ViewModelWebSocketTransilien(
            ws, row_height=self.view_model_contents.row_height
        )


# pylint: disable=abstract-method
class ViewModelContentsTransilien_256_51_4(ViewModelContentsTransilien):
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

        self.station_max_width = 198
        self.terminus_max_width = 156
        self.row_height = 13

    def next_content(self, data: dict) -> List[view_model.SectionUpdate]:
        S = view_model.SectionAnimation
        if data is None or data["trains"] is None:
            return [view_model.SectionUpdate(i, [], (0, 0)) for i in range(4)]

        p0, s0 = self.contents_header(
            data["request"]["station_name"], self.station_max_width
        )
        p1, s1 = self.contents_1st_train(data["trains"], self.terminus_max_width)
        p2, s2 = self.contents_2nd_train(data["trains"], self.terminus_max_width)
        p3, s3 = self.contents_following_missions(
            data["trains"], self.terminus_max_width, self.row_height
        )
        a3 = S.SCROLL_V if len(data["trains"]) > 2 else S.STATIC

        return [
            view_model.SectionUpdate(0, p0, s0),
            view_model.SectionUpdate(1, p1, s1),
            view_model.SectionUpdate(2, p2, s2),
            view_model.SectionUpdate(3, p3, s3, a3),
        ]


class ViewModelTransilien_256_51_4_WebSocket(view_model.ViewModel):
    def __init__(self, ws):
        self.view_model_contents = ViewModelContentsTransilien_256_51_4()
        self.view_model_renderer = ViewModelWebSocketTransilien(
            ws, row_height=self.view_model_contents.row_height
        )
