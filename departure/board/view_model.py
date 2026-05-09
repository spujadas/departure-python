import logging
from dataclasses import dataclass
from enum import Enum
from typing import List

import websockets.sync.client

import departure.board.messages as messages

logger = logging.getLogger(__name__)


class SectionAnimation(str, Enum):
    STATIC = "static"      # no movement
    SCROLL_H = "scroll_h"  # horizontal left-scroll, repeat_x=True, continue_movement=True
    SCROLL_V = "scroll_v"  # vertical cycle, repeat_y=True, continue_movement=True


@dataclass
class SectionUpdate:
    index: int
    pixels: list
    size: tuple
    animation: SectionAnimation = SectionAnimation.STATIC
    right_padding: int = 0  # extra wire width appended before repeat (SCROLL_H only)


class ViewModelContents:
    def next_content(self, data) -> List[SectionUpdate]:
        raise NotImplementedError()


class ViewModelRenderer:
    def __init__(self, ws: websockets.sync.client.ClientConnection):
        self.ws = ws


class ViewModelWebSocket(ViewModelRenderer):
    """Builds board update messages and sends them over the WebSocket connection."""

    def __init__(self, ws: websockets.sync.client.ClientConnection, row_height: int):
        super().__init__(ws)

        self.next_service_tracker = [
            messages.Movement(
                static_content=messages.StaticContent(total_duration=2000)
            ),
            messages.Movement(
                scrolling_content=messages.ScrollingContent(
                    step_duration=100,
                    total_steps=row_height,
                    delta_x_per_step=0,
                    delta_y_per_step=-1,
                )
            ),
        ]

        self.no_movement = [messages.Movement(no_movement=messages.NoMovement())]

    def _content(self, pixels, content_size, repeat_x=False, repeat_y=False):
        w, h = content_size
        return messages.BoardSectionContent(
            pixels=messages.pixels_to_bytes(pixels, w, h),
            w=w,
            h=h,
            repeat_x=repeat_x,
            repeat_y=repeat_y,
        )

    def _build_request(self, su: SectionUpdate) -> messages.BoardSectionUpdateRequest:
        if su.animation == SectionAnimation.SCROLL_H:
            w, h = su.size
            total_w = w + su.right_padding
            return messages.BoardSectionUpdateRequest(
                section_index=su.index,
                content=messages.BoardSectionContent(
                    pixels=messages.pixels_to_bytes(su.pixels, total_w, h),
                    w=total_w,
                    h=h,
                    repeat_x=True,
                    repeat_y=False,
                ),
                movements=[
                    messages.Movement(
                        scrolling_content=messages.ScrollingContent(
                            step_duration=50,
                            total_steps=0,
                            delta_x_per_step=-1,
                            delta_y_per_step=0,
                        )
                    )
                ],
                continue_movement=True,
            )
        if su.animation == SectionAnimation.SCROLL_V:
            return messages.BoardSectionUpdateRequest(
                section_index=su.index,
                content=self._content(su.pixels, su.size, repeat_y=True),
                movements=self.next_service_tracker,
                continue_movement=True,
            )
        # STATIC
        return messages.BoardSectionUpdateRequest(
            section_index=su.index,
            content=self._content(su.pixels, su.size),
            movements=self.no_movement,
            continue_movement=False,
        )

    def send_sections(self, section_updates: List[SectionUpdate]) -> None:
        self.send_message([self._build_request(su) for su in section_updates])

    def send_message(
        self, requests_data
    ):  # noqa: E501  # call this; send_grpc_message is a deprecated alias
        req = messages.BoardSectionsUpdateRequest(requests=requests_data)
        try:
            self.ws.send(messages.encode(req))
            self.ws.recv()  # consume response (status check can be added here)
        except Exception:  # pylint: disable=broad-except
            logger.warning("connection to board failed")

    send_grpc_message = send_message  # deprecated — rename call sites to send_message


class ViewModel:
    view_model_contents: ViewModelContents
    view_model_renderer: ViewModelWebSocket

    def update(self, data):
        self.view_model_renderer.send_sections(
            self.view_model_contents.next_content(data)
        )
