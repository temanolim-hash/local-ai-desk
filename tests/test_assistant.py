import json
from contextlib import redirect_stderr
from io import StringIO
import socketserver
import tempfile
import threading
import time
import unittest
from pathlib import Path
from urllib.request import Request, urlopen
from unittest.mock import Mock, patch

import assistant
from rag import LocalKnowledgeBase

from assistant import (
    DEFAULT_TEMPERATURE,
    GenerationCancellation,
    LlamaServerClient,
    LocalModelServer,
    ModelLoadError,
    OfflineAssistant,
    SystemResourceMonitor,
    WebAssistantRuntime,
    WebInstanceLock,
    available_models,
    build_parser,
    make_web_handler,
)
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer


class LocalKnowledgeBaseTests(unittest.TestCase):
    def test_add_and_retrieve_relevant_text(self):
        with tempfile.TemporaryDirectory() as directory:
            knowledge = LocalKnowledgeBase(Path(directory))
            knowledge.add_text(
                "суз.md",
                "СУЗ выдает коды маркировки после подтверждения заказов.",
            )

            documents = knowledge.documents()
            results = knowledge.retrieve("Как получить коды маркировки СУЗ?")

            self.assertEqual([item["name"] for item in documents], ["суз.md"])
            self.assertTrue(results)
            self.assertIn("СУЗ", results[0]["text"])

    def test_irrelevant_documents_are_not_retrieved_from_common_word_overlap(self):
        with tempfile.TemporaryDirectory() as directory:
            knowledge = LocalKnowledgeBase(Path(directory))
            knowledge.add_text(
                "суз.md",
                "Как получить коды маркировки через СУЗ.",
            )

            self.assertEqual(
                knowledge.retrieve("Как починить велосипед?"),
                [],
            )
            self.assertEqual(knowledge.retrieve("Как дела?"), [])

    def test_save_text_adds_extension_and_preserves_it_when_renaming(self):
        with tempfile.TemporaryDirectory() as directory:
            knowledge = LocalKnowledgeBase(Path(directory))

            original_name = knowledge.save_text("Процесс", "Первый текст")
            updated_name = knowledge.save_text(
                "Обновлённый процесс",
                "Новая версия",
                previous_name=original_name,
            )

            self.assertEqual(original_name, "Процесс.md")
            self.assertEqual(updated_name, "Обновлённый процесс.md")
            self.assertFalse((Path(directory) / original_name).exists())
            self.assertEqual(knowledge.read_text(updated_name), "Новая версия")


class FakeModel:
    def __init__(self, responses=None):
        self.responses = iter(responses or [["Привет!"]])
        self.calls = []

    def stream_chat(self, messages, *, max_tokens, temperature, cancellation=None):
        kwargs = {
            "messages": messages,
            "max_tokens": max_tokens,
            "temperature": temperature,
        }
        self.calls.append(kwargs)
        for text in next(self.responses):
            yield text


class FakeHTTPResponse:
    def __init__(self, lines):
        self.lines = lines

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_value, traceback):
        return None

    def __iter__(self):
        return iter(self.lines)


class FakeWebAssistant:
    def __init__(self):
        self.conversation = []

    def stream_reply(self, prompt, cancellation=None, knowledge_base=None):
        yield "Локальный "
        yield "ответ."
        if cancellation is not None and cancellation.cancelled:
            return
        self.conversation.extend(
            [
                {"role": "user", "content": prompt},
                {"role": "assistant", "content": "Локальный ответ."},
            ]
        )

    def reset(self):
        self.conversation = []


class FakeWebRuntime:
    def __init__(self):
        self.assistant = FakeWebAssistant()
        self.generating = False
        self.cancellation = None
        self.generation_finished = threading.Event()
        self.generation_finished.set()
        self.last_deep_thinking = False
        self.last_reasoning_summary = False
        self.turn_results = {}

    def status(self):
        return {
            "status": "ready",
            "error": "",
            "generating": self.generating,
        }

    def messages(self):
        return self.assistant.conversation.copy()

    def begin_generation(
        self,
        history=None,
        *,
        deep_thinking=False,
        show_reasoning_summary=False,
        turn_id=None,
    ):
        if self.generating:
            return None
        self.last_deep_thinking = deep_thinking
        self.last_reasoning_summary = show_reasoning_summary
        self.generating = True
        self.generation_finished.clear()
        self.cancellation = GenerationCancellation()
        if turn_id is not None:
            self.turn_results[turn_id] = {"status": "generating"}
        return self.assistant

    def finish_turn(self, turn_id, **result):
        self.turn_results[turn_id] = result

    def turn_result(self, turn_id):
        return self.turn_results.get(turn_id)

    def generation_cancellation(self):
        return self.cancellation

    def cancel_generation(self):
        if self.cancellation is None or not self.cancellation.cancel():
            return False
        self.generation_finished.wait(timeout=1)
        return True

    def end_generation(self):
        self.generating = False
        self.cancellation = None
        self.generation_finished.set()

    def clear_history(self):
        if self.generating:
            return False
        self.assistant.reset()
        return True


class OfflineAssistantTests(unittest.TestCase):
    def test_default_generation_settings_prioritize_fluent_replies(self):
        args = build_parser().parse_args([])

        self.assertEqual(args.temperature, DEFAULT_TEMPERATURE)
        self.assertEqual(args.context_size, 8192)
        self.assertEqual(args.model, "models/qwen2.5-7b-instruct-q3_k_m.gguf")
        self.assertFalse(args.terminal)
        self.assertIn("старший бизнес-аналитик", args.system_prompt)
        self.assertIn("Честный ЗНАК", args.system_prompt)
        self.assertIn("Anti-Hallucination", args.system_prompt)
        self.assertIn("коротко и дружелюбно", args.system_prompt)

    def test_web_instance_lock_closes_file_if_replacement_fails(self):
        lock = WebInstanceLock()
        with tempfile.TemporaryDirectory() as directory:
            lock._path = Path(directory) / "web.lock"
            with (
                patch.object(lock, "_try_lock", return_value=False),
                patch.object(
                    lock,
                    "_replace_existing_instance",
                    side_effect=RuntimeError("не удалось заменить старый процесс"),
                ),
            ):
                with self.assertRaises(RuntimeError):
                    lock.__enter__()

        self.assertIsNone(lock._file)

    def test_windows_instance_lock_uses_nonblocking_byte_lock(self):
        lock = WebInstanceLock()
        with tempfile.TemporaryDirectory() as directory:
            lock._file = open(Path(directory) / "web.lock", "w+")
            msvcrt = Mock()
            msvcrt.LK_NBLCK = 1
            try:
                with (
                    patch("assistant.IS_WINDOWS", True),
                    patch.dict(assistant.__dict__, {"msvcrt": msvcrt}),
                ):
                    self.assertTrue(lock._try_lock())
                msvcrt.locking.assert_called_once_with(
                    lock._file.fileno(),
                    msvcrt.LK_NBLCK,
                    1,
                )
            finally:
                lock._file.close()

    def test_windows_model_server_uses_loopback_tcp_transport(self):
        server = LocalModelServer(
            Path("model.gguf"),
            context_size=1024,
            threads=1,
            gpu_layers=-1,
        )
        with patch("assistant.IS_WINDOWS", True):
            host, port, socket_path = server._configure_transport()

        self.assertEqual(host, "127.0.0.1")
        self.assertGreater(port, 0)
        self.assertIsNone(socket_path)
        self.assertEqual(server._base_url, f"http://127.0.0.1:{port}")

    def test_streams_response_and_keeps_history(self):
        model = FakeModel([["Добрый ", "день!"]])
        assistant = OfflineAssistant(model)

        self.assertEqual(
            "".join(assistant.stream_reply("  Привет  ")),
            "Добрый день!",
        )
        self.assertEqual(
            [message["role"] for message in assistant.messages],
            ["system", "user", "assistant"],
        )
        self.assertEqual(assistant.messages[1]["content"], "Привет")

    def test_relevant_knowledge_is_optional_context_not_chat_history(self):
        with tempfile.TemporaryDirectory() as directory:
            knowledge = LocalKnowledgeBase(Path(directory))
            knowledge.add_text(
                "суз.md",
                "СУЗ выдает коды маркировки после подтверждения заказов.",
            )
            model = FakeModel()
            assistant = OfflineAssistant(model)
            prompt = "Как в СУЗ получить коды маркировки?"

            list(assistant.stream_reply(prompt, knowledge_base=knowledge))

            model_prompt = model.calls[0]["messages"][-1]["content"]
            self.assertIn("суз.md", model_prompt)
            self.assertIn(prompt, model_prompt)
            self.assertEqual(assistant.messages[1]["content"], prompt)

    def test_irrelevant_knowledge_does_not_replace_model_prompt(self):
        with tempfile.TemporaryDirectory() as directory:
            knowledge = LocalKnowledgeBase(Path(directory))
            knowledge.add_text("суз.md", "Как получить коды маркировки через СУЗ.")
            model = FakeModel()
            assistant = OfflineAssistant(model)

            list(
                assistant.stream_reply(
                    "Как починить велосипед?",
                    knowledge_base=knowledge,
                )
            )

            self.assertEqual(
                model.calls[0]["messages"][-1]["content"],
                "Как починить велосипед?",
            )

    def test_next_request_contains_previous_turn(self):
        model = FakeModel([["Первый ответ"], ["Второй ответ"]])
        assistant = OfflineAssistant(model)

        list(assistant.stream_reply("Первый вопрос"))
        list(assistant.stream_reply("Второй вопрос"))

        second_request = model.calls[1]["messages"]
        self.assertEqual(second_request[-2]["content"], "Первый ответ")
        self.assertEqual(second_request[-1]["content"], "Второй вопрос")

    def test_reset_keeps_only_system_prompt(self):
        assistant = OfflineAssistant(FakeModel())
        list(assistant.stream_reply("Вопрос"))

        assistant.reset()

        self.assertEqual(len(assistant.messages), 1)
        self.assertEqual(assistant.messages[0]["role"], "system")

    def test_empty_prompt_is_rejected(self):
        assistant = OfflineAssistant(FakeModel())

        with self.assertRaises(ValueError):
            list(assistant.stream_reply("  "))

        self.assertEqual(len(assistant.messages), 1)

    def test_empty_response_does_not_commit_turn(self):
        assistant = OfflineAssistant(FakeModel([[]]))

        with self.assertRaisesRegex(RuntimeError, "пустой ответ"):
            list(assistant.stream_reply("Вопрос"))

        self.assertEqual(len(assistant.messages), 1)

    def test_cancelled_response_does_not_commit_turn(self):
        assistant = OfflineAssistant(FakeModel([["Часть ответа", "Остаток"]]))
        cancellation = GenerationCancellation()
        reply = assistant.stream_reply("Вопрос", cancellation)

        self.assertEqual(next(reply), "Часть ответа")
        self.assertTrue(cancellation.cancel())
        self.assertEqual(list(reply), [])
        self.assertEqual(
            [message["role"] for message in assistant.messages],
            ["system"],
        )

    def test_missing_model_file_has_actionable_error(self):
        with self.assertRaisesRegex(ModelLoadError, "Файл модели не найден"):
            LocalModelServer(
                Path("missing-model.gguf"),
                context_size=1024,
                threads=1,
                gpu_layers=0,
            ).__enter__()

    def test_server_startup_error_includes_exit_signal_and_logs(self):
        class ExitedProcess:
            def poll(self):
                return -4

        server = LocalModelServer(
            Path("model.gguf"),
            context_size=1024,
            threads=1,
            gpu_layers=0,
        )
        server._process = ExitedProcess()
        server._logs = tempfile.TemporaryFile(mode="w+t", encoding="utf-8")
        server._logs.write("backend failed to initialize")
        try:
            message = server._startup_error()
        finally:
            server._logs.close()

        self.assertIn("SIGILL", message)
        self.assertIn("backend failed to initialize", message)

    def test_server_executable_can_be_configured_by_environment(self):
        with tempfile.NamedTemporaryFile() as executable:
            Path(executable.name).chmod(0o755)
            with patch.dict(
                "assistant.os.environ",
                {"LLAMA_SERVER_BIN": executable.name},
            ):
                server = LocalModelServer(
                    Path("missing-model.gguf"),
                    context_size=1024,
                    threads=1,
                    gpu_layers=0,
                )
                self.assertEqual(
                    server._find_server_executable(),
                    executable.name,
                )

    def test_windows_prefers_project_vulkan_server_over_path(self):
        with tempfile.TemporaryDirectory() as directory:
            project = Path(directory)
            executable = project / "bin" / "llama-server.exe"
            executable.parent.mkdir()
            executable.touch()
            executable.chmod(0o755)
            server = LocalModelServer(
                Path("missing-model.gguf"),
                context_size=1024,
                threads=1,
                gpu_layers=-1,
            )
            with (
                patch("assistant.IS_WINDOWS", True),
                patch("assistant.__file__", str(project / "assistant.py")),
                patch("assistant.shutil.which", return_value="global-llama-server"),
            ):
                self.assertEqual(
                    server._find_server_executable(),
                    str(executable),
                )

    def test_missing_server_error_explains_how_to_install_it(self):
        with tempfile.NamedTemporaryFile() as model:
            server = LocalModelServer(
                Path(model.name),
                context_size=1024,
                threads=1,
                gpu_layers=0,
            )
            with patch.object(server, "_find_server_executable", return_value=None):
                with self.assertRaisesRegex(
                    ModelLoadError,
                    r"scripts/install-llama-server\.(ps1|sh)",
                ):
                    server.__enter__()

    def test_local_server_client_parses_stream(self):
        response = FakeHTTPResponse(
            [
                'data: {"choices":[{"delta":{"content":"Ответ"}}]}\n'.encode(),
                b"data: [DONE]\n",
            ]
        )
        client = LlamaServerClient("http://127.0.0.1:1234")
        messages = [{"role": "user", "content": "Привет"}]

        with patch(
            "assistant.urllib.request.urlopen", return_value=response
        ) as open_url:
            self.assertEqual(
                list(
                    client.stream_chat(
                        messages,
                        max_tokens=50,
                        temperature=0.2,
                    )
                ),
                ["Ответ"],
            )

        request = open_url.call_args.args[0]
        self.assertEqual(
            request.full_url,
            "http://127.0.0.1:1234/v1/chat/completions",
        )
        self.assertEqual(json.loads(request.data)["messages"], messages)
        self.assertTrue(json.loads(request.data)["stream"])

    def test_local_server_client_streams_over_unix_socket(self):
        class UnixStreamingHandler(BaseHTTPRequestHandler):
            def do_POST(self):
                self.send_response(200)
                self.send_header("Content-Type", "text/event-stream")
                self.end_headers()
                self.wfile.write(
                    'data: {"choices":[{"delta":{"content":"Локальный"}}]}\n\n'
                    'data: [DONE]\n\n'.encode("utf-8")
                )

            def log_message(self, format_string, *args):
                pass

        with tempfile.TemporaryDirectory() as directory:
            socket_path = str(Path(directory) / "llama.sock")
            server = socketserver.ThreadingUnixStreamServer(
                socket_path,
                UnixStreamingHandler,
            )
            server.daemon_threads = True
            server_thread = threading.Thread(target=server.serve_forever)
            server_thread.start()
            try:
                client = LlamaServerClient(
                    "http://localhost:8080",
                    unix_socket_path=socket_path,
                )
                self.assertEqual(
                    list(
                        client.stream_chat(
                            [{"role": "user", "content": "Привет"}],
                            max_tokens=20,
                            temperature=0.2,
                        )
                    ),
                    ["Локальный"],
                )
            finally:
                server.shutdown()
                server.server_close()
                server_thread.join()

    def test_cancel_closes_a_blocked_model_stream(self):
        response_started = threading.Event()
        release_server = threading.Event()

        class StreamingHandler(BaseHTTPRequestHandler):
            def do_POST(self):
                self.send_response(200)
                self.send_header("Content-Type", "text/event-stream")
                self.end_headers()
                self.wfile.write(
                    'data: {"choices":[{"delta":{"content":"Часть"}}]}\n\n'.encode(
                        "utf-8"
                    )
                )
                self.wfile.flush()
                response_started.set()
                release_server.wait(timeout=2)

            def log_message(self, format_string, *args):
                pass

        server = ThreadingHTTPServer(("127.0.0.1", 0), StreamingHandler)
        server.daemon_threads = True
        server_thread = threading.Thread(target=server.serve_forever)
        server_thread.start()
        cancellation = GenerationCancellation()
        client = LlamaServerClient(f"http://127.0.0.1:{server.server_port}")
        received = []
        errors = []
        first_chunk = threading.Event()

        def read_stream():
            try:
                for chunk in client.stream_chat(
                    [{"role": "user", "content": "Вопрос"}],
                    max_tokens=20,
                    temperature=0.2,
                    cancellation=cancellation,
                ):
                    received.append(chunk)
                    first_chunk.set()
            except Exception as error:
                errors.append(error)

        stream_thread = threading.Thread(target=read_stream)
        stream_thread.start()
        try:
            self.assertTrue(response_started.wait(timeout=1))
            self.assertTrue(first_chunk.wait(timeout=1))
            self.assertTrue(cancellation.cancel())
            stream_thread.join(timeout=1)
            self.assertFalse(stream_thread.is_alive())
            self.assertEqual(received, ["Часть"])
            self.assertEqual(errors, [])
        finally:
            release_server.set()
            server.shutdown()
            server.server_close()
            server_thread.join()


class WebAPITests(unittest.TestCase):
    def setUp(self):
        self.runtime = FakeWebRuntime()
        self.server = ThreadingHTTPServer(
            ("127.0.0.1", 0),
            make_web_handler(self.runtime),
        )
        self.thread = threading.Thread(target=self.server.serve_forever)
        self.thread.start()
        self.base_url = f"http://127.0.0.1:{self.server.server_port}"

    def tearDown(self):
        self.server.shutdown()
        self.server.server_close()
        self.thread.join()

    def test_status_history_and_clear_routes(self):
        with urlopen(f"{self.base_url}/api/status") as response:
            self.assertEqual(json.load(response)["status"], "ready")

        self.runtime.assistant.conversation = [
            {"role": "user", "content": "Привет"},
        ]
        with urlopen(f"{self.base_url}/api/history") as response:
            self.assertEqual(
                json.load(response)["messages"],
                [{"role": "user", "content": "Привет"}],
            )

        request = Request(f"{self.base_url}/api/clear", data=b"{}", method="POST")
        with urlopen(request) as response:
            self.assertTrue(json.load(response)["ok"])
        self.assertEqual(self.runtime.messages(), [])

    def test_model_api_only_accepts_catalogued_models(self):
        with tempfile.TemporaryDirectory() as directory:
            models_directory = Path(directory)
            model_path = models_directory / "candidate.gguf"
            model_path.touch()
            request = Request(
                f"{self.base_url}/api/model",
                data=json.dumps({"name": model_path.name}).encode(),
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            with (
                patch("assistant.MODELS_ROOT", models_directory),
                patch.object(self.runtime, "select_model", create=True, return_value=None) as select_model,
            ):
                with urlopen(request) as response:
                    payload = json.load(response)

            self.assertTrue(payload["ok"])
            select_model.assert_called_once_with(model_path)

    def test_knowledge_create_read_update_and_delete(self):
        with tempfile.TemporaryDirectory() as directory:
            knowledge = LocalKnowledgeBase(Path(directory))

            def post_json(path, payload):
                request = Request(
                    f"{self.base_url}{path}",
                    data=json.dumps(payload, ensure_ascii=False).encode(),
                    headers={"Content-Type": "application/json"},
                    method="POST",
                )
                with urlopen(request) as response:
                    return json.load(response)

            with patch("assistant.KNOWLEDGE_BASE", knowledge):
                created = post_json(
                    "/api/knowledge",
                    {"name": "Тестовая база", "content": "A😀"},
                )
                self.assertEqual(created["name"], "Тестовая база.md")
                self.assertEqual(created["bytes"], 5)
                self.assertEqual(created["characters"], 2)

                opened = post_json(
                    "/api/knowledge/read",
                    {"name": created["name"]},
                )
                self.assertEqual(opened["content"], "A😀")

                updated = post_json(
                    "/api/knowledge",
                    {
                        "name": "Переименованная база",
                        "previous_name": created["name"],
                        "content": "Новый текст",
                    },
                )
                self.assertEqual(updated["name"], "Переименованная база.md")
                self.assertEqual(
                    [item["name"] for item in knowledge.documents()],
                    [updated["name"]],
                )

                deleted = post_json(
                    "/api/knowledge/delete",
                    {"name": updated["name"]},
                )
                self.assertTrue(deleted["deleted"])
                self.assertEqual(knowledge.documents(), [])

    def test_chat_streams_events_and_adds_history(self):
        request = Request(
            f"{self.base_url}/api/chat",
            data=json.dumps({
                "message": "Привет",
                "deep_thinking": True,
                "show_reasoning_summary": True,
            }).encode(),
            headers={"Content-Type": "application/json"},
            method="POST",
        )

        log_output = StringIO()
        with redirect_stderr(log_output):
            with urlopen(request) as response:
                events = response.read().decode()

        self.assertIn('"type": "token", "text": "Локальный "', events)
        self.assertIn('"type": "token", "text": "ответ."', events)
        self.assertIn('"type":"done"', events)
        self.assertEqual(len(self.runtime.messages()), 2)
        self.assertFalse(self.runtime.generating)
        self.assertTrue(self.runtime.last_deep_thinking)
        self.assertTrue(self.runtime.last_reasoning_summary)

        log_lines = [line for line in log_output.getvalue().splitlines() if "[chat]" in line]
        self.assertEqual(len(log_lines), 2)
        track_ids = [line.split("track_id=", 1)[1].split()[0] for line in log_lines]
        self.assertEqual(track_ids[0], track_ids[1])
        self.assertIn("event=request_received at=", log_lines[0])
        self.assertIn("event=assistant_finished status=completed at=", log_lines[1])
        self.assertIn("elapsed_ms=", log_lines[1])
        self.assertNotIn("Привет", "\n".join(log_lines))
        self.assertNotIn("Локальный", "\n".join(log_lines))

    def test_chat_sends_heartbeat_before_first_token(self):
        generation_started = threading.Event()
        release_generation = threading.Event()
        heartbeat_received = threading.Event()
        received_lines = []
        stream_result = []
        errors = []

        class SlowFirstTokenAssistant(FakeWebAssistant):
            def stream_reply(self, prompt, cancellation=None, knowledge_base=None):
                generation_started.set()
                release_generation.wait(timeout=2)
                yield "Ответ"
                self.conversation.extend(
                    [
                        {"role": "user", "content": prompt},
                        {"role": "assistant", "content": "Ответ"},
                    ]
                )

        self.runtime.assistant = SlowFirstTokenAssistant()
        request = Request(
            f"{self.base_url}/api/chat",
            data=json.dumps({"message": "Долгий запрос"}).encode(),
            headers={"Content-Type": "application/json"},
            method="POST",
        )

        def read_response():
            try:
                with urlopen(request, timeout=2) as response:
                    received_lines.append(response.readline())
                    heartbeat_received.set()
                    stream_result.append(response.read().decode())
            except Exception as error:
                errors.append(error)

        with patch("assistant.SSE_HEARTBEAT_INTERVAL", 0.02):
            reader_thread = threading.Thread(target=read_response)
            reader_thread.start()
            try:
                self.assertTrue(generation_started.wait(timeout=1))
                self.assertTrue(heartbeat_received.wait(timeout=1))
                self.assertEqual(received_lines[0], b": keep-alive\n")
            finally:
                release_generation.set()
            reader_thread.join(timeout=2)

        self.assertFalse(reader_thread.is_alive())
        self.assertEqual(errors, [])
        self.assertIn('"type":"done"', stream_result[0])

    def test_chat_rejects_blank_messages(self):
        request = Request(
            f"{self.base_url}/api/chat",
            data=json.dumps({"message": "  "}).encode(),
            headers={"Content-Type": "application/json"},
            method="POST",
        )

        with self.assertRaises(Exception) as context:
            urlopen(request)

        self.assertEqual(context.exception.code, 400)

    def test_stop_route_cancels_active_response(self):
        started = threading.Event()

        class SlowAssistant(FakeWebAssistant):
            def stream_reply(self, prompt, cancellation=None, knowledge_base=None):
                yield "Часть ответа"
                started.set()
                while cancellation is not None and not cancellation.cancelled:
                    time.sleep(0.005)
                if cancellation is not None and cancellation.cancelled:
                    return
                self.conversation.extend(
                    [
                        {"role": "user", "content": prompt},
                        {"role": "assistant", "content": "Полный ответ"},
                    ]
                )

        self.runtime.assistant = SlowAssistant()
        request = Request(
            f"{self.base_url}/api/chat",
            data=json.dumps({"message": "Долгий запрос"}).encode(),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        stream_result = []

        def read_stream():
            with urlopen(request, timeout=2) as response:
                stream_result.append(response.read().decode())

        stream_thread = threading.Thread(target=read_stream)
        stream_thread.start()
        self.assertTrue(started.wait(timeout=1))

        stop_request = Request(
            f"{self.base_url}/api/stop",
            data=b"{}",
            method="POST",
        )
        with urlopen(stop_request) as response:
            self.assertTrue(json.load(response)["ok"])

        stream_thread.join(timeout=2)
        self.assertFalse(stream_thread.is_alive())
        self.assertEqual(self.runtime.messages(), [])
        self.assertFalse(self.runtime.generating)
        self.assertNotIn('"type":"done"', stream_result[0])


class WebAssistantRuntimeTests(unittest.TestCase):
    def test_status_exposes_model_token_limit_and_resource_metrics(self):
        runtime = WebAssistantRuntime(
            Path("candidate.gguf"),
            context_size=1024,
            threads=1,
            gpu_layers=0,
            max_tokens=192,
            temperature=0.2,
            system_prompt="test",
        )

        status = runtime.status()

        self.assertEqual(status["model"], "candidate.gguf")
        self.assertEqual(status["max_tokens"], 192)
        self.assertIn("cpu_percent", status["resources"])
        self.assertIn("memory_percent", status["resources"])

    def test_deep_thinking_and_summary_prompt_are_per_request(self):
        runtime = WebAssistantRuntime(
            Path("unused-model.gguf"),
            context_size=1024,
            threads=1,
            gpu_layers=0,
            max_tokens=20,
            temperature=0.2,
            system_prompt="Базовая инструкция.",
        )
        runtime._assistant = OfflineAssistant(FakeModel())
        runtime._state = "ready"

        normal = runtime.begin_generation()
        self.assertEqual(normal.messages[0]["content"], "Базовая инструкция.")
        runtime.end_generation()

        detailed = runtime.begin_generation(
            deep_thinking=True,
            show_reasoning_summary=True,
        )
        prompt = detailed.messages[0]["content"]
        self.assertIn("Режим тщательной проверки", prompt)
        self.assertIn("Краткое обоснование", prompt)
        self.assertNotIn("подробную внутреннюю цепочку", normal.messages[0]["content"])
        runtime.end_generation()

    def test_model_catalog_discovers_new_gguf_files_automatically(self):
        with tempfile.TemporaryDirectory() as directory:
            models_directory = Path(directory)
            (models_directory / "first.gguf").touch()
            (models_directory / "ignored.txt").touch()

            with patch("assistant.MODELS_ROOT", models_directory):
                self.assertEqual(
                    [model["name"] for model in available_models()],
                    ["first.gguf"],
                )
                (models_directory / "second.GGUF").touch()
                self.assertEqual(
                    [model["name"] for model in available_models()],
                    ["first.gguf", "second.GGUF"],
                )

    def test_model_selection_is_rejected_during_generation(self):
        with tempfile.TemporaryDirectory() as directory:
            current_model = Path(directory) / "current.gguf"
            next_model = Path(directory) / "next.gguf"
            current_model.touch()
            next_model.touch()
            runtime = WebAssistantRuntime(
                current_model,
                context_size=1024,
                threads=1,
                gpu_layers=0,
                max_tokens=20,
                temperature=0.2,
                system_prompt="test",
            )
            runtime._state = "ready"
            runtime._generating = True

            self.assertIn("завершения текущего ответа", runtime.select_model(next_model))
            self.assertEqual(runtime._model_path, current_model)

    def test_runtime_reloads_server_when_model_changes(self):
        with tempfile.TemporaryDirectory() as directory:
            current_model = Path(directory) / "current.gguf"
            next_model = Path(directory) / "next.gguf"
            current_model.touch()
            next_model.touch()
            servers = []

            class FakeLocalModelServer:
                def __init__(self, model_path, **kwargs):
                    self.model_path = Path(model_path)
                    self.closed = threading.Event()
                    servers.append(self)

                def __enter__(self):
                    return FakeModel()

                def __exit__(self, exc_type, exc_value, traceback):
                    self.closed.set()

            runtime = WebAssistantRuntime(
                current_model,
                context_size=1024,
                threads=1,
                gpu_layers=0,
                max_tokens=20,
                temperature=0.2,
                system_prompt="test",
            )
            with patch("assistant.LocalModelServer", FakeLocalModelServer):
                runtime.start()
                deadline = time.monotonic() + 2
                while runtime.status()["status"] != "ready" and time.monotonic() < deadline:
                    time.sleep(0.01)
                self.assertEqual(runtime.status()["status"], "ready")
                self.assertIsNone(runtime.select_model(next_model))
                deadline = time.monotonic() + 2
                while (
                    runtime.status()["status"] != "ready"
                    or runtime.status()["model"] != next_model.name
                ) and time.monotonic() < deadline:
                    time.sleep(0.01)
                runtime.stop()

            self.assertEqual([server.model_path.name for server in servers], [current_model.name, next_model.name])
            self.assertTrue(all(server.closed.is_set() for server in servers))

    def test_system_resource_metrics_are_bounded(self):
        resources = SystemResourceMonitor().snapshot()

        self.assertGreaterEqual(resources["cpu_percent"], 0)
        self.assertLessEqual(resources["cpu_percent"], 100)
        self.assertGreaterEqual(resources["memory_percent"], 0)
        self.assertLessEqual(resources["memory_percent"], 100)
        self.assertGreater(resources["memory_total_mb"], 0)

    def test_model_load_error_is_available_as_status(self):
        runtime = WebAssistantRuntime(
            Path("missing-model.gguf"),
            context_size=1024,
            threads=1,
            gpu_layers=0,
            max_tokens=20,
            temperature=0.2,
            system_prompt="test",
        )
        runtime.start()

        deadline = time.monotonic() + 2
        while runtime.status()["status"] == "loading" and time.monotonic() < deadline:
            time.sleep(0.01)

        state = runtime.status()
        self.assertEqual(state["status"], "error")
        self.assertIn("Файл модели не найден", state["error"])


if __name__ == "__main__":
    unittest.main()
