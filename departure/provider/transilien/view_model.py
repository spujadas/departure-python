import logging

import departure.board.view_model as view_model
import departure.board.contents as contents
import departure.commons.helpers as helpers

# type hinting
import departure.board.departure_pb2_grpc as departure_pb2_grpc

logger = logging.getLogger(__name__)


class ViewModelTransilien(view_model.ViewModel):  # pylint: disable=abstract-method
    pass


class ViewModelContentsTransilien(view_model.ViewModelContents):
    def pixels_header(self, station_name: str, station_max_width: int):
        return self.board_text.colour_text_tabbed_row_pixels([
            [station_name, "purple", station_max_width],
            [], [],
            ["Transilien", "purple"]])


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

    def contents_following_missions(self, trains: list, terminus_max_width: int, row_height: int):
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


    def next_content(self, data: dict):
        # empty board if called with None
        if data is None or data['trains'] is None:
            return [], (0, 0), [], (0, 0), [], (0, 0)

        # section 0 (top): 1st train
        (
            section_0_content_pixels,
            section_0_content_size,
        ) = self.contents_1st_train(data['trains'], self.terminus_max_width)

        # section 1 (middle): 2nd train
        (
            section_1_content_pixels,
            section_1_content_size,
        ) = self.contents_2nd_train(data['trains'], self.terminus_max_width)

        # section 2 (bottom): 3rd train onwards
        (
            section_2_content_pixels,
            section_2_content_size,
        ) = self.contents_following_missions(data['trains'], self.terminus_max_width, self.row_height)

        return (
            section_0_content_pixels,
            section_0_content_size,
            section_1_content_pixels,
            section_1_content_size,
            section_2_content_pixels,
            section_2_content_size,
        )


class ViewModelProtocolBuffersTransilien(view_model.ViewModelProtocolBuffers):
    pass


class ViewModelTransilien_192_32_3_ProtocolBuffers(view_model.ViewModel):
    def __init__(self, board_manager_stub: departure_pb2_grpc.BoardManagerStub):
        self.view_model_contents = ViewModelContentsTransilien_192_32_3()
        self.view_model_renderer = ViewModelProtocolBuffersTransilien(
            board_manager_stub=board_manager_stub,
            row_height=self.view_model_contents.row_height
        )


    def update(self, data: dict):  # pylint: disable=arguments-differ
        grpc_request_data = []

        (
            section_0_content_pixels,
            section_0_content_size,
            section_1_content_pixels,
            section_1_content_size,
            section_2_content_pixels,
            section_2_content_size,
        ) = self.view_model_contents.next_content(data)

        # section 0: 1st train
        grpc_request_data.append(
            self.view_model_renderer.board_section_update_request_train_overview(0, section_0_content_pixels, section_0_content_size)
        )

        # section 1: 2nd train
        grpc_request_data.append(
            self.view_model_renderer.board_section_update_request_train_overview(1, section_1_content_pixels, section_1_content_size)
        )

        # section 2: 3rd train onwards
        # v-scroll if more than 2 trains
        vertical_scroll = data is not None and data['trains'] is not None and len(data['trains']) > 2
        grpc_request_data.append(
            self.view_model_renderer.board_section_update_request_following_trains_overview(2, vertical_scroll, section_2_content_pixels, section_2_content_size)
        )

        # send gRPC message
        self.view_model_renderer.send_grpc_message(grpc_request_data)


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


    def next_content(self, data: dict):
        # empty board if called with None
        if data is None or data['trains'] is None:
            return [], (0, 0), [], (0, 0), [], (0, 0), [], (0, 0)

        # section 0: header
        (
            section_0_content_pixels,
            section_0_content_size,
        ) = self.contents_header(data['request']['station_name'], self.station_max_width)
        
        # section 1 (top): 1st train
        (
            section_1_content_pixels,
            section_1_content_size,
        ) = self.contents_1st_train(data['trains'], self.terminus_max_width)

        # section 2 (middle): 2nd train
        (
            section_2_content_pixels,
            section_2_content_size,
        ) = self.contents_2nd_train(data['trains'], self.terminus_max_width)

        # section 3 (bottom): 3rd train onwards
        (
            section_3_content_pixels,
            section_3_content_size,
        ) = self.contents_following_missions(data['trains'], self.terminus_max_width, self.row_height)

        return (
            section_0_content_pixels,
            section_0_content_size,
            section_1_content_pixels,
            section_1_content_size,
            section_2_content_pixels,
            section_2_content_size,
            section_3_content_pixels,
            section_3_content_size,
        )


class ViewModelTransilien_256_51_4_ProtocolBuffers(view_model.ViewModel):
    def __init__(self, board_manager_stub: departure_pb2_grpc.BoardManagerStub):
        self.view_model_contents = ViewModelContentsTransilien_256_51_4()
        self.view_model_renderer = ViewModelProtocolBuffersTransilien(
            board_manager_stub=board_manager_stub,
            row_height=self.view_model_contents.row_height
        )


    def update(self, data: dict):  # pylint: disable=arguments-differ
        grpc_request_data = []

        (
            section_0_content_pixels,
            section_0_content_size,
            section_1_content_pixels,
            section_1_content_size,
            section_2_content_pixels,
            section_2_content_size,
            section_3_content_pixels,
            section_3_content_size,
        ) = self.view_model_contents.next_content(data)

        # section 0: header
        grpc_request_data.append(
            self.view_model_renderer.board_section_update_request_header(0, section_0_content_pixels, section_0_content_size)
        )

        # section 1: 1st train
        grpc_request_data.append(
            self.view_model_renderer.board_section_update_request_train_overview(1, section_1_content_pixels, section_1_content_size)
        )

        # section 2: 2nd train
        grpc_request_data.append(
            self.view_model_renderer.board_section_update_request_train_overview(2, section_2_content_pixels, section_2_content_size)
        )

        # section 3: 3rd train onwards
        # v-scroll if more than 3 trains
        vertical_scroll = data is not None and data['trains'] is not None and len(data['trains']) > 2
        grpc_request_data.append(
            self.view_model_renderer.board_section_update_request_following_trains_overview(3, vertical_scroll, section_3_content_pixels, section_3_content_size)
        )

        # send gRPC message
        self.view_model_renderer.send_grpc_message(grpc_request_data)

