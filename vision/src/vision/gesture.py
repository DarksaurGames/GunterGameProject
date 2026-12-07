from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Protocol, Sequence

from vision.config import TrackerConfig

# Pontos rígidos da palma no esquema de 21 landmarks do MediaPipe:
# 0=WRIST, 5=INDEX_MCP, 9=MIDDLE_MCP, 13=RING_MCP, 17=PINKY_MCP
PALM_LANDMARK_INDICES = (0, 5, 9, 13, 17)

# Triplas (MCP, PIP, TIP) dos 4 dedos principais (indicador, médio, anelar, mínimo)
FINGER_JOINTS = (
    (5, 6, 8),     # Indicador
    (9, 10, 12),   # Médio
    (13, 14, 16),  # Anelar
    (17, 18, 20),  # Mínimo
)
WRIST_INDEX = 0
MIDDLE_MCP_INDEX = 9


class PointLike(Protocol):
    x: float
    y: float


@dataclass(slots=True)
class HandState:
    hand_detected: bool
    x: float
    y: float
    is_fist: bool
    fist_confidence: float


def clamp(value: float, low: float = 0.0, high: float = 1.0) -> float:
    return max(low, min(high, value))


def remap_roi(value: float, margin: float) -> float:
    if margin <= 0.0:
        return clamp(value)
    if margin >= 0.49:
        return 0.5
    span = 1.0 - 2.0 * margin
    return clamp((value - margin) / span)


def compute_palm_center(landmarks: Sequence[PointLike]) -> tuple[float, float]:
    if len(landmarks) < 21:
        raise ValueError(f"Esperados 21 landmarks da mão, recebidos {len(landmarks)}")
    xs = [float(landmarks[i].x) for i in PALM_LANDMARK_INDICES]
    ys = [float(landmarks[i].y) for i in PALM_LANDMARK_INDICES]
    n = len(PALM_LANDMARK_INDICES)
    return sum(xs) / n, sum(ys) / n


def compute_finger_ratios(
    landmarks: Sequence[PointLike],
    aspect_ratio: float = 1.0,
) -> list[float]:
    if len(landmarks) < 21:
        raise ValueError(f"Esperados 21 landmarks da mão, recebidos {len(landmarks)}")

    wrist = landmarks[WRIST_INDEX]
    ratios: list[float] = []
    for _mcp_idx, pip_idx, tip_idx in FINGER_JOINTS:
        pip = landmarks[pip_idx]
        tip = landmarks[tip_idx]
        dist_pip = math.hypot((pip.x - wrist.x) * aspect_ratio, pip.y - wrist.y)
        dist_tip = math.hypot((tip.x - wrist.x) * aspect_ratio, tip.y - wrist.y)
        if dist_pip < 1e-6:
            ratios.append(1.0)
        else:
            ratios.append(dist_tip / dist_pip)
    return ratios


def compute_tip_mcp_ratios(
    landmarks: Sequence[PointLike],
    aspect_ratio: float = 1.0,
) -> list[float]:
    if len(landmarks) < 21:
        raise ValueError(f"Esperados 21 landmarks da mão, recebidos {len(landmarks)}")

    wrist = landmarks[WRIST_INDEX]
    middle_mcp = landmarks[MIDDLE_MCP_INDEX]
    palm_size = math.hypot((middle_mcp.x - wrist.x) * aspect_ratio, middle_mcp.y - wrist.y)
    if palm_size < 1e-6:
        return [1.0, 1.0, 1.0, 1.0]

    ratios: list[float] = []
    for mcp_idx, _pip_idx, tip_idx in FINGER_JOINTS:
        mcp = landmarks[mcp_idx]
        tip = landmarks[tip_idx]
        dist_tip_mcp = math.hypot((tip.x - mcp.x) * aspect_ratio, tip.y - mcp.y)
        ratios.append(dist_tip_mcp / palm_size)
    return ratios


def compute_fist_confidence(ratios: Sequence[float]) -> float:
    if not ratios:
        return 0.0
    avg_ratio = sum(ratios) / len(ratios)
    # 1.35+ => mão aberta (0.0); <= 0.85 => punho fechado (1.0)
    return clamp((1.35 - avg_ratio) / (1.35 - 0.85))


class HandControlProcessor:
    def __init__(self, config: TrackerConfig | None = None) -> None:
        self.config = config or TrackerConfig()
        self._has_position = False
        self._smooth_x = 0.5
        self._smooth_y = 0.5
        self._is_fist = False
        self._enter_counter = 0
        self._exit_counter = 0

    def update(
        self,
        landmarks: Sequence[PointLike] | None,
        aspect_ratio: float = 1.0,
    ) -> HandState:
        if landmarks is None:
            self._has_position = False
            self._is_fist = False
            self._enter_counter = 0
            self._exit_counter = 0
            return HandState(
                hand_detected=False,
                x=self._smooth_x,
                y=self._smooth_y,
                is_fist=False,
                fist_confidence=0.0,
            )

        cfg = self.config
        palm_x, palm_y = compute_palm_center(landmarks)
        mapped_x = remap_roi(palm_x, cfg.roi_margin_x)
        mapped_y = remap_roi(palm_y, cfg.roi_margin_y)

        if not self._has_position:
            # Reaquisição da mão: adota direto a nova posição para evitar "arrasto" inicial
            self._smooth_x = mapped_x
            self._smooth_y = mapped_y
            self._has_position = True
        else:
            alpha = clamp(cfg.smoothing_alpha, 0.01, 1.0)
            cand_x = alpha * mapped_x + (1.0 - alpha) * self._smooth_x
            cand_y = alpha * mapped_y + (1.0 - alpha) * self._smooth_y
            if math.hypot(cand_x - self._smooth_x, cand_y - self._smooth_y) >= cfg.deadzone:
                self._smooth_x = cand_x
                self._smooth_y = cand_y

        ratios = compute_finger_ratios(landmarks, aspect_ratio=aspect_ratio)
        tip_mcp = compute_tip_mcp_ratios(landmarks, aspect_ratio=aspect_ratio)
        confidence = compute_fist_confidence(ratios)

        if not self._is_fist:
            curled_count = sum(
                1
                for wr, tm in zip(ratios, tip_mcp)
                if wr <= cfg.fist_enter_ratio or tm <= cfg.tip_mcp_enter_ratio
            )
            any_fully_extended = any(
                wr > cfg.max_extended_finger_ratio and tm > cfg.tip_mcp_exit_ratio
                for wr, tm in zip(ratios, tip_mcp)
            )
            if curled_count >= cfg.min_curled_fingers_enter and not any_fully_extended:
                self._enter_counter += 1
                if self._enter_counter >= max(1, cfg.debounce_enter_frames):
                    self._is_fist = True
                    self._enter_counter = 0
                    self._exit_counter = 0
            else:
                self._enter_counter = 0
        else:
            curled_count = sum(
                1
                for wr, tm in zip(ratios, tip_mcp)
                if wr <= cfg.fist_exit_ratio or tm <= cfg.tip_mcp_exit_ratio
            )
            if curled_count <= cfg.max_curled_fingers_exit:
                self._exit_counter += 1
                if self._exit_counter >= max(1, cfg.debounce_exit_frames):
                    self._is_fist = False
                    self._enter_counter = 0
                    self._exit_counter = 0
            else:
                self._exit_counter = 0

        return HandState(
            hand_detected=True,
            x=self._smooth_x,
            y=self._smooth_y,
            is_fist=self._is_fist,
            fist_confidence=confidence,
        )

