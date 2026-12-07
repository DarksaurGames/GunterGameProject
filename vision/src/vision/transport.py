from __future__ import annotations

import socket
import uuid
from types import TracebackType

from vision.gesture import HandState
from vision.protocol import HandPacket


class UdpSender:
    def __init__(
        self,
        host: str = "127.0.0.1",
        port: int = 5005,
        source: str = "webcam",
        session_id: str | None = None,
    ) -> None:
        self.host = host
        self.port = port
        self.source = source
        self.session_id = session_id or uuid.uuid4().hex[:8]
        self._seq = 0
        self._sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)

    def send_state(self, state: HandState) -> HandPacket:
        self._seq += 1
        packet = HandPacket(
            session_id=self.session_id,
            seq=self._seq,
            hand_detected=state.hand_detected,
            x=state.x,
            y=state.y,
            is_fist=state.is_fist,
            fist_confidence=state.fist_confidence,
            source=self.source,
        )
        self._sock.sendto(packet.to_bytes(), (self.host, self.port))
        return packet

    def close(self) -> None:
        self._sock.close()

    def __enter__(self) -> UdpSender:
        return self

    def __exit__(
        self,
        _exc_type: type[BaseException] | None,
        _exc: BaseException | None,
        _tb: TracebackType | None,
    ) -> None:
        self.close()


class UdpReceiver:
    def __init__(self, host: str = "127.0.0.1", port: int = 5005, timeout: float = 0.5) -> None:
        self._sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self._sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        self._sock.bind((host, port))
        self._sock.settimeout(timeout)
        self.host, self.port = self._sock.getsockname()

    def recv_packet(self) -> HandPacket | None:
        try:
            data, _addr = self._sock.recvfrom(4096)
        except socket.timeout:
            return None
        return HandPacket.from_bytes(data)

    def close(self) -> None:
        self._sock.close()

    def __enter__(self) -> UdpReceiver:
        return self

    def __exit__(
        self,
        _exc_type: type[BaseException] | None,
        _exc: BaseException | None,
        _tb: TracebackType | None,
    ) -> None:
        self.close()

