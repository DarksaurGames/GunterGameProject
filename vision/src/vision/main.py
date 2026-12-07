from __future__ import annotations

import argparse
import sys
from pathlib import Path

from vision.config import DEFAULT_MODEL_PATH, TrackerConfig
from vision.detector import ensure_model_file, run_capture_loop
from vision.lifecycle import setup_lifecycle
from vision.simulator import run_demo_loop, run_interactive_mock
from vision.transport import UdpReceiver


def _add_network_args(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--host", default="127.0.0.1", help="Host UDP de destino (padrão: 127.0.0.1)")
    parser.add_argument("--port", type=int, default=5005, help="Porta UDP de destino (padrão: 5005)")
    parser.add_argument(
        "--parent-pid",
        type=int,
        default=None,
        help="PID do processo pai (ex.: Godot); encerra automaticamente se o pai fechar",
    )


def _add_tuning_args(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--alpha", type=float, default=0.35, help="Fator de suavização EMA (0.05..1.0)")
    parser.add_argument("--margin-x", type=float, default=0.15, help="Margem horizontal da ROI (0.0..0.4)")
    parser.add_argument("--margin-y", type=float, default=0.15, help="Margem vertical da ROI (0.0..0.4)")
    parser.add_argument("--model", type=Path, default=DEFAULT_MODEL_PATH, help="Caminho do arquivo .task do MediaPipe")
    parser.add_argument("--debug", action="store_true", help="Mostra janela OpenCV com landmarks e status")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="python -m vision",
        description="Rastreador de mão (MediaPipe) + comunicação UDP para Godot 4.",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_cam = sub.add_parser("webcam", help="Usa a webcam real com MediaPipe e envia via UDP.")
    _add_network_args(p_cam)
    _add_tuning_args(p_cam)
    p_cam.add_argument("--camera", type=int, default=0, help="Índice da webcam (padrão: 0)")
    p_cam.add_argument("--no-mirror", action="store_true", help="Desativa espelhamento horizontal")

    p_vid = sub.add_parser("video", help="Processa um arquivo de vídeo de mão com MediaPipe e envia via UDP.")
    p_vid.add_argument("path", type=str, help="Caminho do arquivo de vídeo (.mp4, .avi, etc.)")
    p_vid.add_argument("--loop", action="store_true", help="Reinicia o vídeo ao chegar no fim")
    _add_network_args(p_vid)
    _add_tuning_args(p_vid)

    p_mock = sub.add_parser("mock", help="Abre janela interativa controlada pelo mouse enviando UDP real.")
    _add_network_args(p_mock)
    p_mock.add_argument("--fps", type=float, default=60.0, help="Taxa de envio em Hz (padrão: 60)")

    p_demo = sub.add_parser("demo", help="Envia movimento automático em 8 + tiros periódicos via UDP (sem janela).")
    _add_network_args(p_demo)
    p_demo.add_argument("--fps", type=float, default=60.0, help="Taxa de envio em Hz (padrão: 60)")
    p_demo.add_argument("--duration", type=float, default=None, help="Duração em segundos (padrão: infinito)")

    p_listen = sub.add_parser("listen", help="Escuta pacotes UDP no terminal para depurar sem abrir a Godot.")
    _add_network_args(p_listen)

    p_dl = sub.add_parser("download-model", help="Baixa o arquivo hand_landmarker.task do MediaPipe.")
    p_dl.add_argument("--model", type=Path, default=DEFAULT_MODEL_PATH, help="Destino do arquivo .task")

    return parser


def _run_listener(host: str, port: int) -> None:
    print(f"[listen] Aguardando pacotes UDP em {host}:{port} (Ctrl+C para sair)...", file=sys.stderr)
    with UdpReceiver(host, port, timeout=0.5) as receiver:
        try:
            while True:
                pkt = receiver.recv_packet()
                if pkt is None:
                    continue
                status = "TIRO" if pkt.is_fist else ("MAO " if pkt.hand_detected else "NONE")
                print(
                    f"seq={pkt.seq:5d} [{pkt.source:6s}] {status} "
                    f"x={pkt.x:.3f} y={pkt.y:.3f} conf={pkt.fist_confidence:.2f}"
                )
        except KeyboardInterrupt:
            pass


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    try:
        if args.command == "download-model":
            ensure_model_file(args.model)
            return 0

        if args.command == "listen":
            _run_listener(args.host, args.port)
            return 0

        config = TrackerConfig(host=args.host, port=args.port)
        stop_event = setup_lifecycle(parent_pid=getattr(args, "parent_pid", None))

        if args.command == "demo":
            run_demo_loop(config, fps=args.fps, duration=args.duration, stop_event=stop_event)
            return 0

        if args.command == "mock":
            run_interactive_mock(config, fps=args.fps)
            return 0

        config.smoothing_alpha = args.alpha
        config.roi_margin_x = args.margin_x
        config.roi_margin_y = args.margin_y
        config.model_path = args.model

        if args.command == "webcam":
            config.camera_index = args.camera
            config.mirror_horizontal = not args.no_mirror
            run_capture_loop(config, source=args.camera, debug=args.debug, stop_event=stop_event)
        else:
            run_capture_loop(
                config,
                source=args.path,
                loop_video=args.loop,
                debug=args.debug,
                stop_event=stop_event,
            )
    except RuntimeError as exc:
        print(f"[erro] {exc}", file=sys.stderr)
        return 1

    return 0


if __name__ == "__main__":
    raise SystemExit(main())

