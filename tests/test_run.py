import contextlib
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import io
import json
from pathlib import Path
import tempfile
import threading
import unittest
from unittest.mock import Mock, patch
import zipfile

import run


class RunLauncherTests(unittest.TestCase):
    def test_ctrl_c_while_waiting_for_assistant_exits_without_traceback(self):
        with patch.object(
            run.subprocess,
            "call",
            side_effect=KeyboardInterrupt,
        ):
            self.assertEqual(run._call_assistant(["assistant.py"]), 130)

    def test_launcher_passes_default_response_token_limit(self):
        profile = run.HardwareProfile(
            "Linux",
            "x86_64",
            "test-cpu",
            4,
            None,
            (),
        )
        with tempfile.TemporaryDirectory() as directory:
            model_path = Path(directory) / "model.gguf"
            model_path.write_bytes(b"model")
            server_path = Path(directory) / "llama-server"
            with (
                patch.object(run, "IS_FROZEN", True),
                patch.object(run, "ensure_venv", return_value=None),
                patch.object(run, "install_requirements"),
                patch.object(run, "_select_model", return_value=(model_path, False)),
                patch.object(run, "detect_hardware", return_value=profile),
                patch.object(run, "_server_executable", return_value=server_path),
                patch.object(run, "_server_devices", return_value=()),
                patch.object(run, "_read_profile", return_value={}),
                patch.object(run, "_needs_server_install", return_value=False),
                patch.object(run, "_save_profile"),
                patch("assistant.main", return_value=0) as assistant_main,
            ):
                self.assertEqual(run.main([]), 0)

        launched_args = assistant_main.call_args.args[0]
        max_token_index = launched_args.index("--max-tokens")
        self.assertEqual(
            launched_args[max_token_index + 1],
            str(run.DEFAULT_ASSISTANT_MAX_TOKENS),
        )
        self.assertIn("--defer-model-load", launched_args)

    def test_frozen_launcher_skips_venv_and_dependency_installation(self):
        with (
            patch.object(run, "IS_FROZEN", True),
            patch.object(run.venv, "EnvBuilder") as env_builder,
            patch.object(run.subprocess, "run") as subprocess_run,
        ):
            self.assertIsNone(run.ensure_venv([]))
            run.install_requirements()

        env_builder.assert_not_called()
        subprocess_run.assert_not_called()

    def test_selects_threads_based_on_cpu_count_and_available_ram(self):
        with (
            patch.object(run.platform, "system", return_value="Linux"),
            patch.object(run.platform, "machine", return_value="x86_64"),
            patch.object(run.platform, "processor", return_value="test-cpu"),
            patch.object(run, "_detect_nvidia", return_value=()),
            patch.object(run, "_detect_linux_gpus", return_value=()),
            patch.object(run, "_read_ram_bytes", return_value=4 * 1024**3),
            patch.object(run.os, "cpu_count", return_value=16),
        ):
            profile = run.detect_hardware()

        self.assertEqual(profile.os_name, "Linux")
        self.assertEqual(profile.architecture, "x86_64")
        self.assertEqual(profile.cpu_threads, 4)
        self.assertEqual(profile.ram_bytes, 4 * 1024**3)

    def test_reads_windows_gpu_name_and_reported_memory(self):
        output = "AMD Radeon Test|8589934592\nIntel Integrated|1073741824"
        with patch.object(run, "_run_probe", return_value=output):
            devices = run._detect_windows_gpus()

        self.assertEqual(devices[0]["vendor"], "AMD")
        self.assertEqual(devices[0]["vram_bytes"], 8 * 1024**3)
        self.assertEqual(devices[1]["vendor"], "Intel")
        self.assertEqual(devices[1]["vram_bytes"], 1024**3)

    def test_selects_auto_gpu_layers_only_when_server_has_devices(self):
        gpu = ({"vendor": "NVIDIA", "name": "Test GPU"},)
        server = Path("llama-server")
        self.assertFalse(run._needs_server_install(server, gpu, ("CUDA0: Test GPU",)))
        self.assertTrue(run._needs_server_install(server, gpu, ()))
        self.assertTrue(run._needs_server_install(None, (), ()))

    def test_selects_release_archives_for_os_and_gpu_vendor(self):
        assets = [
            {"name": "llama-b12893-bin-win-cuda-12.4-x64.zip"},
            {"name": "cudart-llama-bin-win-cuda-12.4-x64.zip"},
            {"name": "llama-b12893-bin-win-vulkan-x64.zip"},
            {"name": "llama-b12893-bin-win-cpu-x64.zip"},
            {"name": "llama-b12893-bin-macos-arm64.tar.gz"},
            {"name": "llama-b12893-bin-macos-x64.tar.gz"},
            {"name": "llama-b12893-bin-ubuntu-x64.tar.gz"},
            {"name": "llama-b12893-bin-ubuntu-vulkan-x64.tar.gz"},
            {"name": "llama-b12893-bin-ubuntu-arm64.tar.gz"},
            {"name": "llama-b12893-bin-ubuntu-cuda-12.8-x64.tar.gz"},
            {"name": "cudart-llama-b12893-bin-ubuntu-cuda-12.8-x64.tar.gz"},
        ]
        windows_nvidia = run.HardwareProfile(
            "Windows", "x86_64", "cpu", 8, None,
            ({"vendor": "NVIDIA", "name": "RTX"},),
        )
        windows_amd = run.HardwareProfile(
            "Windows", "x86_64", "cpu", 8, None,
            ({"vendor": "AMD", "name": "Radeon"},),
        )
        windows_cpu = run.HardwareProfile("Windows", "x86_64", "cpu", 8, None, ())
        mac_arm = run.HardwareProfile("macOS", "arm64", "cpu", 8, None, ())
        mac_x64 = run.HardwareProfile("macOS", "x86_64", "cpu", 8, None, ())
        linux_gpu = run.HardwareProfile(
            "Linux", "x86_64", "cpu", 8, None,
            ({"vendor": "Intel", "name": "Arc"},),
        )
        linux_nvidia = run.HardwareProfile(
            "Linux", "x86_64", "cpu", 8, None,
            ({"vendor": "NVIDIA", "name": "RTX"},),
        )
        linux_cpu_arm = run.HardwareProfile("Linux", "arm64", "cpu", 8, None, ())

        def selected_names(profile):
            return [asset["name"] for asset in run.select_release_assets(assets, profile)]

        self.assertEqual(
            selected_names(windows_nvidia),
            [
                "llama-b12893-bin-win-cuda-12.4-x64.zip",
                "cudart-llama-bin-win-cuda-12.4-x64.zip",
            ],
        )
        self.assertEqual(selected_names(windows_amd), ["llama-b12893-bin-win-vulkan-x64.zip"])
        self.assertEqual(selected_names(windows_cpu), ["llama-b12893-bin-win-cpu-x64.zip"])
        self.assertEqual(selected_names(mac_arm), ["llama-b12893-bin-macos-arm64.tar.gz"])
        self.assertEqual(selected_names(mac_x64), ["llama-b12893-bin-macos-x64.tar.gz"])
        self.assertEqual(selected_names(linux_gpu), ["llama-b12893-bin-ubuntu-vulkan-x64.tar.gz"])
        self.assertEqual(
            selected_names(linux_nvidia),
            [
                "llama-b12893-bin-ubuntu-cuda-12.8-x64.tar.gz",
                "cudart-llama-b12893-bin-ubuntu-cuda-12.8-x64.tar.gz",
            ],
        )
        self.assertEqual(selected_names(linux_cpu_arm), ["llama-b12893-bin-ubuntu-arm64.tar.gz"])

    def test_release_asset_selection_falls_back_to_cpu_when_gpu_archive_missing(self):
        profile = run.HardwareProfile(
            "Windows", "x86_64", "cpu", 8, None,
            ({"vendor": "AMD", "name": "Radeon"},),
        )
        selected = run.select_release_assets(
            [{"name": "bin-win-cpu-x64.zip"}],
            profile,
        )
        self.assertEqual([asset["name"] for asset in selected], ["bin-win-cpu-x64.zip"])

    def test_selects_first_non_draft_release_with_matching_binary(self):
        profile = run.HardwareProfile("Linux", "x86_64", "cpu", 8, None, ())
        releases = [
            {
                "tag_name": "v1.1.0",
                "draft": False,
                "assets": [{"name": "nightly-tag.txt"}],
            },
            {
                "tag_name": "b1200-draft",
                "draft": True,
                "assets": [{"name": "bin-ubuntu-x64.tar.gz"}],
            },
            {
                "tag_name": "b1199",
                "draft": False,
                "assets": [{"name": "llama-b1199-bin-ubuntu-x64.tar.gz"}],
            },
            {
                "tag_name": "b1198",
                "draft": False,
                "assets": [{"name": "llama-b1198-bin-ubuntu-x64.tar.gz"}],
            },
        ]

        selected = run.find_compatible_release(releases, profile)

        self.assertIsNotNone(selected)
        release, assets = selected
        self.assertEqual(release["tag_name"], "b1199")
        self.assertEqual(
            [asset["name"] for asset in assets],
            ["llama-b1199-bin-ubuntu-x64.tar.gz"],
        )

    def test_fetch_releases_uses_paginated_releases_api(self):
        response_body = json.dumps([
            {"tag_name": "b1200", "draft": False, "assets": []},
        ]).encode()
        with patch.object(
            run.urllib.request,
            "urlopen",
            return_value=io.BytesIO(response_body),
        ) as urlopen:
            releases = run.fetch_releases()

        self.assertEqual(releases[0]["tag_name"], "b1200")
        request = urlopen.call_args.args[0]
        self.assertEqual(request.full_url, run.RELEASES_API)
        self.assertIn("/releases?", request.full_url)

    def test_extracts_server_and_sibling_libraries_without_archive_traversal(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            archive_path = root / "release.zip"
            destination = root / "staging"
            destination.mkdir()
            server_filename = "llama-server.exe" if run.os.name == "nt" else "llama-server"
            with zipfile.ZipFile(archive_path, "w") as archive:
                archive.writestr(f"release/bin/{server_filename}", b"server")
                archive.writestr("release/bin/libllama.so.1", b"library")
                archive.writestr("release/other/unused.dll", b"unused")
                archive.writestr("../escaped.dll", b"unsafe")

            run._extract_archive(
                archive_path,
                destination,
                archive_name="bin-win-cpu-x64.zip",
            )

            self.assertEqual((destination / server_filename).read_bytes(), b"server")
            self.assertEqual((destination / "libllama.so.1").read_bytes(), b"library")
            self.assertFalse((destination / "unused.dll").exists())
            self.assertFalse((root / "escaped.dll").exists())

    def test_cpu_fallback_is_cached_until_hardware_or_server_changes(self):
        profile = run.HardwareProfile(
            os_name="Linux",
            architecture="x86_64",
            cpu="test-cpu",
            cpu_threads=4,
            ram_bytes=16 * 1024**3,
            gpus=({"vendor": "AMD", "name": "Test GPU", "driver": "1"},),
        )
        changed_profile = run.HardwareProfile(
            os_name="Linux",
            architecture="x86_64",
            cpu="test-cpu",
            cpu_threads=4,
            ram_bytes=16 * 1024**3,
            gpus=({"vendor": "AMD", "name": "Different GPU", "driver": "1"},),
        )
        with tempfile.TemporaryDirectory() as directory:
            server = Path(directory) / "llama-server"
            server.write_bytes(b"cpu server")
            stat = server.stat()
            cached = {
                "hardware_signature": run._hardware_signature(profile),
                "gpu_build_attempted": True,
                "install_method": "compiled",
                "server_path": str(server.resolve()),
                "server_mtime_ns": stat.st_mtime_ns,
                "server_size": stat.st_size,
                "llama_devices": [],
            }

            self.assertTrue(run._can_reuse_cpu_fallback(cached, profile, server, ()))
            self.assertFalse(
                run._can_reuse_cpu_fallback(cached, changed_profile, server, ())
            )

    def test_profile_records_prebuilt_method_and_release_tag(self):
        profile = run.HardwareProfile("Linux", "x86_64", "cpu", 4, None, ())
        with tempfile.TemporaryDirectory() as directory:
            profile_path = Path(directory) / "hardware_profile.json"
            server = Path(directory) / "llama-server"
            server.write_bytes(b"server")
            with patch.object(run, "PROFILE_FILE", profile_path):
                run._save_profile(
                    profile,
                    Path(directory) / "model.gguf",
                    "0",
                    (),
                    server,
                    run.ServerInstallation("prebuilt", "v1.1.0"),
                )
                saved = run._read_profile()

        self.assertEqual(saved["install_method"], "prebuilt")
        self.assertEqual(saved["release_tag"], "v1.1.0")

    def test_install_server_falls_back_to_source_build_after_network_error(self):
        profile = run.HardwareProfile("Linux", "x86_64", "cpu", 8, None, ())
        with (
            patch.object(
                run,
                "fetch_releases",
                side_effect=RuntimeError("network down"),
            ),
            patch.object(run.subprocess, "Popen") as build,
            contextlib.redirect_stderr(io.StringIO()),
            contextlib.redirect_stdout(io.StringIO()),
        ):
            process = Mock()
            process.stdout = io.StringIO("Build configuration: CPU\n")
            process.wait.return_value = 0
            build.return_value = process
            installation = run.install_server(profile)

        self.assertEqual(installation, run.ServerInstallation("compiled", None))
        self.assertEqual(build.call_count, 1)
        self.assertEqual(build.call_args.kwargs["env"]["ASSISTANT_SKIP_PREBUILT"], "1")
        self.assertIn("stdout", build.call_args.kwargs)

    def test_main_passes_selected_model_threads_and_gpu_layers_to_assistant(self):
        with tempfile.TemporaryDirectory() as directory:
            model_path = Path(directory) / "model.gguf"
            model_path.write_bytes(b"gguf")
            profile = run.HardwareProfile(
                os_name="Linux",
                architecture="x86_64",
                cpu="test-cpu",
                cpu_threads=4,
                ram_bytes=16 * 1024**3,
                gpus=({"vendor": "NVIDIA", "name": "Test GPU"},),
            )
            server = Path(directory) / "llama-server"
            call_arguments = []
            with (
                patch.object(run, "ensure_venv", return_value=None),
                patch.object(run, "install_requirements"),
                patch.object(run, "_select_model", return_value=(model_path, False)),
                patch.object(run, "detect_hardware", return_value=profile),
                patch.object(run, "_server_executable", return_value=server),
                patch.object(
                    run,
                    "_server_devices",
                    return_value=("CUDA0: Test GPU",),
                ),
                patch.object(run, "_save_profile"),
                patch.object(run, "configure_logging"),
                patch.object(
                    run.subprocess,
                    "call",
                    side_effect=lambda command, **kwargs: (
                        call_arguments.append(command) or 0
                    ),
                ),
                contextlib.redirect_stdout(io.StringIO()),
            ):
                status = run.main(["--terminal"])

        self.assertEqual(status, 0)
        command = call_arguments[0]
        self.assertIn("--model", command)
        self.assertIn(str(model_path), command)
        self.assertIn("--threads", command)
        self.assertIn("4", command)
        self.assertIn("--gpu-layers", command)
        self.assertIn("auto", command)

    def test_model_download_resumes_partial_range(self):
        content = b"GGUF small local model fixture"
        requested_ranges = []

        class RangeHandler(BaseHTTPRequestHandler):
            def do_GET(self):
                requested_ranges.append(self.headers.get("Range"))
                range_header = self.headers.get("Range")
                start = (
                    int(range_header.removeprefix("bytes=").split("-", 1)[0])
                    if range_header
                    else 0
                )
                body = content[start:]
                status = 206 if range_header else 200
                self.send_response(status)
                self.send_header("Content-Length", str(len(body)))
                if range_header:
                    self.send_header(
                        "Content-Range",
                        f"bytes {start}-{len(content) - 1}/{len(content)}",
                    )
                self.end_headers()
                self.wfile.write(body)

            def log_message(self, format_string, *args):
                return

        server = ThreadingHTTPServer(("127.0.0.1", 0), RangeHandler)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            with tempfile.TemporaryDirectory() as directory:
                destination = Path(directory) / "model.gguf"
                partial_path = destination.with_name(destination.name + ".part")
                partial_path.write_bytes(content[:7])

                with contextlib.redirect_stdout(io.StringIO()):
                    run.download_model(
                        f"http://127.0.0.1:{server.server_port}/model.gguf",
                        destination,
                    )

                self.assertEqual(destination.read_bytes(), content)
                self.assertEqual(requested_ranges, ["bytes=7-"])
                self.assertFalse(partial_path.exists())
        finally:
            server.shutdown()
            server.server_close()
            thread.join(timeout=2)


if __name__ == "__main__":
    unittest.main()
