from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

DEFAULT_MODEL_URL = (
    "https://storage.googleapis.com/mediapipe-models/"
    "hand_landmarker/hand_landmarker/float16/1/hand_landmarker.task"
)
DEFAULT_MODEL_PATH = Path(__file__).resolve().parent / "models" / "hand_landmarker.task"


@dataclass(slots=True)
class TrackerConfig:
    host: str = "127.0.0.1"
    port: int = 5005

    camera_index: int = 0
    frame_width: int = 640
    frame_height: int = 480
    mirror_horizontal: bool = True

    # Margem da câmera mapeada para [0.0, 1.0] (0.15 => [0.15..0.85] cobre toda a tela)
    roi_margin_x: float = 0.15
    roi_margin_y: float = 0.15

    # EMA: 1.0 = sem filtro, menor = mais suave
    smoothing_alpha: float = 0.35
    deadzone: float = 0.002

    # Razão dist(TIP, WRIST) / dist(PIP, WRIST): aberto ~1.28..1.48, dobrado ~0.55..1.18
    # Razão dist(TIP, MCP) / palm_size: aberto ~0.85..1.15, dobrado ~0.15..0.62
    fist_enter_ratio: float = 1.18
    fist_exit_ratio: float = 1.26
    tip_mcp_enter_ratio: float = 0.62
    tip_mcp_exit_ratio: float = 0.72
    max_extended_finger_ratio: float = 1.30
    min_curled_fingers_enter: int = 3
    max_curled_fingers_exit: int = 2

    debounce_enter_frames: int = 1
    debounce_exit_frames: int = 2

    min_detection_confidence: float = 0.5
    min_presence_confidence: float = 0.5
    min_tracking_confidence: float = 0.35
    model_path: Path = DEFAULT_MODEL_PATH

