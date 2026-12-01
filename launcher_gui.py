#!/usr/bin/env python3
"""Tkinter launcher for both source and PyInstaller builds."""

from __future__ import annotations

import ctypes
import io
import logging
import os
from pathlib import Path
import queue
import re
import signal
import subprocess
import sys
import threading
import time
import tkinter as tk
from tkinter import ttk
import urllib.error
import urllib.request
import webbrowser

from app_logging import configure_logging


IS_FROZEN = bool(getattr(sys, "frozen", False))
APP_DIR = (
    Path(sys.executable).resolve().parent
    if IS_FROZEN
    else Path(__file__).resolve().parent
)
RESOURCE_ROOT = Path(getattr(sys, "_MEIPASS", APP_DIR))
logger = logging.getLogger("local_assistant.gui")


def _worker_stdio() -> None:
    if os.name != "nt":
        return
    import msvcrt
    from ctypes import wintypes

    get_std_handle = ctypes.windll.kernel32.GetStdHandle
    get_std_handle.restype = wintypes.HANDLE
    for stream_name, standard_handle in (("stdout", -11), ("stderr", -12)):
        if getattr(sys, stream_name, None) is not None:
            continue
        handle = get_std_handle(standard_handle)
        if handle in (None, 0, wintypes.HANDLE(-1).value):
            setattr(sys, stream_name, open(os.devnull, "w", encoding="utf-8"))
            continue
        descriptor = msvcrt.open_osfhandle(handle, os.O_TEXT)
        binary_stream = os.fdopen(descriptor, "wb", buffering=0, closefd=False)
        setattr(
            sys,
            stream_name,
            io.TextIOWrapper(
                binary_stream,
                encoding="utf-8",
                errors="replace",
                line_buffering=True,
            ),
        )


def _check_bundle() -> int:
    import importlib

    required_modules = ("assistant", "run", "backend.agents", "tkinter", "docx")
    try:
        for module_name in required_modules:
            importlib.import_module(module_name)
    except (ImportError, OSError) as error:
        print(f"Bundle module check failed: {error}", file=sys.stderr)
        return 1

    required_files = (
        RESOURCE_ROOT / "assets" / "app.ico",
        RESOURCE_ROOT / "web" / "index.html",
        RESOURCE_ROOT / "web" / "app.js",
        RESOURCE_ROOT / "web" / "app.css",
    )
    missing_files = [path for path in required_files if not path.is_file()]
    if missing_files:
        print(
            "Bundle resources missing: "
            + ", ".join(str(path) for path in missing_files),
            file=sys.stderr,
        )
        return 1
    print("Bundle check passed.")
    return 0


if len(sys.argv) > 1 and sys.argv[1] == "--check-bundle":
    raise SystemExit(_check_bundle())


if len(sys.argv) > 1 and sys.argv[1] == "--worker-run":
    _worker_stdio()
    import run

    raise SystemExit(run.main(sys.argv[2:]))


class _IoCounters(ctypes.Structure):
    _fields_ = [
        ("ReadOperationCount", ctypes.c_uint64),
        ("WriteOperationCount", ctypes.c_uint64),
        ("OtherOperationCount", ctypes.c_uint64),
        ("ReadTransferCount", ctypes.c_uint64),
        ("WriteTransferCount", ctypes.c_uint64),
        ("OtherTransferCount", ctypes.c_uint64),
    ]


class _BasicExtendedLimitInformation(ctypes.Structure):
    _fields_ = [
        ("PerProcessUserTimeLimit", ctypes.c_longlong),
        ("PerJobUserTimeLimit", ctypes.c_longlong),
        ("LimitFlags", ctypes.c_uint32),
        ("MinimumWorkingSetSize", ctypes.c_size_t),
        ("MaximumWorkingSetSize", ctypes.c_size_t),
        ("ActiveProcessLimit", ctypes.c_uint32),
        ("Affinity", ctypes.c_size_t),
        ("PriorityClass", ctypes.c_uint32),
        ("SchedulingClass", ctypes.c_uint32),
    ]


class _ExtendedLimitInformation(ctypes.Structure):
    _fields_ = [
        ("BasicLimitInformation", _BasicExtendedLimitInformation),
        ("IoInfo", _IoCounters),
        ("ProcessMemoryLimit", ctypes.c_size_t),
        ("JobMemoryLimit", ctypes.c_size_t),
        ("PeakProcessMemoryUsed", ctypes.c_size_t),
        ("PeakJobMemoryUsed", ctypes.c_size_t),
    ]


class _JobObject:
    """Windows process-tree guard that terminates descendants on close."""

    def __init__(self, process: subprocess.Popen) -> None:
        from ctypes import wintypes

        kernel32 = ctypes.windll.kernel32
        kernel32.CreateJobObjectW.restype = wintypes.HANDLE
        kernel32.OpenProcess.restype = wintypes.HANDLE
        kernel32.CloseHandle.argtypes = [wintypes.HANDLE]
        self._handle = kernel32.CreateJobObjectW(None, None)
        if not self._handle:
            raise OSError("Не удалось создать Windows Job Object.")

        limits = _ExtendedLimitInformation()
        limits.BasicLimitInformation.LimitFlags = 0x2000
        kernel32.SetInformationJobObject.argtypes = [
            wintypes.HANDLE,
            ctypes.c_int,
            ctypes.c_void_p,
            wintypes.DWORD,
        ]
        if not kernel32.SetInformationJobObject(
            self._handle,
            9,
            ctypes.byref(limits),
            ctypes.sizeof(limits),
        ):
            self.close()
            raise OSError("Не удалось настроить завершение дерева процессов.")

        kernel32.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
        process_handle = kernel32.OpenProcess(0x0100 | 0x0001, False, process.pid)
        if not process_handle:
            self.close()
            raise OSError("Не удалось открыть процесс лаунчера для управления.")
        try:
            if not kernel32.AssignProcessToJobObject(self._handle, process_handle):
                self.close()
                raise OSError("Не удалось связать дочерний процесс с Job Object.")
        finally:
            kernel32.CloseHandle(process_handle)

    def close(self) -> None:
        if getattr(self, "_handle", None):
            ctypes.windll.kernel32.CloseHandle(self._handle)
            self._handle = None


class LauncherWindow:
    def __init__(self, root: tk.Tk, arguments: list[str]) -> None:
        self.root = root
        self.arguments = arguments
        self.events: queue.Queue[tuple[str, object]] = queue.Queue()
        self.process: subprocess.Popen[str] | None = None
        self.job: _JobObject | None = None
        self.stopping = False
        self.closing = False
        self.details_visible = False
        self.browser_opened = False
        self.web_url = self._make_web_url(arguments)

        self.root.title("Локальный AI-ассистент")
        self.root.geometry("620x250")
        self.root.minsize(500, 220)
        icon_path = RESOURCE_ROOT / "assets" / "app.ico"
        if os.name == "nt" and icon_path.is_file():
            self.root.iconbitmap(str(icon_path))
        self.root.protocol("WM_DELETE_WINDOW", self.exit)

        container = ttk.Frame(root, padding=16)
        container.pack(fill=tk.BOTH, expand=True)
        self.stage_var = tk.StringVar(value="Подготовка к запуску…")
        ttk.Label(
            container,
            textvariable=self.stage_var,
            font=("Segoe UI", 11, "bold"),
        ).pack(anchor=tk.W)

        self.progress = ttk.Progressbar(container, mode="indeterminate", maximum=100)
        self.progress.pack(fill=tk.X, pady=(10, 12))
        self.progress.start(12)

        button_row = ttk.Frame(container)
        button_row.pack(fill=tk.X)
        self.open_button = ttk.Button(
            button_row,
            text="Открыть в браузере",
            command=self.open_browser,
            state=tk.DISABLED,
        )
        self.open_button.pack(side=tk.LEFT)
        self.control_button = ttk.Button(
            button_row,
            text="Остановить",
            command=self.stop_or_restart,
        )
        self.control_button.pack(side=tk.LEFT, padx=(8, 0))
        ttk.Button(button_row, text="Выход", command=self.exit).pack(
            side=tk.RIGHT,
        )
        self.details_button = ttk.Button(
            container,
            text="Показать журнал",
            command=self.toggle_details,
        )
        self.details_button.pack(anchor=tk.W, pady=(10, 0))

        self.log_frame = ttk.Frame(container)
        self.log_text = tk.Text(
            self.log_frame,
            height=9,
            wrap=tk.WORD,
            state=tk.DISABLED,
            font=("Consolas", 9),
        )
        scrollbar = ttk.Scrollbar(
            self.log_frame,
            orient=tk.VERTICAL,
            command=self.log_text.yview,
        )
        self.log_text.configure(yscrollcommand=scrollbar.set)
        self.log_text.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)

        self._start_worker()
        self.root.after(100, self._process_events)
        self._start_status_monitor()

    @staticmethod
    def _argument_value(arguments: list[str], name: str, default: str) -> str:
        for index, value in enumerate(arguments):
            if value == name and index + 1 < len(arguments):
                return arguments[index + 1]
            if value.startswith(name + "="):
                return value.split("=", 1)[1]
        return os.environ.get(
            "ASSISTANT_WEB_PORT" if name == "--web-port" else "ASSISTANT_WEB_HOST",
            default,
        )

    @classmethod
    def _make_web_url(cls, arguments: list[str]) -> str:
        host = cls._argument_value(arguments, "--web-host", "127.0.0.1")
        port = cls._argument_value(arguments, "--web-port", "5000")
        if host in {"0.0.0.0", "::"}:
            host = "127.0.0.1" if host == "0.0.0.0" else "[::1]"
        elif ":" in host and not host.startswith("["):
            host = f"[{host}]"
        return f"http://{host}:{port}"

    def _start_worker(self) -> None:
        if self.process is not None and self.process.poll() is None:
            return
        self.stopping = False
        self.browser_opened = False
        self.web_url = self._make_web_url(self.arguments)
        self.stage_var.set("Определение оборудования…")
        self.control_button.configure(text="Остановить", state=tk.NORMAL)
        self.open_button.configure(state=tk.DISABLED)
        self.progress.configure(mode="indeterminate", value=0)
        self.progress.start(12)

        if IS_FROZEN:
            command = [sys.executable, "--worker-run", *self.arguments]
        else:
            command = [
                sys.executable,
                str(APP_DIR / "run.py"),
                *self.arguments,
            ]
        environment = os.environ.copy()
        environment["PYTHONUNBUFFERED"] = "1"
        options: dict[str, object] = {
            "cwd": APP_DIR,
            "env": environment,
            "stdout": subprocess.PIPE,
            "stderr": subprocess.STDOUT,
            "stdin": subprocess.DEVNULL,
            "text": True,
            "encoding": "utf-8",
            "errors": "replace",
            "bufsize": 1,
        }
        if os.name == "nt":
            startup_info = subprocess.STARTUPINFO()
            startup_info.dwFlags |= subprocess.STARTF_USESHOWWINDOW
            startup_info.wShowWindow = 0
            options["startupinfo"] = startup_info
            options["creationflags"] = (
                subprocess.CREATE_NEW_CONSOLE
                | subprocess.CREATE_NEW_PROCESS_GROUP
            )
        else:
            options["start_new_session"] = True
        try:
            self.process = subprocess.Popen(command, **options)
        except OSError as error:
            logger.exception("Не удалось запустить процесс лаунчера.")
            self._append_log(f"Не удалось запустить worker: {error}")
            self.stage_var.set("Ошибка запуска")
            self.control_button.configure(text="Перезапустить")
            self.progress.stop()
            return

        if os.name == "nt":
            try:
                self.job = _JobObject(self.process)
            except OSError as error:
                self._append_log(f"Предупреждение: контроль дерева процессов: {error}")
                self.job = None
        threading.Thread(
            target=self._read_worker_output,
            args=(self.process,),
            daemon=True,
        ).start()

    def _read_worker_output(self, process: subprocess.Popen[str]) -> None:
        if process.stdout is None:
            return
        for line in process.stdout:
            self.events.put(("log", line.rstrip("\r\n")))

    def _start_status_monitor(self) -> None:
        def monitor() -> None:
            token = os.environ.get("ASSISTANT_API_TOKEN", "")
            while not self.closing:
                process = self.process
                if process is not None and process.poll() is None:
                    request = urllib.request.Request(
                        f"{self.web_url}/api/status",
                        headers=(
                            {"Authorization": f"Bearer {token}"}
                            if token
                            else {}
                        ),
                    )
                    try:
                        with urllib.request.urlopen(request, timeout=1.0) as response:
                            if response.status == 200:
                                payload = response.read(64_000).decode("utf-8")
                                self.events.put(("web_status", payload))
                    except (OSError, urllib.error.URLError, TimeoutError):
                        pass
                time.sleep(0.7)

        threading.Thread(target=monitor, daemon=True).start()

    def _process_events(self) -> None:
        try:
            while True:
                event, value = self.events.get_nowait()
                if event == "log":
                    self._handle_log(str(value))
                elif event == "web_status":
                    self._handle_web_status(str(value))
                elif event == "stopped":
                    self.stopping = False
                    if self.closing:
                        self._finish_close()
                    else:
                        self.progress.stop()
                        self.stage_var.set("Ассистент остановлен")
                        self.control_button.configure(
                            text="Перезапустить",
                            state=tk.NORMAL,
                        )
        except queue.Empty:
            pass

        process = self.process
        if process is not None and process.poll() is not None and not self.stopping:
            if self.job is not None:
                self.job.close()
                self.job = None
            self.progress.stop()
            self.control_button.configure(text="Перезапустить", state=tk.NORMAL)
            if self.closing:
                self._finish_close()
            elif process.returncode == 0:
                self.stage_var.set("Работа ассистента завершена")
            else:
                logger.error(
                    "Worker завершился с кодом %s.",
                    process.returncode,
                )
                self.stage_var.set(f"Процесс завершился с кодом {process.returncode}")
        if not self.closing:
            self.root.after(100, self._process_events)

    def _handle_log(self, line: str) -> None:
        self._append_log(line)
        stages = (
            "Определение оборудования",
            "Проверка/загрузка llama-server",
            "Проверка/загрузка модели",
            "Запуск веб-интерфейса",
        )
        for stage in stages:
            if stage in line:
                self.stage_var.set(stage + "…")
                break
        progress_match = re.search(r"\b(\d{1,3})%", line)
        if progress_match:
            percentage = min(100, int(progress_match.group(1)))
            self.progress.stop()
            self.progress.configure(mode="determinate", value=10 + percentage * 0.8)
        if "Модель не найдена; скачиваю" in line:
            self.stage_var.set("Загрузка модели GGUF…")
        elif "локальная модель загружается" in line:
            self.stage_var.set("Запуск веб-интерфейса; загрузка модели…")

    def _handle_web_status(self, payload: str) -> None:
        self.open_button.configure(state=tk.NORMAL)
        if not self.browser_opened:
            self.browser_opened = True
            webbrowser.open(self.web_url)
        try:
            import json

            status = json.loads(payload)
        except (ValueError, TypeError):
            self.stage_var.set("Веб-интерфейс запущен")
            return
        model_status = status.get("status")
        if model_status == "ready":
            self.stage_var.set("Ассистент готов — веб-интерфейс открыт")
            self.progress.stop()
            self.progress.configure(mode="determinate", value=100)
        elif model_status == "error":
            self.stage_var.set(f"Ошибка загрузки модели: {status.get('error', '')}")
        else:
            elapsed = status.get("loading_seconds", 0)
            self.stage_var.set(f"Веб-интерфейс запущен; загрузка модели: {elapsed} с")

    def _append_log(self, line: str) -> None:
        self.log_text.configure(state=tk.NORMAL)
        self.log_text.insert(tk.END, line + "\n")
        current_lines = int(self.log_text.index("end-1c").split(".")[0])
        if current_lines > 600:
            self.log_text.delete("1.0", f"{current_lines - 600}.0")
        self.log_text.see(tk.END)
        self.log_text.configure(state=tk.DISABLED)

    def toggle_details(self) -> None:
        if self.details_visible:
            self.log_frame.pack_forget()
            self.details_button.configure(text="Показать журнал")
            self.root.geometry("620x250")
        else:
            self.log_frame.pack(fill=tk.BOTH, expand=True, pady=(8, 0))
            self.details_button.configure(text="Скрыть журнал")
            self.root.geometry("720x500")
        self.details_visible = not self.details_visible

    def open_browser(self) -> None:
        webbrowser.open(self.web_url)

    def stop_or_restart(self) -> None:
        if self.process is not None and self.process.poll() is None:
            self.stopping = True
            self.control_button.configure(state=tk.DISABLED)
            self.stage_var.set("Останавливаю ассистент и модельный сервер…")
            threading.Thread(target=self._stop_worker, daemon=True).start()
        else:
            self._start_worker()

    def _stop_worker(self) -> None:
        process = self.process
        if process is not None and process.poll() is None:
            if os.name == "nt":
                try:
                    process.send_signal(signal.CTRL_BREAK_EVENT)
                    process.wait(timeout=8)
                except (OSError, subprocess.TimeoutExpired):
                    subprocess.run(
                        ["taskkill.exe", "/PID", str(process.pid), "/T", "/F"],
                        stdout=subprocess.DEVNULL,
                        stderr=subprocess.DEVNULL,
                        check=False,
                        timeout=5,
                    )
                    try:
                        process.wait(timeout=5)
                    except subprocess.TimeoutExpired:
                        process.kill()
                        process.wait()
            else:
                try:
                    os.killpg(process.pid, signal.SIGTERM)
                except ProcessLookupError:
                    pass
                try:
                    process.wait(timeout=10)
                except subprocess.TimeoutExpired:
                    pass
                deadline = time.monotonic() + 10
                while time.monotonic() < deadline:
                    try:
                        os.killpg(process.pid, 0)
                    except ProcessLookupError:
                        break
                    time.sleep(0.1)
                else:
                    try:
                        os.killpg(process.pid, signal.SIGKILL)
                    except ProcessLookupError:
                        pass
                if process.poll() is None:
                    process.wait()
        if self.job is not None:
            self.job.close()
            self.job = None
        self.events.put(("stopped", None))

    def exit(self) -> None:
        if self.closing:
            return
        self.closing = True
        if self.stopping:
            return
        process = self.process
        if process is not None and process.poll() is None:
            self.stopping = True
            self.stage_var.set("Завершаю дочерние процессы…")
            self.control_button.configure(state=tk.DISABLED)
            threading.Thread(target=self._stop_worker, daemon=True).start()
        else:
            self._finish_close()

    def _finish_close(self) -> None:
        if self.root.winfo_exists():
            self.root.destroy()


def main() -> int:
    configure_logging(APP_DIR)
    logger.info(
        "Запуск GUI лаунчера: os=%s frozen=%s",
        sys.platform,
        IS_FROZEN,
    )
    root = tk.Tk()
    LauncherWindow(root, sys.argv[1:])
    root.mainloop()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
