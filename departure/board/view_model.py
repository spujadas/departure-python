import logging

import grpc

import departure.board.departure_pb2 as departure_pb2
import departure.board.departure_pb2_grpc as departure_pb2_grpc  # for type hinting
import departure.board.protobuf as protobuf


logger = logging.getLogger(__name__)


class ViewModelContents:  # pylint: disable=too-few-public-methods
    def update(self, **kwargs):
        raise NotImplementedError()


class ViewModelRenderer:
    def __init__(self, board_manager_stub: departure_pb2_grpc.BoardManagerStub):
        self.board_manager_stub = board_manager_stub


class ViewModelProtocolBuffers(ViewModelRenderer):
    def __init__(self, board_manager_stub: departure_pb2_grpc.BoardManagerStub, row_height: int):
        super().__init__(board_manager_stub)

        self.next_service_tracker = [
            departure_pb2.Movement(
                static_content=departure_pb2.StaticContent(total_duration=2000)
            ),
            departure_pb2.Movement(
                scrolling_content=departure_pb2.ScrollingContent(
                    step_duration=100,
                    total_steps=row_height,
                    delta_x_per_step=0,
                    delta_y_per_step=-1,
                )
            ),
        ]

        self.no_movement = [
            departure_pb2.Movement(no_movement=departure_pb2.NoMovement())
        ]
    
    def board_section_update_request_header(self, section_index: int, content_pixels, content_size):
        return departure_pb2.BoardSectionUpdateRequest(
            section_index=section_index,
            content=departure_pb2.BoardSectionContent(
                pixels=protobuf.serialise_pixels(content_pixels),
                content_w=content_size[0],
                content_h=content_size[1],
                repeat_x=False,
                repeat_y=False,
            ),
            movement=self.no_movement,
            continue_movement=False,
        )

    def board_section_update_request_1st_train_overview(self, section_index: int, content_pixels, content_size):
        return departure_pb2.BoardSectionUpdateRequest(
            section_index=section_index,
            content=departure_pb2.BoardSectionContent(
                pixels=protobuf.serialise_pixels(content_pixels),
                content_w=content_size[0],
                content_h=content_size[1],
                repeat_x=False,
                repeat_y=False,
            ),
            movement=self.no_movement,
            continue_movement=False,
        )

    def board_section_update_request_1st_train_details(self, section_index: int, content_pixels, content_size, right_padding):
        return departure_pb2.BoardSectionUpdateRequest(
            section_index=section_index,
            content=departure_pb2.BoardSectionContent(
                pixels=protobuf.serialise_pixels(content_pixels),
                content_w=content_size[0] + right_padding,
                content_h=content_size[1],
                repeat_x=True,
                repeat_y=False,
            ),
            movement=[
                departure_pb2.Movement(
                    scrolling_content=departure_pb2.ScrollingContent(
                        step_duration=50,
                        total_steps=0,
                        delta_x_per_step=-1,
                        delta_y_per_step=0,
                    )
                )
            ],
            continue_movement=True,
        )

    def board_section_update_request_following_trains_overview(self, section_index: int, vertical_scroll: bool, content_pixels, content_size):
        if vertical_scroll:
            next_movement = self.next_service_tracker
        else:
            next_movement = self.no_movement

        return departure_pb2.BoardSectionUpdateRequest(
            section_index=section_index,
            content=departure_pb2.BoardSectionContent(
                pixels=protobuf.serialise_pixels(content_pixels),
                content_w=content_size[0],
                content_h=content_size[1],
                repeat_x=False,
                repeat_y=True,
            ),
            movement=next_movement,
            continue_movement=True,
        )

    def send_grpc_message(self, requests_data):
        try:
            self.board_manager_stub.BoardSectionsUpdate(
                departure_pb2.BoardSectionsUpdateRequest(requests=requests_data)
            )
        # pylint: disable=protected-access
        except (grpc._channel._Rendezvous, grpc._channel._InactiveRpcError):
            logger.warning("connection to board failed")


class ViewModel:
    view_model_contents: ViewModelContents
    view_model_renderer: ViewModelRenderer
