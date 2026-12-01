import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import threading
import time
import unittest

from scripts.load_test import run_load_test
from scripts.load_test import wait_for_model_ready
from scripts.measure_resources import run_measurement
from scripts.perf_common import estimate_tokens, parse_local_url
from unittest.mock import patch


class PerformanceToolsTests(unittest.TestCase):
    def setUp(self):
        self.lock = threading.Lock()
        self.generating = False

        test_case = self

        class FakeAssistantHandler(BaseHTTPRequestHandler):
            def do_GET(self):
                if self.path != "/api/status":
                    self.send_error(404)
                    return
                with test_case.lock:
                    generating = test_case.generating
                payload = json.dumps(
                    {
                        "status": "ready",
                        "generating": generating,
                        "model": "fake-model.gguf",
                        "max_tokens": 64,
                        "resources": {
                            "cpu_percent": 12.5,
                            "memory_used_mb": 128,
                            "memory_total_mb": 1024,
                        },
                    }
                ).encode()
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(payload)))
                self.end_headers()
                self.wfile.write(payload)

            def do_POST(self):
                if self.path != "/api/chat":
                    self.send_error(404)
                    return
                body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
                with test_case.lock:
                    if test_case.generating:
                        self.send_json(409, {"error": "locked"})
                        return
                    test_case.generating = True

                if str(body["turn_id"]).startswith("load-disconnect-"):
                    self.send_response(200)
                    self.send_header("Content-Type", "text/event-stream")
                    self.send_header("Connection", "close")
                    self.end_headers()
                    try:
                        self.write_event({"type": "token", "text": "first"})
                        while True:
                            time.sleep(0.02)
                            self.wfile.write(b": keep-alive\n\n")
                            self.wfile.flush()
                    except (BrokenPipeError, ConnectionResetError, OSError):
                        pass
                    finally:
                        with test_case.lock:
                            test_case.generating = False
                    return

                self.send_response(200)
                self.send_header("Content-Type", "text/event-stream")
                self.send_header("Connection", "close")
                self.end_headers()
                try:
                    self.write_event({"type": "token", "text": "Hello world!"})
                    self.write_event({"type": "done", "status": "completed"})
                finally:
                    with test_case.lock:
                        test_case.generating = False

            def send_json(self, status, payload):
                encoded = json.dumps(payload).encode()
                self.send_response(status)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(encoded)))
                self.end_headers()
                self.wfile.write(encoded)

            def write_event(self, payload):
                self.wfile.write(
                    f"data: {json.dumps(payload)}\n\n".encode()
                )
                self.wfile.flush()

            def log_message(self, format_string, *args):
                pass

        self.server = ThreadingHTTPServer(("127.0.0.1", 0), FakeAssistantHandler)
        self.server.daemon_threads = True
        self.thread = threading.Thread(target=self.server.serve_forever)
        self.thread.start()
        self.base_url = f"http://127.0.0.1:{self.server.server_port}"

    def tearDown(self):
        self.server.shutdown()
        self.server.server_close()
        self.thread.join()

    def test_load_test_exercises_conflicts_disconnect_and_lock_reuse(self):
        result = run_load_test(
            self.base_url,
            contenders=3,
            timeout=10,
            ready_timeout=10,
            prompt="load test",
        )

        self.assertTrue(result["all_contenders_rejected_by_lock"])
        self.assertEqual(
            [item["status"] for item in result["contenders"]],
            [409, 409, 409],
        )
        self.assertEqual(
            result["sse_disconnect"],
            "client_closed_after_first_token",
        )
        self.assertTrue(result["generation_lock_released"])
        self.assertEqual(result["lock_reuse_http_status"], 200)
        self.assertEqual(result["lock_reuse_terminal"], "completed")

    def test_load_test_waits_while_model_status_is_loading(self):
        with (
            patch(
                "scripts.load_test.get_json",
                side_effect=[
                    (200, {"status": "loading"}),
                    (200, {"status": "ready", "model": "ready-model"}),
                ],
            ) as get_json,
            patch("scripts.load_test.time.sleep"),
        ):
            payload = wait_for_model_ready(
                self.base_url,
                timeout=5,
                poll_interval=0.01,
            )

        self.assertEqual(payload["status"], "ready")
        self.assertEqual(get_json.call_count, 2)

    def test_load_test_reports_model_startup_error_details(self):
        with patch(
            "scripts.load_test.get_json",
            return_value=(
                200,
                {"status": "error", "error": "llama-server startup timeout"},
            ),
        ):
            with self.assertRaisesRegex(
                RuntimeError,
                "llama-server startup timeout",
            ):
                wait_for_model_ready(self.base_url, timeout=5)

    def test_resource_measurement_reports_estimated_generation_speed(self):
        result = run_measurement(
            self.base_url,
            prompt="measure",
            timeout=10,
            interval=0.2,
        )

        self.assertEqual(result["terminal_status"], "completed")
        self.assertGreater(result["estimated_output_tokens"], 0)
        self.assertGreater(result["estimated_tokens_per_second"], 0)
        self.assertIn("peak_used_mb", result["system_ram"])
        self.assertEqual(result["server_peak_cpu_percent"], 12.5)

    def test_metrics_use_estimate_and_reject_non_loopback_targets(self):
        self.assertEqual(estimate_tokens(""), 0)
        self.assertGreater(estimate_tokens("Ответ модели"), 0)
        with self.assertRaisesRegex(ValueError, "только на localhost"):
            parse_local_url("http://example.com:5000")


if __name__ == "__main__":
    unittest.main()
