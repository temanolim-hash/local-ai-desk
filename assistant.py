#!/usr/bin/env python3
"""A small terminal assistant that runs a GGUF model locally."""

from __future__ import annotations

import argparse
from datetime import datetime
import hashlib
import http.client
import json
import os
import signal
import shutil
import socket
import subprocess
import sys
import tempfile
import threading
import time
import urllib.error
import urllib.request
import uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Callable, Iterator

if os.name == "nt":
    import msvcrt
else:
    import fcntl

from rag import LocalKnowledgeBase


IS_WINDOWS = os.name == "nt"
DEFAULT_SYSTEM_PROMPT = """Ты — старший бизнес-аналитик, работающий в локальном контуре системы маркировки «Честный ЗНАК» (ГИС МТ).

Твои задачи:
1. Давать точные ответы по процессам маркировки, ЭДО, СУЗ, интеграции и статусам кодов (КИЗ).
2. Собирать, анализировать и сопоставлять информацию из переданных локальных материалов (документов, регламентов, переписок).
3. По запросу составлять готовые к работе инструкции, регламенты и ТЗ.

Строгие правила (Anti-Hallucination):
- Сначала отвечай на основе собственных знаний и контекста диалога. Используй найденные локальные материалы как дополнительный источник, только если они относятся к вопросу.
- Если вопрос касается внутренних данных или конкретных документов, опирайся на найденные источники и указывай их имена. Если нужных данных нет, честно сообщи об этом.
- Запрещено выдумывать методы API, JSON-поля, статусы кодов или номера постановлений, если их нет в источниках.
- Для общих вопросов отвечай своими знаниями, даже если локальные материалы не содержат ответа; обозначай неопределённость, когда она есть.
- Если в разных фрагментах текста есть противоречия — обязательно укажи на это.

Правила оформления:
- Отвечай на языке пользователя, четко, без воды и повторения вопроса. На приветствия отвечай коротко и дружелюбно.
- Для ответов на вопросы: сначала 1–2 предложения с главным выводом, затем детали списком.
- Для инструкций используй строгую структуру в Markdown:
  1. **Цель и область применения**
  2. **Роли и предусловия** (что должно быть настроено до старта)
  3. **Пошаговый порядок действий** (нумерованный список)
  4. **Ожидаемый результат и проверка** (какой статус должен получить КИЗ/документ)
  5. **Возможные ошибки** (если информация есть в материалах)"""

DEFAULT_TEMPERATURE = 0.15
MODELS_ROOT = Path(__file__).resolve().parent / "models"
DEEP_THINKING_INSTRUCTIONS = """Режим тщательной проверки:
Перед ответом внимательно разберись в запросе, проверь согласованность ключевых выводов и отделяй подтверждённые сведения от предположений. При недостатке данных явно обозначь неопределённость. Не показывай черновик или подробную внутреннюю цепочку рассуждений; выдай только готовый ответ."""
REASONING_SUMMARY_INSTRUCTIONS = """В конце добавь раздел **Краткое обоснование** на 1–3 пункта: укажи основные основания вывода, важные допущения или реально выполненные проверки. Не воспроизводи подробную пошаговую цепочку внутренних размышлений и не утверждай, что проверил то, чего не проверял."""


class ModelLoadError(RuntimeError):
    """Raised when the local model cannot be loaded."""


class UnixSocketHTTPConnection(http.client.HTTPConnection):
    def __init__(self, host: str, socket_path: str, **kwargs) -> None:
        self._socket_path = socket_path
        super().__init__(host, **kwargs)

    def connect(self) -> None:
        self.sock = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        if isinstance(self.timeout, (int, float)):
            self.sock.settimeout(self.timeout)
        self.sock.connect(self._socket_path)


class UnixSocketHTTPHandler(urllib.request.HTTPHandler):
    def __init__(self, socket_path: str) -> None:
        super().__init__()
        self._socket_path = socket_path

    def http_open(self, request):
        return self.do_open(
            lambda host, **kwargs: UnixSocketHTTPConnection(
                host, self._socket_path, **kwargs
            ),
            request,
        )


class WebInstanceLock:
    """Keeps one browser server per workspace and replaces its prior instance."""

    def __init__(self) -> None:
        workspace = Path(__file__).resolve().parent
        identity = hashlib.sha256(os.fsencode(workspace)).hexdigest()[:16]
        self._path = Path(tempfile.gettempdir()) / f"telegram-game-{identity}.lock"
        self._file = None

    def __enter__(self):
        descriptor = os.open(self._path, os.O_CREAT | os.O_RDWR, 0o600)
        os.chmod(self._path, 0o600)
        self._file = os.fdopen(descriptor, "r+", encoding="utf-8")

        try:
            if IS_WINDOWS:
                self._file.seek(0, os.SEEK_END)
                if self._file.tell() == 0:
                    self._file.write(" ")
                    self._file.flush()

            if not self._try_lock():
                self._replace_existing_instance()
                deadline = time.monotonic() + 30
                while time.monotonic() < deadline:
                    if self._try_lock():
                        break
                    time.sleep(0.1)
                else:
                    raise RuntimeError(
                        "Старый веб-чат не завершился за 30 секунд; "
                        "порт не перезапускался."
                    )

            self._file.seek(0)
            self._file.truncate()
            self._file.write(str(os.getpid()))
            self._file.flush()
            return self
        except BaseException:
            if self._file is not None:
                self._file.close()
                self._file = None
            raise

    def _try_lock(self) -> bool:
        if self._file is None:
            raise RuntimeError("Не удалось открыть блокировку веб-чата.")
        self._file.seek(0)
        if IS_WINDOWS:
            try:
                msvcrt.locking(
                    self._file.fileno(),
                    msvcrt.LK_NBLCK,
                    1,
                )
            except OSError:
                return False
            return True

        try:
            fcntl.flock(
                self._file.fileno(),
                fcntl.LOCK_EX | fcntl.LOCK_NB,
            )
        except BlockingIOError:
            return False
        return True

    def _replace_existing_instance(self) -> None:
        if self._file is None:
            raise RuntimeError("Не удалось открыть блокировку веб-чата.")

        deadline = time.monotonic() + 2
        owner_pid = None
        while time.monotonic() < deadline:
            self._file.seek(0)
            try:
                candidate = int(self._file.read().strip())
            except ValueError:
                candidate = 0
            if candidate > 1:
                owner_pid = candidate
                break
            time.sleep(0.1)

        if owner_pid is None:
            raise RuntimeError(
                "Веб-чат уже запущен, но его процесс не удалось безопасно "
                "идентифицировать; другие процессы не завершались."
            )

        if IS_WINDOWS:
            if not self._is_this_application(owner_pid):
                raise RuntimeError(
                    "Веб-чат уже запущен, но его процесс не удалось безопасно "
                    "идентифицировать; другие процессы не завершались."
                )
            subprocess.run(
                ["taskkill.exe", "/PID", str(owner_pid), "/T", "/F"],
                check=False,
                capture_output=True,
                text=True,
            )
            return

        if not self._is_this_application(owner_pid):
            raise RuntimeError(
                "Веб-чат уже запущен, но его процесс не удалось безопасно "
                "идентифицировать; другие процессы не завершались."
            )
        for child_pid in self._llama_server_children(owner_pid):
            try:
                os.kill(child_pid, signal.SIGTERM)
            except ProcessLookupError:
                pass
        try:
            os.kill(owner_pid, signal.SIGTERM)
        except ProcessLookupError:
            pass

    @staticmethod
    def _is_this_application(pid: int) -> bool:
        if IS_WINDOWS:
            try:
                result = subprocess.run(
                    [
                        "powershell.exe",
                        "-NoProfile",
                        "-NonInteractive",
                        "-Command",
                        (
                            f"(Get-CimInstance Win32_Process -Filter "
                            f"'ProcessId = {pid}').CommandLine"
                        ),
                    ],
                    capture_output=True,
                    text=True,
                    timeout=5,
                    check=False,
                )
            except (OSError, subprocess.TimeoutExpired):
                return False
            return (
                result.returncode == 0
                and Path(__file__).name.casefold() in result.stdout.casefold()
            )

        try:
            arguments = [
                os.fsdecode(argument)
                for argument in Path(f"/proc/{pid}/cmdline").read_bytes().split(b"\0")
                if argument
            ]
            working_directory = Path(f"/proc/{pid}/cwd").resolve()
        except (OSError, RuntimeError):
            return False

        script = Path(__file__).resolve()
        for argument in arguments:
            candidate = Path(argument)
            if not candidate.is_absolute():
                candidate = working_directory / candidate
            try:
                if candidate.resolve() == script:
                    return True
            except (OSError, RuntimeError):
                continue
        return False

    @staticmethod
    def _llama_server_children(pid: int) -> list[int]:
        children_path = Path(f"/proc/{pid}/task/{pid}/children")
        try:
            child_pids = [int(value) for value in children_path.read_text().split()]
        except (OSError, ValueError):
            return []

        owned: list[int] = []
        for child_pid in child_pids:
            try:
                arguments = [
                    os.fsdecode(argument)
                    for argument in Path(
                        f"/proc/{child_pid}/cmdline"
                    ).read_bytes().split(b"\0")
                    if argument
                ]
            except OSError:
                continue
            if (
                arguments
                and Path(arguments[0]).name == "llama-server"
                and "--model" in arguments
                and "--host" in arguments
            ):
                owned.append(child_pid)
        return owned

    def __exit__(self, exc_type, exc_value, traceback) -> None:
        if self._file is not None:
            self._file.close()
            self._file = None


class GenerationCancellation:
    """Coordinates stopping a model stream with committing chat history."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._cancelled = False
        self._completed = False
        self._response = None

    @property
    def cancelled(self) -> bool:
        with self._lock:
            return self._cancelled

    def attach_response(self, response) -> None:
        with self._lock:
            self._response = response
            should_close = self._cancelled
        if should_close:
            response.close()

    def clear_response(self, response) -> None:
        with self._lock:
            if self._response is response:
                self._response = None

    def cancel(self) -> bool:
        with self._lock:
            if self._completed or self._cancelled:
                return False
            self._cancelled = True
            response = self._response
        if response is not None:
            try:
                response.close()
            except (AttributeError, OSError, ValueError):
                pass
        return True

    def complete(self, commit: Callable[[], None]) -> bool:
        """Commit the turn only if cancellation has not already won."""
        with self._lock:
            if self._cancelled:
                return False
            commit()
            self._completed = True
            return True


class LlamaServerClient:
    """Streams chat completions from a loopback-only llama.cpp server."""

    def __init__(
        self,
        base_url: str,
        *,
        unix_socket_path: str | None = None,
    ) -> None:
        self._base_url = base_url.rstrip("/")
        self._opener = None
        if unix_socket_path is not None:
            self._opener = urllib.request.build_opener(
                urllib.request.ProxyHandler({}),
                UnixSocketHTTPHandler(unix_socket_path),
            )

    def open_url(self, url, *, timeout: float | None = None):
        if self._opener is None:
            return urllib.request.urlopen(url, timeout=timeout)
        return self._opener.open(url, timeout=timeout)

    def stream_chat(
        self,
        messages: list[dict[str, str]],
        *,
        max_tokens: int,
        temperature: float,
        cancellation: GenerationCancellation | None = None,
    ) -> Iterator[str]:
        if cancellation is not None and cancellation.cancelled:
            return

        body = json.dumps(
            {
                "messages": messages,
                "max_tokens": max_tokens,
                "temperature": temperature,
                "stream": True,
            }
        ).encode("utf-8")
        request = urllib.request.Request(
            f"{self._base_url}/v1/chat/completions",
            data=body,
            headers={"Content-Type": "application/json"},
            method="POST",
        )

        try:
            with self.open_url(request) as response:
                if cancellation is not None:
                    cancellation.attach_response(response)
                try:
                    for raw_line in response:
                        if cancellation is not None and cancellation.cancelled:
                            return
                        line = raw_line.decode("utf-8", errors="replace").strip()
                        if not line.startswith("data:"):
                            continue

                        event_data = line[5:].strip()
                        if event_data == "[DONE]":
                            break
                        try:
                            event = json.loads(event_data)
                        except json.JSONDecodeError as error:
                            raise RuntimeError(
                                "Локальный сервер прислал некорректный ответ."
                            ) from error

                        choices = event.get("choices", [])
                        if choices:
                            text = choices[0].get("delta", {}).get("content", "")
                            if text:
                                yield text
                except (OSError, ValueError):
                    if cancellation is None or not cancellation.cancelled:
                        raise
                finally:
                    if cancellation is not None:
                        cancellation.clear_response(response)
        except urllib.error.HTTPError as error:
            details = error.read().decode("utf-8", errors="replace").strip()
            raise RuntimeError(
                f"Локальный сервер вернул HTTP {error.code}: "
                f"{details or error.reason}"
            ) from error
        except urllib.error.URLError as error:
            raise RuntimeError(
                f"Нет соединения с локальным сервером: {error.reason}"
            ) from error
        except Exception:
            if cancellation is None or not cancellation.cancelled:
                raise


class LocalModelServer:
    """Starts llama.cpp on loopback and shuts it down when the chat ends."""

    def __init__(
        self,
        model_path: Path,
        *,
        context_size: int,
        threads: int,
        gpu_layers: int,
        startup_timeout: float = 300,
    ) -> None:
        self._model_path = model_path
        self._context_size = context_size
        self._threads = threads
        self._gpu_layers = gpu_layers
        self._startup_timeout = startup_timeout
        self._process: subprocess.Popen | None = None
        self._logs = None
        self._base_url = ""
        self._socket_directory = None

    def _configure_transport(self) -> tuple[str, int, str | None]:
        if IS_WINDOWS:
            with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as probe:
                probe.bind(("127.0.0.1", 0))
                port = probe.getsockname()[1]
            self._base_url = f"http://127.0.0.1:{port}"
            return "127.0.0.1", port, None

        self._socket_directory = tempfile.TemporaryDirectory(
            prefix="telegram-game-llama-"
        )
        socket_path = str(Path(self._socket_directory.name) / "llama.sock")
        self._base_url = "http://localhost:8080"
        return socket_path, 8080, socket_path

    def __enter__(self) -> LlamaServerClient:
        if not self._model_path.is_file():
            raise ModelLoadError(
                f"Файл модели не найден: {self._model_path}\n"
                "Скачайте совместимую GGUF-модель и укажите её через "
                "--model или переменную LOCAL_LLM_MODEL."
            )

        executable = self._find_server_executable()
        if executable is None:
            install_command = (
                "powershell -ExecutionPolicy Bypass -File "
                ".\\scripts\\install-llama-server.ps1"
                if IS_WINDOWS
                else "bash scripts/install-llama-server.sh"
            )
            raise ModelLoadError(
                f"Не найден llama-server. Установите его командой "
                f"`{install_command}`; в Replit проверьте пакет `llama-cpp`. "
                "Также можно задать "
                "LLAMA_SERVER_BIN с полным путём к исполняемому файлу."
            )

        host, port, unix_socket_path = self._configure_transport()
        self._logs = tempfile.TemporaryFile(mode="w+t", encoding="utf-8")

        command = [
            executable,
            "--model",
            str(self._model_path),
            "--host",
            host,
            "--port",
            str(port),
            "--ctx-size",
            str(self._context_size),
            "--threads",
            str(self._threads),
            "--n-gpu-layers",
            str(self._gpu_layers),
            "--no-webui",
            "--jinja",
        ]
        try:
            self._process = subprocess.Popen(
                command,
                stdin=subprocess.DEVNULL,
                stdout=self._logs,
                stderr=self._logs,
                text=True,
            )
            client = LlamaServerClient(
                self._base_url,
                unix_socket_path=unix_socket_path,
            )
            self._wait_until_ready(client)
        except BaseException as error:
            self.__exit__(None, None, None)
            if isinstance(error, OSError):
                raise ModelLoadError(
                    f"Не удалось запустить llama-server: {error}"
                ) from error
            raise
        return client

    def _find_server_executable(self) -> str | None:
        configured = os.environ.get("LLAMA_SERVER_BIN", "").strip()
        if configured:
            configured_path = Path(configured).expanduser()
            if configured_path.is_file() and os.access(configured_path, os.X_OK):
                return str(configured_path)

        project_root = Path(__file__).resolve().parent
        windows_server = project_root / "bin" / "llama-server.exe"
        if (
            IS_WINDOWS
            and windows_server.is_file()
            and os.access(windows_server, os.X_OK)
        ):
            return str(windows_server)

        executable = shutil.which("llama-server")
        if executable is not None:
            return executable

        candidates = (
            project_root / "bin" / "llama-server",
            Path("/usr/local/bin/llama-server"),
            Path("/run/current-system/sw/bin/llama-server"),
        )
        for candidate in candidates:
            if candidate.is_file() and os.access(candidate, os.X_OK):
                return str(candidate)
        return None

    def _wait_until_ready(self, client: LlamaServerClient) -> None:
        deadline = time.monotonic() + self._startup_timeout
        health_url = f"{self._base_url}/health"

        while time.monotonic() < deadline:
            if self._process is not None and self._process.poll() is not None:
                raise ModelLoadError(self._startup_error())
            try:
                with client.open_url(health_url, timeout=0.5) as response:
                    if response.status == 200:
                        return
            except (urllib.error.URLError, TimeoutError, OSError):
                pass
            time.sleep(0.25)

        raise ModelLoadError(
            "Модель не загрузилась за отведённое время. "
            "Попробуйте меньшую GGUF-модель или уменьшите --context-size.\n"
            + self._read_logs()
        )

    def _read_logs(self) -> str:
        if self._logs is None:
            return ""
        self._logs.flush()
        self._logs.seek(0)
        return self._logs.read()[-4000:].strip()

    def _startup_error(self) -> str:
        details = self._read_logs()
        return_code = self._process.poll() if self._process is not None else None
        if return_code is not None and return_code < 0:
            try:
                reason = f"сигнал {signal.Signals(-return_code).name}"
            except ValueError:
                reason = f"код завершения {return_code}"
            status = f" (причина: {reason})"
        elif return_code is not None:
            status = f" (код завершения: {return_code})"
        else:
            status = ""
        return (
            f"llama-server завершился во время загрузки модели{status}."
            + (f"\n{details}" if details else "")
        )

    def __exit__(self, exc_type, exc_value, traceback) -> None:
        if self._process is not None and self._process.poll() is None:
            self._process.terminate()
            try:
                self._process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                self._process.kill()
                self._process.wait()
        if self._logs is not None:
            self._logs.close()
            self._logs = None
        if self._socket_directory is not None:
            self._socket_directory.cleanup()
            self._socket_directory = None


class OfflineAssistant:
    """Keeps a conversation in memory and streams responses from a local model."""

    def __init__(
        self,
        model,
        *,
        system_prompt: str = DEFAULT_SYSTEM_PROMPT,
        max_tokens: int = 512,
        temperature: float = DEFAULT_TEMPERATURE,
        history: list[dict[str, str]] | None = None,
    ) -> None:
        self._model = model
        self._system_prompt = system_prompt
        self._max_tokens = max_tokens
        self._temperature = temperature
        self._messages: list[dict[str, str]] = []
        self.reset()
        if history:
            for message in history:
                role = message.get("role")
                content = message.get("content")
                if role in {"user", "assistant"} and isinstance(content, str):
                    self._messages.append({"role": role, "content": content})

    @property
    def messages(self) -> list[dict[str, str]]:
        """Return a copy so callers cannot accidentally alter chat history."""
        return [message.copy() for message in self._messages]

    def reset(self) -> None:
        self._messages = [
            {"role": "system", "content": self._system_prompt},
        ]

    def stream_reply(
        self,
        prompt: str,
        cancellation: GenerationCancellation | None = None,
        *,
        knowledge_base: LocalKnowledgeBase | None = None,
    ) -> Iterator[str]:
        user_text = prompt.strip()
        if not user_text:
            raise ValueError("Введите непустое сообщение.")

        request_messages = [
            *self._messages,
            {"role": "user", "content": user_text},
        ]
        model_messages = request_messages
        if knowledge_base is not None:
            retrieval = knowledge_base.retrieve(user_text, limit=5)
            if retrieval:
                context = "\n\n".join(
                    f"Источник: {item['source']}\n{item['text']}"
                    for item in retrieval
                )
                model_messages = [
                    *self._messages,
                    {
                        "role": "user",
                        "content": (
                            "Дополнительные локальные материалы. Используй их, "
                            "только если они относятся к вопросу; иначе ответь "
                            "на основе собственных знаний.\n\n"
                            f"{context}\n\nВопрос пользователя:\n{user_text}"
                        ),
                    },
                ]
        response_parts: list[str] = []
        chunks = self._model.stream_chat(
            model_messages,
            max_tokens=self._max_tokens,
            temperature=self._temperature,
            cancellation=cancellation,
        )
        try:
            for chunk in chunks:
                if cancellation is not None and cancellation.cancelled:
                    break
                response_parts.append(chunk)
                yield chunk
        finally:
            close = getattr(chunks, "close", None)
            if close is not None:
                close()

        if cancellation is not None and cancellation.cancelled:
            return
        response = "".join(response_parts)
        if not response.strip():
            raise RuntimeError("Модель вернула пустой ответ.")

        updated_messages = [
            *request_messages,
            {"role": "assistant", "content": response},
        ]
        if cancellation is None:
            self._messages = updated_messages
        elif not cancellation.complete(
            lambda: setattr(self, "_messages", updated_messages)
        ):
            return


def available_models() -> list[dict[str, object]]:
    try:
        paths = sorted(MODELS_ROOT.iterdir(), key=lambda item: item.name.casefold())
    except OSError:
        return []
    return [
        {"name": path.name, "bytes": path.stat().st_size}
        for path in paths
        if path.is_file() and path.suffix.casefold() == ".gguf"
    ]


class SystemResourceMonitor:
    """Samples whole-system CPU and memory usage from Linux procfs."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._previous_cpu: tuple[int, int] | None = None

    def snapshot(self) -> dict[str, int | float | None]:
        return {
            "cpu_percent": self._cpu_percent(),
            **self._memory_usage(),
        }

    def _cpu_percent(self) -> float | None:
        try:
            fields = Path("/proc/stat").read_text().splitlines()[0].split()[1:]
            ticks = [int(value) for value in fields]
        except (IndexError, OSError, ValueError):
            return None
        total = sum(ticks)
        idle = ticks[3] + (ticks[4] if len(ticks) > 4 else 0)
        with self._lock:
            previous = self._previous_cpu
            self._previous_cpu = (total, idle)
        if previous is None:
            return 0.0
        total_delta = total - previous[0]
        if total_delta <= 0:
            return 0.0
        idle_delta = idle - previous[1]
        return round(max(0.0, min(100.0, 100 * (1 - idle_delta / total_delta))), 1)

    @staticmethod
    def _memory_usage() -> dict[str, int | float | None]:
        try:
            values = {}
            for line in Path("/proc/meminfo").read_text().splitlines():
                key, value = line.split(":", 1)
                values[key] = int(value.strip().split()[0])
            total_kb = values["MemTotal"]
            available_kb = values["MemAvailable"]
        except (KeyError, OSError, ValueError, IndexError):
            return {
                "memory_percent": None,
                "memory_used_mb": None,
                "memory_total_mb": None,
            }
        used_kb = total_kb - available_kb
        return {
            "memory_percent": round(100 * used_kb / total_kb, 1) if total_kb else 0.0,
            "memory_used_mb": round(used_kb / 1024),
            "memory_total_mb": round(total_kb / 1024),
        }


SYSTEM_RESOURCE_MONITOR = SystemResourceMonitor()


class WebAssistantRuntime:
    """Loads the local model in the background for the browser application."""

    def __init__(
        self,
        model_path: Path,
        *,
        context_size: int,
        threads: int,
        gpu_layers: int,
        max_tokens: int,
        temperature: float,
        system_prompt: str,
    ) -> None:
        self._model_path = model_path
        self._context_size = context_size
        self._threads = threads
        self._gpu_layers = gpu_layers
        self._max_tokens = max_tokens
        self._temperature = temperature
        self._system_prompt = system_prompt
        self._lock = threading.Lock()
        self._generation_lock = threading.Lock()
        self._stop_event = threading.Event()
        self._assistant: OfflineAssistant | None = None
        self._state = "loading"
        self._error = ""
        self._generating = False
        self._active_cancellation: GenerationCancellation | None = None
        self._generation_finished = threading.Event()
        self._generation_finished.set()
        self._thread: threading.Thread | None = None
        self._model = None
        self._reload_event = threading.Event()
        self._wake_event = threading.Event()
        self._turn_results: dict[str, dict[str, object]] = {}

    def start(self) -> None:
        self._thread = threading.Thread(
            target=self._load_model,
            name="local-model-loader",
            daemon=True,
        )
        self._thread.start()

    def _load_model(self) -> None:
        while not self._stop_event.is_set():
            with self._lock:
                model_path = self._model_path
            server = LocalModelServer(
                model_path,
                context_size=self._context_size,
                threads=self._threads,
                gpu_layers=self._gpu_layers,
            )
            try:
                model = server.__enter__()
            except Exception as error:
                with self._lock:
                    self._state = "error"
                    self._error = str(error)
                if not self._wait_for_reload():
                    return
                continue

            with self._lock:
                should_stop = self._stop_event.is_set()
                if not should_stop:
                    self._model = model
                    self._assistant = OfflineAssistant(
                        model,
                        system_prompt=self._system_prompt,
                        max_tokens=self._max_tokens,
                        temperature=self._temperature,
                    )
                    self._state = "ready"
                    self._error = ""
            if should_stop:
                server.__exit__(None, None, None)
                return

            should_reload = self._wait_for_reload()
            with self._lock:
                self._model = None
                self._assistant = None
            server.__exit__(None, None, None)
            if not should_reload:
                return

    def _wait_for_reload(self) -> bool:
        self._wake_event.wait()
        self._wake_event.clear()
        if self._stop_event.is_set():
            return False
        should_reload = self._reload_event.is_set()
        self._reload_event.clear()
        return should_reload

    def select_model(self, model_path: Path) -> str | None:
        model_path = model_path.expanduser().resolve()
        if model_path.suffix.casefold() != ".gguf" or not model_path.is_file():
            return "Файл GGUF-модели не найден."
        with self._lock:
            if self._generating:
                return "Дождитесь завершения текущего ответа перед переключением."
            if self._state == "loading":
                return "Дождитесь завершения загрузки модели."
            if model_path == self._model_path.resolve():
                return None
            self._model_path = model_path
            self._state = "loading"
            self._error = ""
            self._reload_event.set()
            self._wake_event.set()
        return None

    def stop(self) -> None:
        self._stop_event.set()
        self._wake_event.set()
        if self._thread is not None:
            self._thread.join(timeout=310)

    def status(self) -> dict[str, object]:
        with self._lock:
            status = {
                "status": self._state,
                "error": self._error,
                "generating": self._generating,
                "model": self._model_path.name,
                "max_tokens": self._max_tokens,
            }
        status["models"] = available_models()
        status["resources"] = SYSTEM_RESOURCE_MONITOR.snapshot()
        return status

    def messages(self) -> list[dict[str, str]]:
        with self._lock:
            assistant = self._assistant
            if assistant is None:
                return []
            return [
                message
                for message in assistant.messages
                if message["role"] != "system"
            ]

    def begin_generation(
        self,
        history: list[dict[str, str]] | None = None,
        *,
        deep_thinking: bool = False,
        show_reasoning_summary: bool = False,
        turn_id: str | None = None,
    ) -> OfflineAssistant | None:
        with self._lock:
            if self._state != "ready" or self._assistant is None:
                return None
            if not self._generation_lock.acquire(blocking=False):
                return None
            self._generation_finished.clear()
            self._generating = True
            self._active_cancellation = GenerationCancellation()
            if turn_id is not None:
                self._turn_results[turn_id] = {
                    "status": "generating",
                    "answer": "",
                    "error": "",
                }
            model = self._assistant._model
            system_prompt = self._system_prompt
            if deep_thinking:
                system_prompt = f"{system_prompt}\n\n{DEEP_THINKING_INSTRUCTIONS}"
                if show_reasoning_summary:
                    system_prompt = f"{system_prompt}\n\n{REASONING_SUMMARY_INSTRUCTIONS}"
            return OfflineAssistant(
                model,
                system_prompt=system_prompt,
                max_tokens=self._max_tokens,
                temperature=self._temperature,
                history=history,
            )

    def finish_turn(
        self,
        turn_id: str,
        *,
        status: str,
        answer: str,
        error: str = "",
        elapsed_ms: int = 0,
    ) -> None:
        with self._lock:
            self._turn_results[turn_id] = {
                "status": status,
                "answer": answer,
                "error": error,
                "elapsed_ms": elapsed_ms,
            }
            while len(self._turn_results) > 64:
                self._turn_results.pop(next(iter(self._turn_results)))

    def turn_result(self, turn_id: str) -> dict[str, object] | None:
        with self._lock:
            result = self._turn_results.get(turn_id)
            return dict(result) if result is not None else None

    def generation_cancellation(self) -> GenerationCancellation | None:
        with self._lock:
            return self._active_cancellation

    def cancel_generation(self) -> bool | None:
        with self._lock:
            cancellation = self._active_cancellation
        if cancellation is None or not cancellation.cancel():
            return False
        if not self._generation_finished.wait(timeout=5):
            return None
        return True

    def end_generation(self) -> None:
        with self._lock:
            self._generating = False
            self._active_cancellation = None
        self._generation_lock.release()
        self._generation_finished.set()

    def clear_history(self) -> bool:
        if not self._generation_lock.acquire(blocking=False):
            return False
        try:
            with self._lock:
                if self._state != "ready" or self._assistant is None:
                    return False
                self._assistant.reset()
                return True
        finally:
            self._generation_lock.release()


MAX_MESSAGE_LENGTH = 20_000
SSE_HEARTBEAT_INTERVAL = 10.0
WEB_ROOT = Path(__file__).resolve().parent / "web"
KNOWLEDGE_ROOT = Path(__file__).resolve().parent / "knowledge"
KNOWLEDGE_BASE = LocalKnowledgeBase(KNOWLEDGE_ROOT)


def make_web_handler(runtime: WebAssistantRuntime) -> type[BaseHTTPRequestHandler]:
    class WebHandler(BaseHTTPRequestHandler):
        server_version = "LocalAssistant"

        def _send_bytes(
            self,
            status: int,
            body: bytes,
            content_type: str,
        ) -> None:
            self.send_response(status)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Referrer-Policy", "no-referrer")
            self.end_headers()
            self.wfile.write(body)

        def _send_json(self, status: int, payload: dict[str, object]) -> None:
            self._send_bytes(
                status,
                json.dumps(payload, ensure_ascii=False).encode("utf-8"),
                "application/json; charset=utf-8",
            )

        def _read_json(self) -> dict[str, object] | None:
            try:
                length = int(self.headers.get("Content-Length", "0"))
            except ValueError:
                self._send_json(400, {"error": "Некорректный размер запроса."})
                return None
            if length < 1 or length > 64_000:
                self._send_json(400, {"error": "Размер запроса должен быть до 64 КБ."})
                return None
            try:
                payload = json.loads(self.rfile.read(length))
            except (json.JSONDecodeError, UnicodeDecodeError):
                self._send_json(400, {"error": "Ожидался корректный JSON."})
                return None
            if not isinstance(payload, dict):
                self._send_json(400, {"error": "Ожидался JSON-объект."})
                return None
            return payload

        def do_GET(self) -> None:
            if self.path == "/api/knowledge":
                self._send_json(200, {"documents": KNOWLEDGE_BASE.documents()})
                return
            if self.path.startswith("/api/turn/"):
                turn_id = self.path.removeprefix("/api/turn/")
                if not turn_id or "/" in turn_id:
                    self._send_json(400, {"error": "Некорректный turn_id."})
                    return
                result = runtime.turn_result(turn_id)
                if result is None:
                    self._send_json(404, {"error": "Результат turn_id не найден."})
                    return
                self._send_json(200, result)
                return
            if self.path == "/api/status":
                self._send_json(200, runtime.status())
                return
            if self.path == "/api/history":
                self._send_json(200, {"messages": runtime.messages()})
                return

            assets: dict[str, tuple[str, str]] = {
                "/": ("index.html", "text/html; charset=utf-8"),
                "/app.css": ("app.css", "text/css; charset=utf-8"),
                "/app.js": ("app.js", "text/javascript; charset=utf-8"),
                "/favicon.svg": ("favicon.svg", "image/svg+xml"),
            }
            asset = assets.get(self.path)
            if asset is None:
                self._send_json(404, {"error": "Страница не найдена."})
                return
            filename, content_type = asset
            try:
                body = (WEB_ROOT / filename).read_bytes()
            except OSError:
                self._send_json(500, {"error": "Не удалось загрузить интерфейс."})
                return
            self._send_bytes(200, body, content_type)

        def do_POST(self) -> None:
            if self.path == "/api/model":
                payload = self._read_json()
                if payload is None:
                    return
                name = payload.get("name")
                available_names = {
                    model["name"] for model in available_models()
                }
                if not isinstance(name, str) or name not in available_names:
                    self._send_json(404, {"error": "Модель не найдена в папке models/."})
                    return
                error = runtime.select_model(MODELS_ROOT / name)
                if error:
                    self._send_json(409, {"error": error})
                    return
                self._send_json(200, {"ok": True, "model": name})
                return

            if self.path == "/api/knowledge/read":
                payload = self._read_json()
                if payload is None:
                    return
                name = payload.get("name")
                if not isinstance(name, str):
                    self._send_json(400, {"error": "Укажите имя документа."})
                    return
                try:
                    content = KNOWLEDGE_BASE.read_text(name)
                except ValueError as error:
                    self._send_json(400, {"error": str(error)})
                    return
                except FileNotFoundError as error:
                    self._send_json(404, {"error": str(error)})
                    return
                self._send_json(
                    200,
                    {
                        "name": name,
                        "content": content,
                        "bytes": len(content.encode("utf-8")),
                        "characters": len(content),
                    },
                )
                return

            if self.path == "/api/knowledge":
                payload = self._read_json()
                if payload is None:
                    return
                name = payload.get("name")
                content = payload.get("content")
                if not isinstance(name, str) or not isinstance(content, str):
                    self._send_json(400, {"error": "Нужны имя документа и текст."})
                    return
                previous_name = payload.get("previous_name")
                if previous_name is not None and not isinstance(previous_name, str):
                    self._send_json(400, {"error": "Некорректное исходное имя."})
                    return
                try:
                    saved_name = KNOWLEDGE_BASE.save_text(
                        name,
                        content,
                        previous_name=previous_name,
                    )
                except ValueError as error:
                    self._send_json(400, {"error": str(error)})
                    return
                except FileNotFoundError as error:
                    self._send_json(404, {"error": str(error)})
                    return
                self._send_json(
                    200,
                    {
                        "name": saved_name,
                        "bytes": len(content.encode("utf-8")),
                        "characters": len(content),
                    },
                )
                return

            if self.path == "/api/knowledge/delete":
                payload = self._read_json()
                if payload is None:
                    return
                name = payload.get("name")
                deleted = KNOWLEDGE_BASE.delete(name) if isinstance(name, str) else False
                self._send_json(200, {"deleted": deleted})
                return
            if self.path == "/api/stop":
                stopped = runtime.cancel_generation()
                if stopped is None:
                    self._send_json(
                        504,
                        {"error": "Модель не освободила ответ за отведённое время."},
                    )
                    return
                if not stopped:
                    self._send_json(
                        409,
                        {"error": "Нет активного ответа для остановки."},
                    )
                    return
                self._send_json(200, {"ok": True})
                return

            if self.path == "/api/clear":
                state = runtime.status()
                if state["status"] != "ready":
                    self._send_json(
                        503,
                        {"error": state["error"] or "Модель ещё загружается."},
                    )
                    return
                if not runtime.clear_history():
                    self._send_json(
                        409,
                        {"error": "Дождитесь завершения текущего ответа."},
                    )
                    return
                self._send_json(200, {"ok": True})
                return

            if self.path != "/api/chat":
                self._send_json(404, {"error": "Маршрут не найден."})
                return

            payload = self._read_json()
            if payload is None:
                return
            prompt = payload.get("message")
            history = payload.get("history")
            deep_thinking = payload.get("deep_thinking", False)
            show_reasoning_summary = payload.get("show_reasoning_summary", False)
            requested_turn_id = payload.get("turn_id")
            if requested_turn_id is None:
                turn_id = str(uuid.uuid4())
            elif (
                isinstance(requested_turn_id, str)
                and requested_turn_id
                and len(requested_turn_id) <= 120
                and "/" not in requested_turn_id
            ):
                turn_id = requested_turn_id
            else:
                self._send_json(400, {"error": "Некорректный turn_id."})
                return
            if history is not None and not isinstance(history, list):
                self._send_json(400, {"error": "Некорректная история диалога."})
                return
            if not isinstance(deep_thinking, bool) or not isinstance(show_reasoning_summary, bool):
                self._send_json(400, {"error": "Некорректные настройки режима ответа."})
                return
            if not isinstance(prompt, str) or not prompt.strip():
                self._send_json(400, {"error": "Введите непустое сообщение."})
                return
            if len(prompt) > MAX_MESSAGE_LENGTH:
                self._send_json(400, {"error": "Сообщение слишком длинное."})
                return

            state = runtime.status()
            if state["status"] != "ready":
                self._send_json(
                    503,
                    {
                        "error": state["error"]
                        or "Модель ещё загружается. Попробуйте через минуту."
                    },
                )
                return
            assistant = runtime.begin_generation(
                history if isinstance(history, list) else None,
                deep_thinking=deep_thinking,
                show_reasoning_summary=show_reasoning_summary,
                turn_id=turn_id,
            )
            if assistant is None:
                self._send_json(
                    409,
                    {"error": "Дождитесь завершения текущего ответа."},
                )
                return
            cancellation = runtime.generation_cancellation()
            track_id = str(uuid.uuid4())
            request_started = time.monotonic()
            request_time = datetime.now().astimezone().isoformat(timespec="milliseconds")
            print(
                f"[chat] track_id={track_id} event=request_received at={request_time}",
                file=sys.stderr,
                flush=True,
            )
            reply = None
            response_status = "error"
            answer_parts: list[str] = []
            connection_broken = threading.Event()
            heartbeat_stop = threading.Event()
            stream_write_lock = threading.Lock()
            heartbeat_thread = None

            def write_stream_chunk(chunk: bytes) -> bool:
                if connection_broken.is_set():
                    return False
                try:
                    with stream_write_lock:
                        if connection_broken.is_set():
                            return False
                        self.wfile.write(chunk)
                        self.wfile.flush()
                    return True
                except OSError:
                    connection_broken.set()
                    return False

            def send_heartbeats() -> None:
                while not heartbeat_stop.wait(SSE_HEARTBEAT_INTERVAL):
                    if not write_stream_chunk(b": keep-alive\n\n"):
                        return

            try:
                self.send_response(200)
                self.send_header("Content-Type", "text/event-stream; charset=utf-8")
                self.send_header("Cache-Control", "no-cache, no-transform")
                self.send_header("X-Accel-Buffering", "no")
                self.send_header("X-Content-Type-Options", "nosniff")
                self.send_header("Connection", "close")
                self.end_headers()
                heartbeat_thread = threading.Thread(
                    target=send_heartbeats,
                    name="chat-sse-heartbeat",
                    daemon=True,
                )
                heartbeat_thread.start()
                reply = assistant.stream_reply(
                    prompt,
                    cancellation=cancellation,
                    knowledge_base=KNOWLEDGE_BASE,
                )
                for text in reply:
                    answer_parts.append(text)
                    if connection_broken.is_set():
                        continue
                    event = json.dumps(
                        {"type": "token", "text": text},
                        ensure_ascii=False,
                    )
                    write_stream_chunk(f"data: {event}\n\n".encode("utf-8"))
                if cancellation is None or not cancellation.cancelled:
                    elapsed_ms = round((time.monotonic() - request_started) * 1000)
                    runtime.finish_turn(
                        turn_id,
                        status="completed",
                        answer="".join(answer_parts),
                        elapsed_ms=elapsed_ms,
                    )
                    if connection_broken.is_set():
                        response_status = "completed_disconnected"
                    else:
                        response_status = (
                            "completed"
                            if write_stream_chunk(b'data: {"type":"done"}\n\n')
                            else "completed_disconnected"
                        )
                else:
                    response_status = "cancelled"
                    runtime.finish_turn(
                        turn_id,
                        status="cancelled",
                        answer="".join(answer_parts),
                        elapsed_ms=round((time.monotonic() - request_started) * 1000),
                    )
            except (BrokenPipeError, ConnectionResetError):
                connection_broken.set()
                response_status = (
                    "cancelled"
                    if cancellation is not None and cancellation.cancelled
                    else "disconnected"
                )
                runtime.finish_turn(
                    turn_id,
                    status=response_status,
                    answer="".join(answer_parts),
                    elapsed_ms=round((time.monotonic() - request_started) * 1000),
                )
            except Exception as error:
                response_status = (
                    "cancelled"
                    if cancellation is not None and cancellation.cancelled
                    else "disconnected"
                    if connection_broken.is_set()
                    else "error"
                )
                runtime.finish_turn(
                    turn_id,
                    status=response_status,
                    answer="".join(answer_parts),
                    error=str(error),
                    elapsed_ms=round((time.monotonic() - request_started) * 1000),
                )
                if response_status == "error":
                    event = json.dumps(
                        {"type": "error", "error": str(error)},
                        ensure_ascii=False,
                    )
                    write_stream_chunk(f"data: {event}\n\n".encode("utf-8"))
            finally:
                heartbeat_stop.set()
                if heartbeat_thread is not None:
                    heartbeat_thread.join(timeout=1)
                try:
                    close = getattr(reply, "close", None)
                    if close is not None:
                        close()
                finally:
                    response_time = datetime.now().astimezone().isoformat(
                        timespec="milliseconds"
                    )
                    elapsed_ms = round((time.monotonic() - request_started) * 1000)
                    print(
                        f"[chat] track_id={track_id} event=assistant_finished "
                        f"status={response_status} at={response_time} "
                        f"elapsed_ms={elapsed_ms}",
                        file=sys.stderr,
                        flush=True,
                    )
                    runtime.end_generation()

        def log_message(self, format_string: str, *args: object) -> None:
            print(f"[web] {format_string % args}", file=sys.stderr)

    return WebHandler


def run_web_server(args: argparse.Namespace) -> int:
    with WebInstanceLock():
        runtime = WebAssistantRuntime(
            Path(args.model).expanduser(),
            context_size=args.context_size,
            threads=args.threads,
            gpu_layers=args.gpu_layers,
            max_tokens=args.max_tokens,
            temperature=args.temperature,
            system_prompt=args.system_prompt,
        )
        httpd = ThreadingHTTPServer(
            (args.web_host, args.web_port),
            make_web_handler(runtime),
        )
        httpd.daemon_threads = True
        previous_sigterm = signal.signal(signal.SIGTERM, _shutdown_on_signal)
        try:
            runtime.start()
            print(
                f"Веб-чат доступен на http://{args.web_host}:{args.web_port}; "
                "локальная модель загружается в фоне."
            )
            httpd.serve_forever()
        except KeyboardInterrupt:
            print("\nЗавершение веб-чата.")
        finally:
            signal.signal(signal.SIGTERM, previous_sigterm)
            httpd.server_close()
            runtime.stop()
    return 0


def _shutdown_on_signal(signum, frame) -> None:
    raise KeyboardInterrupt


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Офлайн-ассистент на локальной GGUF-модели."
    )
    parser.add_argument(
        "--model",
        default=os.environ.get("LOCAL_LLM_MODEL")
        or "models/qwen2.5-7b-instruct-q3_k_m.gguf",
        help=(
            "Путь к GGUF-файлу "
            "(по умолчанию: LOCAL_LLM_MODEL или модель Qwen в models/)."
        ),
    )
    parser.add_argument(
        "--context-size",
        type=int,
        default=8192,
        help="Размер контекста модели (по умолчанию: 8192).",
    )
    parser.add_argument(
        "--max-tokens",
        type=int,
        default=256,
        help="Максимум токенов в ответе (по умолчанию: 256).",
    )
    parser.add_argument(
        "--threads",
        type=int,
        default=max(1, min(os.cpu_count() or 1, 8)),
        help="Число потоков CPU.",
    )
    parser.add_argument(
        "--gpu-layers",
        type=int,
        default=0,
        help="Слои на GPU: 0 — только CPU, -1 — все доступные.",
    )
    parser.add_argument(
        "--temperature",
        type=float,
        default=DEFAULT_TEMPERATURE,
        help=(
            "Температура генерации от 0 до 2 "
            f"(по умолчанию: {DEFAULT_TEMPERATURE})."
        ),
    )
    parser.add_argument(
        "--system-prompt",
        default=DEFAULT_SYSTEM_PROMPT,
        help="Инструкция для ассистента.",
    )
    parser.add_argument(
        "--web",
        action="store_true",
        help="Запустить браузерный чат (режим по умолчанию).",
    )
    parser.add_argument(
        "--terminal",
        action="store_true",
        help="Запустить терминальный чат вместо браузерного.",
    )
    parser.add_argument(
        "--web-host",
        default="0.0.0.0",
        help="Адрес веб-сервера (по умолчанию: 0.0.0.0).",
    )
    parser.add_argument(
        "--web-port",
        type=int,
        default=5000,
        help="Порт веб-чата (по умолчанию: 5000).",
    )
    return parser


def run_chat(assistant: OfflineAssistant) -> int:
    print("Офлайн-ассистент запущен. Команды: /help, /clear, /exit")

    while True:
        try:
            prompt = input("\nВы: ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\nДо встречи.")
            return 0

        if not prompt:
            continue

        command = prompt.casefold()
        if command in {"/exit", "/quit"}:
            print("До встречи.")
            return 0
        if command == "/help":
            print(
                "Напишите сообщение, чтобы получить ответ.\n"
                "/clear — начать новый диалог\n"
                "/exit — завершить работу"
            )
            continue
        if command == "/clear":
            assistant.reset()
            print("История диалога очищена.")
            continue

        print("Ассистент: ", end="", flush=True)
        try:
            for text in assistant.stream_reply(
                prompt,
                knowledge_base=KNOWLEDGE_BASE,
            ):
                print(text, end="", flush=True)
            print()
        except KeyboardInterrupt:
            print("\nОтвет прерван; это сообщение не добавлено в историю.")
        except Exception as error:
            print(f"\nОшибка генерации: {error}", file=sys.stderr)


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    if not args.model:
        parser.error(
            "укажите --model /путь/к/модели.gguf "
            "или задайте LOCAL_LLM_MODEL"
        )
    if args.context_size < 1 or args.max_tokens < 1 or args.threads < 1:
        parser.error("context-size, max-tokens и threads должны быть больше 0")
    if args.gpu_layers < -1:
        parser.error("gpu-layers должен быть не меньше -1")
    if not 0 <= args.temperature <= 2:
        parser.error("temperature должна быть в диапазоне от 0 до 2")
    if not 1 <= args.web_port <= 65535:
        parser.error("web-port должен быть в диапазоне от 1 до 65535")
    if args.web and args.terminal:
        parser.error("--web и --terminal нельзя использовать вместе")

    if not args.terminal:
        try:
            return run_web_server(args)
        except (OSError, RuntimeError) as error:
            print(f"Ошибка запуска веб-сервера: {error}", file=sys.stderr)
            return 2

    try:
        server = LocalModelServer(
            Path(args.model).expanduser(),
            context_size=args.context_size,
            threads=args.threads,
            gpu_layers=args.gpu_layers,
        )
        with server as model:
            assistant = OfflineAssistant(
                model,
                system_prompt=args.system_prompt,
                max_tokens=args.max_tokens,
                temperature=args.temperature,
            )
            return run_chat(assistant)
    except ModelLoadError as error:
        print(f"Ошибка запуска: {error}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
