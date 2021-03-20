import logging

import departure.board.view_model as view_model
import departure.board.contents as contents
import departure.commons.helpers as helpers
import departure.board.departure_pb2 as departure_pb2

# type hinting
import departure.board.departure_pb2_grpc as departure_pb2_grpc

from . import data as ns_data

logger = logging.getLogger(__name__)


class ViewModelNS(view_model.ViewModel):
    pass


class ViewModelContentsNS(view_model.ViewModelContents):
    def pixels_header(self, station_name):
        return self.board_text.colour_text_tabbed_row_pixels([
            [station_name, "purple"],
            [], [], [],
            ["NS", "purple"]])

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
        current_station_uic = ns_data.STATIONS_BY_NS_CODE[current_station_ns_code]["uic"]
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
    
    def contents_1st_train_overview(self, trains: list, current_station_ns_code: str, destination_max_width: int):
        if len(trains) == 0:  # "No service" if no service
            return self.board_text.colour_text_pixels([["No service", "orange"]])
        else:  # otherwise: 1st train
            return self.pixels_train_overview(trains[0], 1, destination_max_width)

    def contents_1st_train_details(self, trains: list, current_station_ns_code: str):
        if len(trains) == 0:  # nothing if no service
            return [], (0, 0)
        else:  # otherwise: calling points of 1st train
            return self.pixels_train_details(trains[0], current_station_ns_code)

    def contents_following_trains_overview(self, trains: list, row_height: int, destination_max_width: int):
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

    def next_content(self, data: dict):
        # empty board if called with None
        if data is None or data['trains'] is None:
            return [], (0, 0), [], (0, 0), [], (0, 0)

        # section 0 (top): 1st train overview
        (
            section_0_content_pixels,
            section_0_content_size,
        ) = self.contents_1st_train_overview(data['trains'], data['request']['station_ns_code'], 106)

        # section 1 (middle): 1st train details (calling points)
        (
            section_1_content_pixels,
            section_1_content_size,
        ) = self.contents_1st_train_details(data['trains'], data['request']['station_ns_code'])

        # section 2 (bottom): 2nd and following train overview
        (
            section_2_content_pixels,
            section_2_content_size,
        ) = self.contents_following_trains_overview(data['trains'], 11, 106)

        return (
            section_0_content_pixels,
            section_0_content_size,
            section_1_content_pixels,
            section_1_content_size,
            section_2_content_pixels,
            section_2_content_size,
        )


class ViewModelProtocolBuffersNS(view_model.ViewModelProtocolBuffers):
    pass


class ViewModelNS_192_32_3_ProtocolBuffers(view_model.ViewModel):
    def __init__(self, board_manager_stub: departure_pb2_grpc.BoardManagerStub):
        self.view_model_contents = ViewModelContentsNS_192_32_3()
        self.view_model_renderer = ViewModelProtocolBuffersNS(board_manager_stub=board_manager_stub, row_height=11)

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
            self.view_model_renderer.board_section_update_request_1st_train_overview(0, section_0_content_pixels, section_0_content_size)
        )

        # section 1: calling points of 1st train
        grpc_request_data.append(
            self.view_model_renderer.board_section_update_request_1st_train_details(1, section_1_content_pixels, section_1_content_size, 192)
        )

        # section 2: 2nd train onwards
        # v-scroll if more than 2 trains
        vertical_scroll = data is not None and data['trains'] is not None and len(data['trains']) > 2
        grpc_request_data.append(
            self.view_model_renderer.board_section_update_request_following_trains_overview(2, vertical_scroll, section_2_content_pixels, section_2_content_size)
        )

        # send gRPC message
        self.view_model_renderer.send_grpc_message(grpc_request_data)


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

    def next_content(self, data: dict):
        # empty board if called with None
        if data is None or data['trains'] is None:
            return [], (0, 0), [], (0, 0), [], (0, 0), [], (0, 0)

        # section 0: header
        (
            section_0_content_pixels,
            section_0_content_size,
        ) = self.contents_header(data['request']['station_name'])

        # section 1: 1st train overview
        (
            section_1_content_pixels,
            section_1_content_size,
        ) = self.contents_1st_train_overview(data['trains'], data['request']['station_ns_code'], 106)

        # section 2: 1st train details (calling points)
        (
            section_2_content_pixels,
            section_2_content_size,
        ) = self.contents_1st_train_details(data['trains'], data['request']['station_ns_code'])

        # section 3: 2nd and following train overview
        (
            section_3_content_pixels,
            section_3_content_size,
        ) = self.contents_following_trains_overview(data['trains'], 13, 106)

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


class ViewModelNS_256_51_4_ProtocolBuffers(view_model.ViewModel):
    def __init__(self, board_manager_stub: departure_pb2_grpc.BoardManagerStub):
        self.view_model_contents = ViewModelContentsNS_256_51_4()
        self.view_model_renderer = ViewModelProtocolBuffersNS(board_manager_stub=board_manager_stub, row_height=13)

    # pylint: disable=arguments-differ
    def update(self, data):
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
            self.view_model_renderer.board_section_update_request_1st_train_overview(1, section_1_content_pixels, section_1_content_size)
        )

        # section 2: calling points of 1st train
        grpc_request_data.append(
            self.view_model_renderer.board_section_update_request_1st_train_details(2, section_2_content_pixels, section_2_content_size, 256)
        )

        # section 3: 2nd train onwards
        # v-scroll if more than 2 trains
        vertical_scroll = data is not None and data['trains'] is not None and len(data['trains']) > 2
        grpc_request_data.append(
            self.view_model_renderer.board_section_update_request_following_trains_overview(3, vertical_scroll, section_3_content_pixels, section_3_content_size)
        )

        # send gRPC message
        self.view_model_renderer.send_grpc_message(grpc_request_data)
