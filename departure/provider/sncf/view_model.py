import logging

import departure.board.view_model as view_model
import departure.board.contents as contents
import departure.commons.helpers as helpers
import departure.board.departure_pb2 as departure_pb2

# type hinting
import departure.board.departure_pb2_grpc as departure_pb2_grpc

logger = logging.getLogger(__name__)


# pylint: disable=abstract-method
class ViewModelSncf(view_model.ViewModel):
    pass


class ViewModelContentsSncf(view_model.ViewModelContents):
    def pixels_header(self, station_name: str, station_max_width: int):
        return self.board_text.colour_text_tabbed_row_pixels([
            [station_name, "purple", station_max_width],
            [], [],
            ["SNCF", "purple"]])

    def contents_header(self, station_name: str, station_max_width: int):
        return self.pixels_header(station_name, station_max_width)

    def text_array_train_overview(self, train, pos: int, destination_max_width: int):
        if "base_time" not in train:
            time_colour = "orange"
        elif train["time"] == train["base_time"]:
            time_colour = "green"
        else:
            time_colour = "red"

        return [
            [helpers.ordinal_fr(pos), "orange"],
            [train["time"], time_colour],
            [train["direction"], "orange", destination_max_width],
            [train["headsign"], "white"],
        ]

    def pixels_train_overview(self, train, pos: int, destination_max_width: int):
        return self.board_text.colour_text_tabbed_row_pixels(
            self.text_array_train_overview(train, pos, destination_max_width)
        )

    def pixels_train_details(self, train):
        stop_points = []
        index_last_stop_point = len(train["timetable"]) - 1
        index_after_current_stop_point = 0
        before_current_stop_point = True

        for i, stop_point in enumerate(train["timetable"]):
            # ignore stops before current stop
            if stop_point["id"] == train["stop_point_id"]:
                before_current_stop_point = False
                index_after_current_stop_point = i + 1
                continue

            if before_current_stop_point:
                continue

            if i == index_after_current_stop_point:
                pass
            elif i == index_last_stop_point:
                stop_points.append([", et ", "orange"])
            else:
                stop_points.append([", ", "orange"])

            stop_points.append([stop_point["name"] + " ", "orange"])

            if "base_departure_time" not in stop_point:
                time_colour = "orange"
            elif (
                stop_point["amended_departure_time"]
                == stop_point["base_departure_time"]
            ):
                time_colour = "green"
            else:
                time_colour = "red"

            stop_points.append(
                [f'({stop_point["amended_departure_time"]})', time_colour]
            )

        return self.board_text.colour_text_pixels(
            [["Arrêts : ", "orange"]]
            + stop_points
            + [[" (" + train["commercial_mode"] + ")", "orange"]]
        )

    def contents_1st_train_overview(self, trains, destination_max_width: int):
        if len(trains) == 0:  # "No service" if no service
            return self.board_text.colour_text_pixels([["Pas de service", "orange"]])
        else:  # otherwise: 1st train
            return self.pixels_train_overview(trains[0], 1, destination_max_width)

    def contents_1st_train_details(self, trains):
        if len(trains) == 0:  # nothing if no service
            return [], (0, 0)
        else:  # otherwise: calling points of 1st train
            return self.pixels_train_details(trains[0])

    def contents_following_trains_overview(self, trains, row_height: int, destination_max_width: int):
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
class ViewModelContentsSncf_192_32_3(ViewModelContentsSncf):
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

        self.destination_max_width = 106
        self.row_height = 11

    def next_content(self, data):
        # empty board if called with None
        if data is None or data['trains'] is None:
            return [], (0, 0), [], (0, 0), [], (0, 0)

        # section 0 (top): 1st train overview
        (
            section_0_content_pixels,
            section_0_content_size,
        ) = self.contents_1st_train_overview(data['trains'], self.destination_max_width)

        # section 1 (middle): 1st train details (calling points)
        (
            section_1_content_pixels,
            section_1_content_size,
        ) = self.contents_1st_train_details(data['trains'])

        # section 2 (bottom): 2nd and following train overview
        (
            section_2_content_pixels,
            section_2_content_size,
        ) = self.contents_following_trains_overview(data['trains'], self.row_height, self.destination_max_width)

        return (
            section_0_content_pixels,
            section_0_content_size,
            section_1_content_pixels,
            section_1_content_size,
            section_2_content_pixels,
            section_2_content_size,
        )


class ViewModelProtocolBuffersSncf(view_model.ViewModelProtocolBuffers):
    pass


class ViewModelSncf_192_32_3_ProtocolBuffers(view_model.ViewModel):
    def __init__(self, board_manager_stub: departure_pb2_grpc.BoardManagerStub):
        self.view_model_contents = ViewModelContentsSncf_192_32_3()
        self.view_model_renderer = ViewModelProtocolBuffersSncf(board_manager_stub=board_manager_stub, row_height=11)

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
class ViewModelContentsSncf_256_51_4(ViewModelContentsSncf):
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
            tabs=[[0, "l"], [24, "l"], [56, "l"], [255, "r"]],
        )

        self.station_name_max_width = 222
        self.destination_max_width = 166
        self.row_height = 13

    def next_content(self, data):
        # empty board if called with None
        if data is None or data['trains'] is None:
            return [], (0, 0), [], (0, 0), [], (0, 0), [], (0, 0)

        # section 0: header
        (
            section_0_content_pixels,
            section_0_content_size,
        ) = self.contents_header(data['request']['stop_area_name'], self.station_name_max_width)
        
        # section 1: 1st train overview
        (
            section_1_content_pixels,
            section_1_content_size,
        ) = self.contents_1st_train_overview(data['trains'], self.destination_max_width)

        # section 2: 1st train details (calling points)
        (
            section_2_content_pixels,
            section_2_content_size,
        ) = self.contents_1st_train_details(data['trains'])

        # section 3: 2nd and following train overview
        (
            section_3_content_pixels,
            section_3_content_size,
        ) = self.contents_following_trains_overview(data['trains'], self.row_height, self.destination_max_width)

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


class ViewModelSncf_256_51_4_ProtocolBuffers(view_model.ViewModel):
    def __init__(self, board_manager_stub: departure_pb2_grpc.BoardManagerStub):
        self.view_model_contents = ViewModelContentsSncf_256_51_4()
        self.view_model_renderer = ViewModelProtocolBuffersSncf(board_manager_stub=board_manager_stub, row_height=13)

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

