from __future__ import annotations

import sys
import threading
import time
import urllib.request
from pathlib import Path

from vision.config import DEFAULT_MODEL_URL, TrackerConfig
from vision.gesture import HandControlProcessor, HandState
from vision.transport import UdpSender

# Conexões padrão dos 21 pontos da mão (dispensa APIs legadas do MediaPipe)
HAND_CONNECTIONS = (
    (0, 1), (1, 2), (2, 3), (3, 4),          # Polegar
    (0, 5), (5, 6), (6, 7), (7, 8),          # Indicador
    (5, 9), (9, 10), (10, 11), (11, 12),     # Médio
    (9, 13), (13, 14), (14, 15), (15, 16),   # Anelar
    (13, 17), (0, 17), (17, 18), (18, 19), (19, 20),  # Mínimo + palma
)


def ensure_model_file(model_path: Path, url: str = DEFAULT_MODEL_URL) -> Path:
    model_path = Path(model_path)
    if model_path.exists() and model_path.stat().st_size > 0:
        return model_path

    model_path.parent.mkdir(parents=True, exist_ok=True)
    print(f"[vision] Baixando modelo MediaPipe para {model_path} ...", file=sys.stderr)
    try:
        urllib.request.urlretrieve(url, model_path)
    except Exception as exc:
        if model_path.exists():
            model_path.unlink(missing_ok=True)
        raise RuntimeError(
            f"Não foi possível baixar o modelo '{url}'. "
            f"Baixe manualmente e salve em: {model_path}"
        ) from exc
    print("[vision] Modelo baixado com sucesso.", file=sys.stderr)
    return model_path


def _import_cv_and_mp():
    try:
        import cv2
        import mediapipe as mp
    except ImportError as exc:
        raise RuntimeError(
            "Dependências 'opencv-python' e 'mediapipe' não instaladas.\n"
            "Instale usando uv (recomendado com Python 3.11):\n"
            "  uv sync\n"
            "ou via pip:\n"
            "  pip install opencv-python mediapipe"
        ) from exc
    return cv2, mp


def _draw_debug_overlay(cv2, frame, landmarks, state: HandState, config: TrackerConfig, fps: float) -> None:
    h, w = frame.shape[:2]

    rx1 = int(config.roi_margin_x * w)
    ry1 = int(config.roi_margin_y * h)
    rx2 = int((1.0 - config.roi_margin_x) * w)
    ry2 = int((1.0 - config.roi_margin_y) * h)
    cv2.rectangle(frame, (rx1, ry1), (rx2, ry2), (90, 90, 90), 1)

    if landmarks is not None:
        pts = [(int(lm.x * w), int(lm.y * h)) for lm in landmarks]
        for a, b in HAND_CONNECTIONS:
            cv2.line(frame, pts[a], pts[b], (180, 220, 180), 2)
        for px, py in pts:
            cv2.circle(frame, (px, py), 3, (0, 255, 160), -1)

    if state.hand_detected:
        tx = int((config.roi_margin_x + state.x * (1.0 - 2.0 * config.roi_margin_x)) * w)
        ty = int((config.roi_margin_y + state.y * (1.0 - 2.0 * config.roi_margin_y)) * h)
        color = (0, 60, 255) if state.is_fist else (0, 220, 255)
        cv2.circle(frame, (tx, ty), 12, color, 2)
        cv2.circle(frame, (tx, ty), 3, color, -1)

    status = "ATIRANDO (PUNHO)" if state.is_fist else ("MAO DETECTADA" if state.hand_detected else "SEM MAO")
    status_color = (0, 60, 255) if state.is_fist else ((0, 230, 120) if state.hand_detected else (0, 180, 255))
    cv2.putText(frame, status, (12, 28), cv2.FONT_HERSHEY_SIMPLEX, 0.75, status_color, 2)
    cv2.putText(
        frame,
        f"pos=({state.x:.2f}, {state.y:.2f}) conf={state.fist_confidence:.2f} fps={fps:.1f}",
        (12, 54),
        cv2.FONT_HERSHEY_SIMPLEX,
        0.55,
        (240, 240, 240),
        1,
    )
    cv2.putText(
        frame,
        f"UDP -> {config.host}:{config.port} | ESC ou Q para sair",
        (12, h - 14),
        cv2.FONT_HERSHEY_SIMPLEX,
        0.5,
        (200, 200, 200),
        1,
    )


def run_capture_loop(
    config: TrackerConfig,
    source: int | str,
    *,
    loop_video: bool = False,
    debug: bool = False,
    stop_event: threading.Event | None = None,
) -> None:
    cv2, mp = _import_cv_and_mp()
    model_path = ensure_model_file(config.model_path)

    is_webcam = isinstance(source, int)
    cap = cv2.VideoCapture(source)
    if not cap.isOpened():
        origin = f"webcam {source}" if is_webcam else f"vídeo '{source}'"
        raise RuntimeError(f"Não foi possível abrir {origin}.")

    if is_webcam:
        cap.set(cv2.CAP_PROP_FRAME_WIDTH, config.frame_width)
        cap.set(cv2.CAP_PROP_FRAME_HEIGHT, config.frame_height)

    base_options = mp.tasks.BaseOptions(model_asset_path=str(model_path))
    options = mp.tasks.vision.HandLandmarkerOptions(
        base_options=base_options,
        running_mode=mp.tasks.vision.RunningMode.VIDEO,
        num_hands=1,
        min_hand_detection_confidence=config.min_detection_confidence,
        min_hand_presence_confidence=config.min_presence_confidence,
        min_tracking_confidence=config.min_tracking_confidence,
    )

    processor = HandControlProcessor(config)
    source_label = "webcam" if is_webcam else "video"
    last_timestamp_ms = -1
    fps = 0.0
    fps_timer = time.monotonic()
    fps_frames = 0

    print(
        f"[vision] Iniciando captura ({source_label}={source}) -> UDP {config.host}:{config.port}",
        file=sys.stderr,
    )

    try:
        with (
            mp.tasks.vision.HandLandmarker.create_from_options(options) as landmarker,
            UdpSender(config.host, config.port, source=source_label) as sender,
        ):
            while not (stop_event is not None and stop_event.is_set()):
                ok, frame = cap.read()
                if not ok:
                    if not is_webcam and loop_video:
                        cap.set(cv2.CAP_PROP_POS_FRAMES, 0)
                        continue
                    break

                if is_webcam and config.mirror_horizontal:
                    frame = cv2.flip(frame, 1)

                h, w = frame.shape[:2]
                aspect_ratio = (w / h) if h > 0 else 1.0

                rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
                mp_image = mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb)

                now_ms = int(time.monotonic() * 1000)
                if now_ms <= last_timestamp_ms:
                    now_ms = last_timestamp_ms + 1
                last_timestamp_ms = now_ms

                result = landmarker.detect_for_video(mp_image, now_ms)
                landmarks = result.hand_landmarks[0] if result.hand_landmarks else None
                state = processor.update(landmarks, aspect_ratio=aspect_ratio)
                sender.send_state(state)

                fps_frames += 1
                elapsed = time.monotonic() - fps_timer
                if elapsed >= 0.5:
                    fps = fps_frames / elapsed
                    fps_frames = 0
                    fps_timer = time.monotonic()

                if debug:
                    _draw_debug_overlay(cv2, frame, landmarks, state, config, fps)
                    cv2.imshow("HandTracker Debug", frame)
                    key = cv2.waitKey(1) & 0xFF
                    if key in (27, ord("q"), ord("Q")):
                        break
    finally:
        cap.release()
        if debug:
            cv2.destroyAllWindows()

