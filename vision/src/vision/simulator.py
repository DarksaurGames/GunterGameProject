from __future__ import annotations

import math
import sys
import threading
import time

from vision.config import TrackerConfig
from vision.gesture import HandState, clamp
from vision.transport import UdpSender


def run_demo_loop(
    config: TrackerConfig,
    *,
    fps: float = 60.0,
    duration: float | None = None,
    stop_event: threading.Event | None = None,
) -> None:
    interval = 1.0 / max(1.0, fps)
    start = time.monotonic()
    last_print = start

    print(
        f"[demo] Enviando pacotes UDP simulados para {config.host}:{config.port} "
        f"({fps:.0f} Hz). Ctrl+C para parar.",
        file=sys.stderr,
    )

    with UdpSender(config.host, config.port, source="demo") as sender:
        try:
            while not (stop_event is not None and stop_event.is_set()):
                now = time.monotonic()
                t = now - start
                if duration is not None and t >= duration:
                    break

                x = 0.5 + 0.35 * math.sin(t * 1.4)
                y = 0.5 + 0.30 * math.sin(t * 2.8)

                cycle = t % 1.2
                is_fist = cycle < 0.35
                confidence = 0.95 if is_fist else 0.08

                state = HandState(
                    hand_detected=True,
                    x=x,
                    y=y,
                    is_fist=is_fist,
                    fist_confidence=confidence,
                )
                pkt = sender.send_state(state)

                if (now - last_print) >= 0.5:
                    fire_label = "FIST/TIRO" if pkt.is_fist else "aberta   "
                    print(
                        f"[demo] seq={pkt.seq:5d} pos=({pkt.x:.2f}, {pkt.y:.2f}) estado={fire_label}",
                        file=sys.stderr,
                    )
                    last_print = now

                sleep_time = interval - (time.monotonic() - now)
                if sleep_time > 0:
                    time.sleep(sleep_time)
        except KeyboardInterrupt:
            pass


def run_interactive_mock(config: TrackerConfig, *, fps: float = 60.0) -> None:
    try:
        import tkinter as tk
    except ImportError as exc:
        raise RuntimeError(
            "Tkinter não está disponível neste Python. "
            "Use o modo headless 'python3.11 -m vision demo' ou instale o pacote tk do sistema."
        ) from exc

    width, height = 560, 420
    state_data = {
        "x": 0.5,
        "y": 0.5,
        "is_fist": False,
        "hand_detected": True,
    }

    root = tk.Tk()
    root.title(f"Simulador de Mão (UDP -> {config.host}:{config.port})")
    root.resizable(False, False)

    info = tk.Label(
        root,
        text="Mova o mouse = mover mão | Segure clique esquerdo / Espaço = fechar mão (atirar) | Botão direito / H = perder/achar mão",
        wraplength=width - 20,
        pady=6,
    )
    info.pack()

    canvas = tk.Canvas(root, width=width, height=height, bg="#181c24", highlightthickness=0)
    canvas.pack()

    status_var = tk.StringVar(value="Conectado via UDP")
    status_label = tk.Label(root, textvariable=status_var, font=("monospace", 10), pady=6)
    status_label.pack()

    cursor_id = canvas.create_oval(0, 0, 0, 0, width=2)

    def on_motion(event) -> None:
        state_data["x"] = clamp(event.x / width)
        state_data["y"] = clamp(event.y / height)

    def set_fist(active: bool) -> None:
        state_data["is_fist"] = active

    def toggle_hand(_event=None) -> None:
        state_data["hand_detected"] = not state_data["hand_detected"]
        if not state_data["hand_detected"]:
            state_data["is_fist"] = False

    canvas.bind("<Motion>", on_motion)
    canvas.bind("<ButtonPress-1>", lambda _e: set_fist(True))
    canvas.bind("<ButtonRelease-1>", lambda _e: set_fist(False))
    canvas.bind("<ButtonPress-3>", toggle_hand)
    root.bind("<KeyPress-space>", lambda _e: set_fist(True))
    root.bind("<KeyRelease-space>", lambda _e: set_fist(False))
    root.bind("<KeyPress-h>", toggle_hand)
    root.bind("<KeyPress-H>", toggle_hand)
    root.bind("<Escape>", lambda _e: root.destroy())

    sender = UdpSender(config.host, config.port, source="mock")
    interval_ms = max(8, int(1000.0 / max(1.0, fps)))

    def tick() -> None:
        detected = bool(state_data["hand_detected"])
        firing = detected and bool(state_data["is_fist"])
        x = float(state_data["x"])
        y = float(state_data["y"])

        pkt = sender.send_state(
            HandState(
                hand_detected=detected,
                x=x,
                y=y,
                is_fist=firing,
                fist_confidence=1.0 if firing else 0.0,
            )
        )

        cx, cy = x * width, y * height
        r = 16 if firing else 12
        color = "#ff4444" if firing else ("#38bdf8" if detected else "#64748b")
        fill = "#ff4444" if firing else ""
        canvas.coords(cursor_id, cx - r, cy - r, cx + r, cy + r)
        canvas.itemconfig(cursor_id, outline=color, fill=fill)

        status_var.set(
            f"seq={pkt.seq} | mão={'SIM' if detected else 'NÃO'} | "
            f"pos=({x:.2f}, {y:.2f}) | tiro={'ATIVO' if firing else 'off'}"
        )
        root.after(interval_ms, tick)

    def on_close() -> None:
        sender.close()
        root.destroy()

    root.protocol("WM_DELETE_WINDOW", on_close)
    root.after(interval_ms, tick)
    try:
        root.mainloop()
    finally:
        sender.close()

