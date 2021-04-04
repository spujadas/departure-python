import logging

import departure.board.view_model as view_model
import departure.board.contents as contents
import departure.commons.helpers as helpers

# type hinting
import departure.board.departure_pb2_grpc as departure_pb2_grpc

logger = logging.getLogger(__name__)


# pylint: disable=abstract-method
class ViewModelTflTube(view_model.ViewModel):
    pass


class ViewModelContentsTflTube(view_model.ViewModelContents):
    def pixels_header(self, station_name: str, station_max_width: int, line_name: str):
        return self.board_text.colour_text_tabbed_row_pixels([
            [station_name, "purple", station_max_width],
            [],
            [f"{line_name}", "purple"]])


    def contents_header(self, station_name: str, station_max_width: int, line_name: str):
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
            return self.pixels_single_line(next_trains[1], "3")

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


    def next_content(self, data: dict):
        # empty board if called with None
        if data is None or data['trains'] is None:
            return [], (0, 0), [], (0, 0), [], (0, 0)

        # sort trains by time to station
        next_trains = self.sort_next_trains(data['trains'])

        # section 0 (top): 1st train
        (
            section_0_content_pixels,
            section_0_content_size,
        ) = self.contents_1st_train(next_trains)

        # section 1 (middle): 2nd train
        (
            section_1_content_pixels,
            section_1_content_size,
        ) = self.contents_2nd_train(next_trains)

        # section 2 (bottom): 3rd and 4th trains
        (
            section_2_content_pixels,
            section_2_content_size,
        ) = self.contents_following_trains(next_trains, self.row_height)

        return (
            section_0_content_pixels,
            section_0_content_size,
            section_1_content_pixels,
            section_1_content_size,
            section_2_content_pixels,
            section_2_content_size,
        )


class ViewModelProtocolBuffersTflTube(view_model.ViewModelProtocolBuffers):
    pass


class ViewModelTflTube_192_32_3_ProtocolBuffers(view_model.ViewModel):
    def __init__(self, board_manager_stub: departure_pb2_grpc.BoardManagerStub):
        self.view_model_contents = ViewModelContentsTflTube_192_32_3()
        self.view_model_renderer = ViewModelProtocolBuffersTflTube(board_manager_stub=board_manager_stub, row_height=11)


    # pylint: disable=arguments-differ
    def update(self, data: dict):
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

        # section 2: 3rd and 4th train
        # v-scroll if more than 2 trains
        vertical_scroll = data is not None and data['trains'] is not None and len(data['trains']) > 2
        grpc_request_data.append(
            self.view_model_renderer.board_section_update_request_following_trains_overview(2, vertical_scroll, section_2_content_pixels, section_2_content_size)
        )

        # send gRPC message
        self.view_model_renderer.send_grpc_message(grpc_request_data)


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


    def next_content(self, data: dict):
        # empty board if called with None
        if data is None or data['trains'] is None:
            return [], (0, 0), [], (0, 0), [], (0, 0), [], (0, 0)

        # sort trains by time to station
        next_trains = self.sort_next_trains(data['trains'])

        # section 0: header
        (
            section_0_content_pixels,
            section_0_content_size,
        ) = self.contents_header(data['request']['station_name'], self.station_max_width, data['request']['line_name'])

        # section 1: 1st train
        (
            section_1_content_pixels,
            section_1_content_size,
        ) = self.contents_1st_train(next_trains)

        # section 2: 2nd train
        (
            section_2_content_pixels,
            section_2_content_size,
        ) = self.contents_2nd_train(next_trains)

        # section 3: 3rd and 4th trains
        (
            section_3_content_pixels,
            section_3_content_size,
        ) = self.contents_following_trains(next_trains, self.row_height)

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


class ViewModelTflTube_256_51_4_ProtocolBuffers(view_model.ViewModel):
    def __init__(self, board_manager_stub: departure_pb2_grpc.BoardManagerStub):
        self.view_model_contents = ViewModelContentsTflTube_256_51_4()
        self.view_model_renderer = ViewModelProtocolBuffersTflTube(board_manager_stub=board_manager_stub, row_height=13)


    # pylint: disable=arguments-differ
    def update(self, data: dict):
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

        # section 3: 3rd and 4th trains
        # v-scroll if more than 2 trains
        vertical_scroll = data is not None and data['trains'] is not None and len(data['trains']) > 2
        grpc_request_data.append(
            self.view_model_renderer.board_section_update_request_following_trains_overview(3, vertical_scroll, section_3_content_pixels, section_3_content_size)
        )

        # send gRPC message
        self.view_model_renderer.send_grpc_message(grpc_request_data)
