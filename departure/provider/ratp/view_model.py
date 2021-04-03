import logging

import grpc

import departure.board.view_model as view_model
import departure.board.contents as contents
import departure.commons.helpers as helpers
import departure.board.departure_pb2 as departure_pb2
import departure.board.departure_pb2_grpc as departure_pb2_grpc  # for type hinting
import departure.board.protobuf as board_protobuf

logger = logging.getLogger(__name__)


class ViewModelRatp(view_model.ViewModel):  # pylint: disable=abstract-method
    pass


class ViewModelContentsRatp(view_model.ViewModelContents):
    def pixels_header(self, station_name: str, station_max_width: int, line_name: str):
        return self.board_text.colour_text_tabbed_row_pixels([
            [station_name, "purple", station_max_width],
            [], [],
            [f"RATP ligne {line_name}", "purple"]])

    def contents_header(self, station_name: str, station_max_width: int, line_name: str):
        return self.pixels_header(station_name, station_max_width, line_name)

    def text_array_mission_overview(self, mission, pos: int, metro_bus_destination_max_width: int):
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
            [mission["message"] + " - " + mission["destinationName"], "orange"]
        ]

    def pixels_mission_overview(self, mission, pos: str, metro_bus_destination_max_width: int):
        return self.board_text.colour_text_tabbed_row_pixels(
            self.text_array_mission_overview(mission, pos, metro_bus_destination_max_width)
        )

    def contents_1st_mission(self, departures: dict, metro_bus_destination_max_width: int):
        # "Pas de service" if no service
        if len(departures["missions"]) == 0:
            return self.board_text.colour_text_pixels([["Pas de service", "orange"]])

        # otherwise: 1st mission
        return self.pixels_mission_overview(departures["missions"][0], 1, metro_bus_destination_max_width)
    
    def contents_2nd_mission(self, departures: dict, metro_bus_destination_max_width: int):
        # nothing if fewer than 2 trains
        if len(departures["missions"]) < 2:
            return [], (0, 0)
        
        # otherwise: 2nd mission
        return self.pixels_mission_overview(departures["missions"][1], 2, metro_bus_destination_max_width)

    def contents_following_missions(self, departures: dict, display_width: int, row_height: int, metro_bus_destination_max_width: int):
        # disruptions if any
        if departures["perturbations"]:
            (
                content_pixels,
                content_pixels_size
            ) = self.board_text.colour_text_pixels(
                [[departures["perturbations"], "red"]]
            )
            
            # adjust space before repeating
            content_pixels_size = (
                content_pixels_size[0] + display_width,
                content_pixels_size[1]
            )

            return (content_pixels, content_pixels_size)

        # nothing if fewer than 3 trains
        if len(departures["missions"]) < 3:
            return [], (0, 0)

        # 3rd train (if only 3 trains)
        if len(departures["missions"]) == 3:
            return self.pixels_mission_overview(departures["missions"][2], 3, metro_bus_destination_max_width)

        # 3rd train onwards (if more than 3 trains)
        return self.board_text.colour_text_tabbed_rows_pixels(
                [
                    self.text_array_mission_overview(mission, i + 3, metro_bus_destination_max_width)
                    for i, mission in enumerate(departures["missions"][2:])
                ],
                row_height=row_height,
            )


class ViewModelContentsRatp_192_32_3(ViewModelContentsRatp):  # pylint: disable=abstract-method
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

    def next_content(self, data):
        # empty board if called with None
        if data is None or data['departures'] is None:
            return [], (0, 0), [], (0, 0), [], (0, 0)

        # section 0 (top): 1st mission
        (
            section_0_content_pixels,
            section_0_content_size,
        ) = self.contents_1st_mission(data['departures'], self.metro_bus_destination_max_width)

        # section 1 (middle): 2nd mission
        (
            section_1_content_pixels,
            section_1_content_size,
        ) = self.contents_2nd_mission(data['departures'], self.metro_bus_destination_max_width)

        # section 2 (bottom): 2nd and following train overview / disruptions
        (
            section_2_content_pixels,
            section_2_content_size,
        ) = self.contents_following_missions(data['departures'], self.display_width, self.row_height, self.metro_bus_destination_max_width)

        return (
            section_0_content_pixels,
            section_0_content_size,
            section_1_content_pixels,
            section_1_content_size,
            section_2_content_pixels,
            section_2_content_size,
        )


class ViewModelProtocolBuffersRatp(view_model.ViewModelProtocolBuffers):
    def board_section_update_request_following_trains_or_disruptions(self, section_index: int, data: dict, content_pixels, content_size):
        repeat_x = False
        repeat_y = False

        if data is None or data['departures'] is None:
            next_movement = self.no_movement
        elif data['departures']["perturbations"]:  # h-scroll if disruptions
            next_movement = self.horizontal_scroll
            repeat_x = True
        elif len(data['departures']["missions"]) <= 3:  # no v-scroll if up to 3 trains
            next_movement = self.no_movement
        else:  # v-scroll if more than 3 trains
            next_movement = self.next_service_tracker
            repeat_y = True

        return departure_pb2.BoardSectionUpdateRequest(
                section_index=section_index,
                content=departure_pb2.BoardSectionContent(
                    pixels=board_protobuf.serialise_pixels(
                        content_pixels
                    ),
                    content_w=content_size[0],
                    content_h=content_size[1],
                    repeat_x=repeat_x,
                    repeat_y=repeat_y,
                ),
                movement=next_movement,
                continue_movement=True,
            )


class ViewModelRatp_192_32_3_ProtocolBuffers(view_model.ViewModel):
    def __init__(self, board_manager_stub: departure_pb2_grpc.BoardManagerStub):
        self.view_model_contents = ViewModelContentsRatp_192_32_3()
        self.view_model_renderer = ViewModelProtocolBuffersRatp(board_manager_stub=board_manager_stub, row_height=11)

    def update(self, data):  # pylint: disable=arguments-differ
        grpc_request_data = []

        (
            section_0_content_pixels,
            section_0_content_size,
            section_1_content_pixels,
            section_1_content_size,
            section_2_content_pixels,
            section_2_content_size,
        ) = self.view_model_contents.next_content(data)

        # section 0: 1st mission
        grpc_request_data.append(
            self.view_model_renderer.board_section_update_request_1st_train_overview(0, section_0_content_pixels, section_0_content_size)
        )

        # section 1: 2nd mission
        grpc_request_data.append(
            self.view_model_renderer.board_section_update_request_1st_train_overview(1, section_1_content_pixels, section_1_content_size)
        )

        # section 2: 3rd mission onwards or disruptions
        grpc_request_data.append(
            self.view_model_renderer.board_section_update_request_following_trains_or_disruptions(2, data, section_2_content_pixels, section_2_content_size)
        )

        # send gRPC message
        self.view_model_renderer.send_grpc_message(grpc_request_data)


class ViewModelContentsRatp_256_51_4(ViewModelContentsRatp):  # pylint: disable=abstract-method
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

    def next_content(self, data):
        # empty board if called with None
        if data is None or data['departures'] is None:
            return [], (0, 0), [], (0, 0), [], (0, 0), [], (0, 0)

        # section 0: header
        # TODO resolve names
        (
            section_0_content_pixels,
            section_0_content_size,
        ) = self.contents_header(data['departures']['station_name'], self.station_max_width, data['departures']['line_code'])
        
        # section 1: 1st mission
        (
            section_1_content_pixels,
            section_1_content_size,
        ) = self.contents_1st_mission(data['departures'], self.metro_bus_destination_max_width)

        # section 2: 2nd mission
        (
            section_2_content_pixels,
            section_2_content_size,
        ) = self.contents_2nd_mission(data['departures'], self.metro_bus_destination_max_width)

        # section 2: 3rd and following mission overview / disruptions
        (
            section_3_content_pixels,
            section_3_content_size,
        ) = self.contents_following_missions(data['departures'], self.display_width, self.row_height, self.metro_bus_destination_max_width)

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


class ViewModelRatp_256_51_4_ProtocolBuffers(view_model.ViewModel):
    def __init__(self, board_manager_stub: departure_pb2_grpc.BoardManagerStub):
        self.view_model_contents = ViewModelContentsRatp_256_51_4()
        self.view_model_renderer = ViewModelProtocolBuffersRatp(board_manager_stub=board_manager_stub, row_height=13)

    def update(self, data):  # pylint: disable=arguments-differ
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

        # section 0: 1st mission
        grpc_request_data.append(
            self.view_model_renderer.board_section_update_request_header(0, section_0_content_pixels, section_0_content_size)
        )

        # section 1: 1st mission
        grpc_request_data.append(
            self.view_model_renderer.board_section_update_request_1st_train_overview(1, section_1_content_pixels, section_1_content_size)
        )

        # section 2: 2nd mission
        grpc_request_data.append(
            self.view_model_renderer.board_section_update_request_1st_train_overview(2, section_2_content_pixels, section_2_content_size)
        )

        # section 3: 3rd train onwards or disruptions
        grpc_request_data.append(
            self.view_model_renderer.board_section_update_request_following_trains_or_disruptions(3, data, section_3_content_pixels, section_3_content_size)
        )

        # send gRPC message
        self.view_model_renderer.send_grpc_message(grpc_request_data)

