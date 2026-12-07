from __future__ import annotations

import json
import time
from dataclasses import dataclass

PROTOCOL_VERSION = 1


@dataclass(slots=True)
class HandPacket:
    session_id: str
    seq: int
    hand_detected: bool
    x: float
    y: float
    is_fist: bool
    fist_confidence: float = 0.0
    source: str = "webcam"
    ts: float | None = None
    version: int = PROTOCOL_VERSION

    def __post_init__(self) -> None:
        if self.ts is None:
            self.ts = time.time()

    def to_dict(self) -> dict[str, object]:
        return {
            "version": self.version,
            "session_id": self.session_id,
            "seq": self.seq,
            "ts": round(float(self.ts), 4),
            "hand_detected": bool(self.hand_detected),
            "x": round(float(self.x), 4),
            "y": round(float(self.y), 4),
            "is_fist": bool(self.is_fist),
            "fist_confidence": round(float(self.fist_confidence), 3),
            "source": self.source,
        }

    def to_bytes(self) -> bytes:
        return json.dumps(self.to_dict(), separators=(",", ":")).encode("utf-8")

    @classmethod
    def from_bytes(cls, data: bytes) -> HandPacket:
        payload = json.loads(data.decode("utf-8"))
        return cls(
            version=int(payload.get("version", PROTOCOL_VERSION)),
            session_id=str(payload.get("session_id", "")),
            seq=int(payload["seq"]),
            ts=float(payload.get("ts", time.time())),
            hand_detected=bool(payload["hand_detected"]),
            x=float(payload["x"]),
            y=float(payload["y"]),
            is_fist=bool(payload["is_fist"]),
            fist_confidence=float(payload.get("fist_confidence", 0.0)),
            source=str(payload.get("source", "unknown")),
        )

