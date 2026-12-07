from __future__ import annotations

import os
import signal
import threading
import time
from pathlib import Path


def is_pid_alive(pid: int) -> bool:
    if pid <= 0:
        return False

    if os.name == "nt":
        import ctypes

        synchronize = 0x00100000
        handle = ctypes.windll.kernel32.OpenProcess(synchronize, False, pid)
        if not handle:
            return False
        try:
            wait_result = ctypes.windll.kernel32.WaitForSingleObject(handle, 0)
            return wait_result != 0  # WAIT_OBJECT_0 == 0 significa encerrado
        finally:
            ctypes.windll.kernel32.CloseHandle(handle)

    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True

    # Em Linux, um processo zumbi ('Z') ainda responde ao kill(pid, 0), mas já encerrou
    stat_path = Path(f"/proc/{pid}/stat")
    if stat_path.exists():
        try:
            content = stat_path.read_text(encoding="utf-8")
            rparen = content.rfind(")")
            if rparen != -1:
                state = content[rparen + 2 : rparen + 3]
                if state == "Z":
                    return False
        except OSError:
            return False

    return True


def setup_lifecycle(
    parent_pid: int | None = None,
    poll_interval: float = 0.25,
) -> threading.Event:
    stop_event = threading.Event()

    def _handle_signal(_signum, _frame) -> None:
        stop_event.set()

    if threading.current_thread() is threading.main_thread():
        signal.signal(signal.SIGINT, _handle_signal)
        if hasattr(signal, "SIGTERM"):
            signal.signal(signal.SIGTERM, _handle_signal)

    if parent_pid is not None and parent_pid > 0:
        def _watch_parent() -> None:
            while not stop_event.is_set():
                if not is_pid_alive(parent_pid):
                    stop_event.set()
                    time.sleep(0.6)
                    os._exit(0)
                time.sleep(poll_interval)

        watcher = threading.Thread(target=_watch_parent, name="parent-pid-watchdog", daemon=True)
        watcher.start()

    return stop_event

