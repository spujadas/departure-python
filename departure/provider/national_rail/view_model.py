import logging

import departure.board.view_model as view_model
import departure.board.contents as contents
import departure.commons.helpers as helpers
import departure.board.departure_pb2 as departure_pb2

# for type hinting
import departure.board.departure_pb2_grpc as departure_pb2_grpc

logger = logging.getLogger(__name__)


class ViewModelNationalRail(view_model.ViewModel):
    pass


class ViewModelContentsNationalRail(view_model.ViewModelContents):
    def pixels_header(self, station_name: str):
        return self.board_text.colour_text_tabbed_row_pixels([
            [station_name, "purple"],
            [], [], [],
            ["National Rail", "purple"]])

    def contents_header(self, station_name: str):
        return self.pixels_header(station_name)

    def pixels_service_overview(self, service, pos: int, destination_max_width: int):
        return self.board_text.colour_text_tabbed_row_pixels(
            self.text_array_service_overview(service, pos, destination_max_width)
        )

    def text_array_service_overview(self, service, pos: int, destination_max_width: int):
        if service["platform"] is None:
            platform = ""
        else:
            platform = service["platform"]

        if service["etd"] == "On time":
            etd_colour = "green"
        else:
            etd_colour = "red"

        return [
            [helpers.ordinal_en(pos), "orange"],
            [service["std"], "orange"],
            [platform, "white"],
            [service["destination_location_name"], "orange", destination_max_width],
            [service["etd"], etd_colour],
        ]

    def pixels_service_details(self, service):
        calling_points = []
        index_last_calling_point = len(service["calling_points"]) - 1
        for i, calling_point in enumerate(service["calling_points"]):
            if i == 0:
                pass
            elif i == index_last_calling_point:
                calling_points.append([", and ", "orange"])
            else:
                calling_points.append([", ", "orange"])

            calling_points.append([calling_point["location_name"] + " ", "orange"])

            time_display = calling_point["st"]
            if calling_point["et"] == "On time":
                time_colour = "green"
            else:
                time_colour = "red"

            calling_points.append(["(" + time_display + ")", time_colour])

        return self.board_text.colour_text_pixels(
            [["Calling at: ", "orange"]]
            + calling_points
            + [[" (" + service["operator"] + ")", "orange"]]
        )

    def contents_1st_train_overview(self, services, destination_max_width: int):
        if len(services) == 0:  # "No service" if no service
            return self.board_text.colour_text_pixels([["No service", "orange"]])
        else:  # otherwise: 1st train
            return self.pixels_service_overview(services[0], 1, destination_max_width)

    def contents_1st_train_details(self, services):
        if len(services) == 0:  # nothing if no service
            return [], (0, 0)
        else:  # otherwise: calling points of 1st train
            return self.pixels_service_details(services[0])

    def contents_following_trains_overview(self, trains, row_height: int, destination_max_width: int):
        if len(trains) < 2:  # nothing if fewer than 2 trains
            return [], (0, 0)

        if len(trains) == 2:  # 2nd train (if only 2 trains)
            return self.pixels_service_overview(trains[1], 2, destination_max_width)

        # default: 2nd train onwards (if more than 2 trains)
        return self.board_text.colour_text_tabbed_rows_pixels(
            [
                self.text_array_service_overview(service, i + 2, destination_max_width)
                for i, service in enumerate(trains[1:])
            ],
            row_height=row_height,
        )


class ViewModelContentsNationalRail_192_32_3(ViewModelContentsNationalRail):
    def __init__(self):
        self.board_text = contents.BoardText(
            font=contents.read_bdf_font("fonts/10pt_condensed.bdf"),
            colour_map={
                "orange": (255, 204, 0),
                "red": (255, 0, 0),
                "green": (0, 255, 0),
                "white": (255, 255, 255),
            },
            tabs=[[0, "l"], [20, "l"], [56, "r"], [60, "l"], [191, "r"]],
        )

    def next_content(self, data: dict):
        # empty board if called with None
        if data is None or data['services'] is None:
            return [], (0, 0), [], (0, 0), [], (0, 0)

        # section 0 (top): 1st train overview
        (
            section_0_content_pixels,
            section_0_content_size,
        ) = self.contents_1st_train_overview(data['services'], 95)

        # section 1 (middle): 1st train details (calling points)
        (
            section_1_content_pixels,
            section_1_content_size,
        ) = self.contents_1st_train_details(data['services'])

        # section 2 (bottom): 2nd and following train overview
        (
            section_2_content_pixels,
            section_2_content_size,
        ) = self.contents_following_trains_overview(data['services'], 11, 95)

        return (
            section_0_content_pixels,
            section_0_content_size,
            section_1_content_pixels,
            section_1_content_size,
            section_2_content_pixels,
            section_2_content_size,
        )


class ViewModelProtocolBuffersNationalRail(view_model.ViewModelProtocolBuffers):
    pass


class ViewModelNationalRail_192_32_3_ProtocolBuffers(view_model.ViewModel):
    def __init__(self, board_manager_stub: departure_pb2_grpc.BoardManagerStub):
        self.view_model_contents = ViewModelContentsNationalRail_192_32_3()
        self.view_model_renderer = ViewModelProtocolBuffersNationalRail(board_manager_stub=board_manager_stub, row_height=11)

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
        vertical_scroll = data is not None and data['services'] is not None and len(data['services']) > 2
        grpc_request_data.append(
            self.view_model_renderer.board_section_update_request_following_trains_overview(2, vertical_scroll, section_2_content_pixels, section_2_content_size)
        )

        # send gRPC message
        self.view_model_renderer.send_grpc_message(grpc_request_data)


# pylint: disable=abstract-method
class ViewModelContentsNationalRail_256_51_4(ViewModelContentsNationalRail):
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

    def next_content(self, data):
        # empty board if called with None
        if data is None or data['services'] is None:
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
        ) = self.contents_1st_train_overview(data['services'], 142)

        # section 2: 1st train details (calling points)
        (
            section_2_content_pixels,
            section_2_content_size,
        ) = self.contents_1st_train_details(data['services'])

        # section 3: 2nd and following train overview
        (
            section_3_content_pixels,
            section_3_content_size,
        ) = self.contents_following_trains_overview(data['services'], 13, 142)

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


class ViewModelNationalRail_256_51_4_ProtocolBuffers(view_model.ViewModel):
    def __init__(self, board_manager_stub: departure_pb2_grpc.BoardManagerStub):
        self.view_model_contents = ViewModelContentsNationalRail_256_51_4()
        self.view_model_renderer = ViewModelProtocolBuffersNationalRail(board_manager_stub=board_manager_stub, row_height=13)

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
        vertical_scroll = data is not None and data['services'] is not None and len(data['services']) > 2
        grpc_request_data.append(
            self.view_model_renderer.board_section_update_request_following_trains_overview(3, vertical_scroll, section_3_content_pixels, section_3_content_size)
        )

        # send gRPC message
        self.view_model_renderer.send_grpc_message(grpc_request_data)
