#!/usr/bin/env python3
"""First-run setup and hardware-aware launcher for the local assistant."""

from __future__ import annotations

import argparse
import csv
import ctypes
from dataclasses import dataclass
from datetime import datetime, timezone
import hashlib
import json
import logging
import os
from pathlib import Path
import platform
import re
import shutil
import subprocess
import sys
import tarfile
import tempfile
import time
import urllib.error
import urllib.request
import venv
import zipfile

from app_logging import configure_logging


IS_FROZEN = bool(getattr(sys, "frozen", False))
RESOURCE_ROOT = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent))
ROOT_DIR = (
    Path(sys.executable).resolve().parent
    if IS_FROZEN
    else Path(__file__).resolve().parent
)
VENV_DIR = ROOT_DIR / ".venv"
REQUIREMENTS_FILE = ROOT_DIR / "requirements.txt"
PROFILE_FILE = ROOT_DIR / "hardware_profile.json"
DEFAULT_MODEL = Path("models/qwen2.5-7b-instruct-q3_k_m.gguf")
DEFAULT_MODEL_URL = (
    "https://huggingface.co/Qwen/Qwen2.5-7B-Instruct-GGUF/resolve/main/"
    "qwen2.5-7b-instruct-q3_k_m.gguf"
)
DEFAULT_ASSISTANT_MAX_TOKENS = 1024
RELEASES_API = (
    "https://api.github.com/repos/ggml-org/llama.cpp/releases?per_page=100"
)
BIN_DIR = ROOT_DIR / "bin"
logger = logging.getLogger("local_assistant.run")


@dataclass(frozen=True)
class HardwareProfile:
    os_name: str
    architecture: str
    cpu: str
    cpu_threads: int
    ram_bytes: int | None
    gpus: tuple[dict[str, object], ...]


@dataclass(frozen=True)
class ServerInstallation:
    method: str
    release_tag: str | None


def _venv_python() -> Path:
    if IS_FROZEN:
        return Path(sys.executable)
    if os.name == "nt":
        return VENV_DIR / "Scripts" / "python.exe"
    return VENV_DIR / "bin" / "python"


def _call_assistant(command: list[str]) -> int:
    try:
        return subprocess.call(command, cwd=ROOT_DIR)
    except KeyboardInterrupt:
        logger.info("Ожидание assistant прервано пользователем (Ctrl+C).")
        return 130


def _run_logged_command(
    command: list[str],
    *,
    cwd: Path,
    output_label: str,
    env: dict[str, str] | None = None,
) -> int:
    process = subprocess.Popen(
        command,
        cwd=cwd,
        env=env,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        encoding="utf-8",
        errors="replace",
        bufsize=1,
    )
    if process.stdout is not None:
        try:
            for line in process.stdout:
                print(line, end="", flush=True)
                logger.info("%s: %s", output_label, line.rstrip())
        finally:
            process.stdout.close()
    return process.wait()


def _is_project_venv() -> bool:
    try:
        return Path(sys.prefix).resolve() == VENV_DIR.resolve()
    except OSError:
        logger.exception("Не удалось определить активное виртуальное окружение.")
        return False


def ensure_venv(argv: list[str]) -> int | None:
    """Create the project venv and re-execute this script inside it."""
    if IS_FROZEN:
        return None
    if _is_project_venv():
        return None

    python_path = _venv_python()
    if not python_path.is_file():
        print(f"Создаю виртуальное окружение: {VENV_DIR}", flush=True)
        try:
            venv.EnvBuilder(with_pip=True).create(VENV_DIR)
        except (OSError, subprocess.SubprocessError, venv.EnvError) as error:
            raise RuntimeError(f"Не удалось создать виртуальное окружение: {error}") from error

    command = [str(python_path), str(Path(__file__).resolve()), *argv]
    if os.name == "nt":
        return subprocess.call(command, cwd=ROOT_DIR)
    os.execv(str(python_path), command)
    return 1


def install_requirements() -> None:
    if IS_FROZEN:
        logger.info("Пропуск установки Python-зависимостей: frozen-сборка.")
        return
    if not REQUIREMENTS_FILE.is_file():
        raise RuntimeError(f"Не найден файл зависимостей: {REQUIREMENTS_FILE}")

    digest = hashlib.sha256(REQUIREMENTS_FILE.read_bytes()).hexdigest()
    stamp = VENV_DIR / ".requirements.sha256"
    try:
        installed_digest = stamp.read_text(encoding="ascii").strip()
    except OSError:
        installed_digest = ""
    if installed_digest == digest:
        logger.info("Python-зависимости уже установлены и актуальны.")
        return

    print("Устанавливаю базовые Python-зависимости...", flush=True)
    logger.info("Установка зависимостей из %s.", REQUIREMENTS_FILE)
    return_code = _run_logged_command(
        [
            str(_venv_python()),
            "-m",
            "pip",
            "install",
            "--disable-pip-version-check",
            "-r",
            str(REQUIREMENTS_FILE),
        ],
        cwd=ROOT_DIR,
        output_label="pip",
    )
    if return_code:
        logger.error("pip завершился с кодом %s.", return_code)
        raise RuntimeError(
            "Установка requirements.txt завершилась ошибкой; "
            "проверьте доступ к PyPI и повторите запуск."
        )
    stamp.write_text(digest + "\n", encoding="ascii")


def _normalize_architecture(machine: str) -> str:
    normalized = machine.casefold()
    if normalized in {"x86_64", "amd64", "x64"}:
        return "x86_64"
    if normalized in {"aarch64", "arm64", "armv8"}:
        return "arm64"
    return normalized or "unknown"


def _read_ram_bytes() -> int | None:
    if os.name == "nt":
        class MemoryStatus(ctypes.Structure):
            _fields_ = [
                ("length", ctypes.c_ulong),
                ("memory_load", ctypes.c_ulong),
                ("total_phys", ctypes.c_ulonglong),
                ("avail_phys", ctypes.c_ulonglong),
                ("total_page_file", ctypes.c_ulonglong),
                ("avail_page_file", ctypes.c_ulonglong),
                ("total_virtual", ctypes.c_ulonglong),
                ("avail_virtual", ctypes.c_ulonglong),
                ("avail_extended_virtual", ctypes.c_ulonglong),
            ]

        try:
            status = MemoryStatus()
            status.length = ctypes.sizeof(status)
            if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(status)):
                return int(status.total_phys)
        except (AttributeError, OSError):
            return None
        return None

    try:
        return int(os.sysconf("SC_PHYS_PAGES") * os.sysconf("SC_PAGE_SIZE"))
    except (AttributeError, OSError, TypeError, ValueError):
        return None


def _run_probe(command: list[str], timeout: float = 2.0) -> str:
    try:
        result = subprocess.run(
            command,
            check=False,
            capture_output=True,
            text=True,
            timeout=timeout,
        )
    except FileNotFoundError:
        logger.info("Дополнительная проверка недоступна: %s не найден.", command[0])
        return ""
    except (OSError, subprocess.SubprocessError):
        logger.exception("Не удалось выполнить проверку оборудования: %s", command[0])
        return ""
    if result.returncode:
        logger.warning(
            "Проверка %s вернула код %s: %s",
            command[0],
            result.returncode,
            result.stderr.strip(),
        )
        return ""
    return result.stdout.strip()


def _detect_nvidia() -> tuple[dict[str, object], ...]:
    output = _run_probe(
        [
            "nvidia-smi",
            "--query-gpu=name,memory.total,driver_version",
            "--format=csv,noheader,nounits",
        ]
    )
    devices: list[dict[str, object]] = []
    for row in csv.reader(output.splitlines()):
        if not row:
            continue
        try:
            name = row[0].strip()
            memory_mb = int(float(row[1].strip()))
        except (IndexError, ValueError):
            continue
        devices.append({
            "vendor": "NVIDIA",
            "name": name,
            "vram_bytes": memory_mb * 1024 * 1024,
            "driver": row[2].strip() if len(row) > 2 else "",
        })
    return tuple(devices)


def _detect_linux_gpus() -> tuple[dict[str, object], ...]:
    devices: list[dict[str, object]] = []
    vendor_names = {
        "0x1002": "AMD",
        "0x8086": "Intel",
        "0x10de": "NVIDIA",
    }
    for device_dir in sorted(Path("/sys/class/drm").glob("card[0-9]*/device")):
        try:
            vendor_id = (device_dir / "vendor").read_text(encoding="ascii").strip().lower()
        except OSError:
            continue
        vendor = vendor_names.get(vendor_id)
        if vendor is None:
            continue
        try:
            name = (device_dir / "product_name").read_text(encoding="utf-8").strip()
        except OSError:
            name = ""
        if not name:
            try:
                product_id = (device_dir / "device").read_text(encoding="ascii").strip()
            except OSError:
                product_id = ""
            name = f"{vendor} GPU {product_id}".strip()
        try:
            vram_bytes = int(
                (device_dir / "mem_info_vram_total").read_text(encoding="ascii").strip()
            )
        except (OSError, ValueError):
            vram_bytes = None
        devices.append({
            "vendor": vendor,
            "name": name,
            "vram_bytes": vram_bytes,
            "driver": "",
        })
    return tuple(devices)


def _detect_windows_gpus() -> tuple[dict[str, object], ...]:
    output = _run_probe(
        [
            "powershell",
            "-NoProfile",
            "-NonInteractive",
            "-Command",
            "Get-CimInstance Win32_VideoController | ForEach-Object { "
            "'{0}|{1}' -f $_.Name, $_.AdapterRAM }",
        ],
        timeout=4.0,
    )
    devices = []
    for row in output.splitlines():
        name, separator, memory = row.rpartition("|")
        if not separator:
            name, memory = row, ""
        lowered = name.casefold()
        if "nvidia" in lowered:
            vendor = "NVIDIA"
        elif "amd" in lowered or "radeon" in lowered:
            vendor = "AMD"
        elif "intel" in lowered or "arc" in lowered:
            vendor = "Intel"
        else:
            vendor = "unknown"
        try:
            vram_bytes = int(memory.strip())
        except ValueError:
            vram_bytes = None
        devices.append({
            "vendor": vendor,
            "name": name.strip(),
            "vram_bytes": vram_bytes,
            "driver": "",
        })
    return tuple(devices)


def detect_hardware() -> HardwareProfile:
    system_name = platform.system()
    os_name = {
        "Windows": "Windows",
        "Linux": "Linux",
        "Darwin": "macOS",
    }.get(system_name, system_name or "unknown")
    architecture = _normalize_architecture(platform.machine())
    if system_name == "Windows":
        gpus = _detect_nvidia() or _detect_windows_gpus()
    elif system_name == "Linux":
        gpus = _detect_nvidia() or _detect_linux_gpus()
    elif system_name == "Darwin" and architecture == "arm64":
        gpus = ({
            "vendor": "Apple",
            "name": "Apple GPU (Metal)",
            "vram_bytes": None,
            "driver": platform.mac_ver()[0],
        },)
    else:
        gpus = ()
    cpu_count = max(1, os.cpu_count() or 1)
    ram_bytes = _read_ram_bytes()
    thread_limit = 4 if ram_bytes is not None and ram_bytes < 8 * 1024**3 else 8
    return HardwareProfile(
        os_name=os_name,
        architecture=architecture,
        cpu=platform.processor() or platform.machine() or "unknown",
        cpu_threads=min(cpu_count, thread_limit),
        ram_bytes=ram_bytes,
        gpus=gpus,
    )


def _asset_name(asset: dict[str, object]) -> str:
    return str(asset.get("name", "")).casefold()


def _cuda_asset_version(name: str) -> tuple[int, ...]:
    match = re.search(r"cuda[-_]?(\d+(?:\.\d+)?)", name)
    if not match:
        return ()
    return tuple(int(part) for part in match.group(1).split("."))


def select_release_assets(
    assets: list[dict[str, object]],
    profile: HardwareProfile,
) -> tuple[dict[str, object], ...]:
    """Choose one compatible release archive and optional CUDA runtime archive."""
    names = [(asset, _asset_name(asset)) for asset in assets]
    gpu_vendors = {str(gpu.get("vendor", "")).upper() for gpu in profile.gpus}
    nvidia = "NVIDIA" in gpu_vendors
    has_gpu = bool(profile.gpus)

    def matching(pattern: str) -> list[dict[str, object]]:
        return [asset for asset, name in names if re.fullmatch(pattern, name)]

    release_prefix = r"(?:llama-b\d+-)?"
    candidates: list[dict[str, object]] = []
    selected_version: tuple[int, ...] = ()
    if profile.os_name == "Windows" and profile.architecture == "x86_64":
        if nvidia:
            cuda_assets = matching(
                release_prefix + r"bin-win-cuda-\d+(?:\.\d+)?-x64\.zip"
            )
            cuda_assets.sort(
                key=lambda asset: _cuda_asset_version(_asset_name(asset)),
                reverse=True,
            )
            if cuda_assets:
                primary = cuda_assets[0]
                selected_version = _cuda_asset_version(_asset_name(primary))
                candidates.append(primary)
                version_text = ".".join(str(part) for part in selected_version)
                runtimes = matching(
                    rf"cudart-llama-bin-win-cuda-{re.escape(version_text)}-x64\.zip"
                )
                if runtimes:
                    candidates.append(runtimes[0])
        if not candidates and has_gpu:
            candidates.extend(matching(release_prefix + r"bin-win-vulkan-x64\.zip")[:1])
        if not candidates:
            candidates.extend(matching(release_prefix + r"bin-win-cpu-x64\.zip")[:1])
    elif profile.os_name == "macOS":
        if profile.architecture == "arm64":
            candidates.extend(matching(release_prefix + r"bin-macos-arm64\.tar\.gz")[:1])
        elif profile.architecture == "x86_64":
            candidates.extend(matching(release_prefix + r"bin-macos-x64\.tar\.gz")[:1])
    elif profile.os_name == "Linux":
        if profile.architecture == "x86_64":
            if nvidia:
                cuda_assets = matching(
                    release_prefix
                    + r"bin-ubuntu-cuda-\d+(?:\.\d+)?-x64\.tar\.gz"
                )
                cuda_assets.sort(
                    key=lambda asset: _cuda_asset_version(_asset_name(asset)),
                    reverse=True,
                )
                if cuda_assets:
                    primary = cuda_assets[0]
                    candidates.append(primary)
                    build_match = re.search(r"llama-(b\d+)-", _asset_name(primary))
                    version_text = ".".join(
                        str(part) for part in _cuda_asset_version(_asset_name(primary))
                    )
                    build_prefix = (
                        re.escape(build_match.group(1)) + r"-"
                        if build_match
                        else ""
                    )
                    runtimes = matching(
                        rf"cudart-llama-{build_prefix}bin-ubuntu-cuda-"
                        rf"{re.escape(version_text)}-x64\.tar\.gz"
                    )
                    if runtimes:
                        candidates.append(runtimes[0])
            if not candidates and has_gpu:
                candidates.extend(
                    matching(release_prefix + r"bin-ubuntu-vulkan-x64\.tar\.gz")[:1]
                )
            if not candidates:
                candidates.extend(matching(release_prefix + r"bin-ubuntu-x64\.tar\.gz")[:1])
        elif profile.architecture == "arm64":
            candidates.extend(matching(release_prefix + r"bin-ubuntu-arm64\.tar\.gz")[:1])
    return tuple(candidates)


def fetch_releases() -> list[dict[str, object]]:
    logger.info("Проверка релизов llama.cpp через GitHub API.")
    request = urllib.request.Request(
        RELEASES_API,
        headers={
            "Accept": "application/vnd.github+json",
            "User-Agent": "local-ai-desk/1.0",
            "X-GitHub-Api-Version": "2022-11-28",
        },
    )
    try:
        with urllib.request.urlopen(request, timeout=20) as response:
            releases = json.loads(response.read().decode("utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError) as error:
        raise RuntimeError(
            f"Не удалось получить список релизов llama.cpp из GitHub API: {error}"
        ) from error
    if not isinstance(releases, list) or not all(
        isinstance(release, dict) for release in releases
    ):
        raise RuntimeError("GitHub API вернул некорректный список релизов llama.cpp.")
    return releases


def find_compatible_release(
    releases: list[dict[str, object]],
    profile: HardwareProfile,
) -> tuple[dict[str, object], tuple[dict[str, object], ...]] | None:
    for release in releases:
        if release.get("draft") is True:
            continue
        raw_assets = release.get("assets")
        if not isinstance(raw_assets, list):
            continue
        assets = [asset for asset in raw_assets if isinstance(asset, dict)]
        selected_assets = select_release_assets(assets, profile)
        if selected_assets:
            return release, selected_assets
    return None


def _download_release_asset(asset: dict[str, object], destination: Path) -> None:
    url = asset.get("browser_download_url")
    if not isinstance(url, str) or not url.startswith("https://"):
        raise RuntimeError(f"У ассета {_asset_name(asset)} отсутствует безопасный URL.")
    request = urllib.request.Request(
        url,
        headers={"User-Agent": "local-ai-desk/1.0"},
    )
    try:
        response = urllib.request.urlopen(request, timeout=60)
    except (OSError, urllib.error.URLError) as error:
        raise RuntimeError(f"Не удалось скачать ассет {_asset_name(asset)}: {error}") from error

    expected_size = asset.get("size")
    if not isinstance(expected_size, int) or expected_size < 0:
        expected_size = None
    downloaded = 0
    last_report = time.monotonic()
    with response:
        with destination.open("wb") as output:
            while True:
                chunk = response.read(1024 * 1024)
                if not chunk:
                    break
                output.write(chunk)
                downloaded += len(chunk)
                now = time.monotonic()
                if now - last_report >= 1:
                    if expected_size:
                        percent = min(100, downloaded * 100 // expected_size)
                        print(
                            f"\rЗагрузка {asset.get('name')}: {percent}% "
                            f"({downloaded // 1024**2}/{expected_size // 1024**2} МБ)",
                            end="",
                            flush=True,
                        )
                    else:
                        print(
                            f"\rЗагрузка {asset.get('name')}: "
                            f"{downloaded // 1024**2} МБ",
                            end="",
                            flush=True,
                        )
                    last_report = now
    if expected_size is not None and downloaded != expected_size:
        destination.unlink(missing_ok=True)
        raise RuntimeError(
            f"Ассет {_asset_name(asset)} загружен не полностью "
            f"({downloaded}/{expected_size} байт)."
        )
    print(f"\rЗагружен ассет: {asset.get('name')}", flush=True)


def _safe_archive_basename(member_name: str) -> str | None:
    normalized = member_name.replace("\\", "/")
    path = Path(normalized)
    if path.is_absolute() or ".." in path.parts:
        return None
    return path.name if path.name and path.name not in {".", ".."} else None


def _library_suffix(filename: str) -> bool:
    lowered = filename.casefold()
    return (
        lowered.endswith(".dll")
        or re.search(r"\.so(?:\.|$)", lowered) is not None
        or lowered.endswith(".dylib")
    )


def _extract_archive(
    archive_path: Path,
    destination: Path,
    *,
    archive_name: str,
    require_server: bool = True,
) -> None:
    server_filename = "llama-server.exe" if os.name == "nt" else "llama-server"
    if archive_name.casefold().endswith(".zip"):
        with zipfile.ZipFile(archive_path) as archive:
            entries = []
            for info in archive.infolist():
                basename = _safe_archive_basename(info.filename)
                if basename is not None and not info.is_dir():
                    normalized = info.filename.replace("\\", "/")
                    parent = normalized.rsplit("/", 1)[0] if "/" in normalized else ""
                    entries.append((info, basename, parent))
            server_entries = [
                entry for entry in entries if entry[1].casefold() == server_filename.casefold()
            ]
            if not server_entries:
                if not require_server:
                    for info, basename, _parent in entries:
                        if not _library_suffix(basename):
                            continue
                        with archive.open(info) as source, (
                            destination / basename
                        ).open("wb") as output:
                            shutil.copyfileobj(source, output)
                    return
                raise RuntimeError(f"В архиве {archive_name} нет {server_filename}.")
            server_entry = server_entries[0]
            selected = [
                entry for entry in entries
                if entry[2] == server_entry[2]
                and (
                    entry is server_entry
                    or _library_suffix(entry[1])
                )
            ]
            for info, basename, _ in selected:
                target = destination / basename
                with archive.open(info) as source, target.open("wb") as output:
                    shutil.copyfileobj(source, output)
            return

    try:
        archive = tarfile.open(archive_path, mode="r:*")
    except (tarfile.TarError, OSError) as error:
        raise RuntimeError(f"Неподдерживаемый архив релиза {archive_name}.") from error
    with archive:
        entries = []
        for member in archive.getmembers():
            basename = _safe_archive_basename(member.name)
            if basename is not None and member.isfile():
                normalized = member.name.replace("\\", "/")
                parent = normalized.rsplit("/", 1)[0] if "/" in normalized else ""
                entries.append((member, basename, parent))
        server_entries = [
            entry for entry in entries if entry[1].casefold() == server_filename.casefold()
        ]
        if not server_entries:
            if not require_server:
                for member, basename, _ in entries:
                    if not _library_suffix(basename):
                        continue
                    source = archive.extractfile(member)
                    if source is None:
                        continue
                    with source, (destination / basename).open("wb") as output:
                        shutil.copyfileobj(source, output)
                return
            raise RuntimeError(f"В архиве {archive_name} нет {server_filename}.")
        server_entry = server_entries[0]
        selected = [
            entry for entry in entries
            if entry[2] == server_entry[2]
            and (entry is server_entry or _library_suffix(entry[1]))
        ]
        for member, basename, _ in selected:
            source = archive.extractfile(member)
            if source is None:
                continue
            with source, (destination / basename).open("wb") as output:
                shutil.copyfileobj(source, output)


def _install_prebuilt(profile: HardwareProfile) -> str:
    compatible = find_compatible_release(fetch_releases(), profile)
    if compatible is None:
        raise RuntimeError(
            "В доступных релизах llama.cpp нет подходящего бинарника для "
            f"{profile.os_name}/{profile.architecture}."
        )
    release, selected_assets = compatible

    tag = release.get("tag_name")
    if not isinstance(tag, str) or not tag:
        raise RuntimeError("У выбранного релиза llama.cpp не указан tag_name.")
    print(
        f"Устанавливаю готовый llama-server из релиза {tag}: "
        + ", ".join(str(asset["name"]) for asset in selected_assets),
        flush=True,
    )
    logger.info(
        "Выбран llama.cpp release=%s assets=%s",
        tag,
        ", ".join(str(asset["name"]) for asset in selected_assets),
    )
    BIN_DIR.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="llama-release-", dir=ROOT_DIR) as temporary:
        staging = Path(temporary) / "staging"
        staging.mkdir()
        for index, asset in enumerate(selected_assets):
            name = str(asset["name"])
            archive_path = Path(temporary) / f"asset-{index}-{Path(name).name}"
            _download_release_asset(asset, archive_path)
            _extract_archive(
                archive_path,
                staging,
                archive_name=name,
                require_server=index == 0,
            )

        executable_name = "llama-server.exe" if os.name == "nt" else "llama-server"
        staged_server = staging / executable_name
        if not staged_server.is_file():
            raise RuntimeError("После распаковки не найден llama-server.")
        if os.name != "nt":
            staged_server.chmod(staged_server.stat().st_mode | 0o755)
        try:
            result = subprocess.run(
                [str(staged_server), "--version"],
                cwd=staging,
                check=False,
                capture_output=True,
                text=True,
                timeout=20,
            )
        except (OSError, subprocess.SubprocessError) as error:
            raise RuntimeError(f"Проверка llama-server --version не прошла: {error}") from error
        if result.returncode != 0:
            detail = (result.stderr or result.stdout).strip()
            raise RuntimeError(
                "Скачанный llama-server не запускается: "
                f"{detail or f'код {result.returncode}'}"
            )

        logger.info(
            "Проверка llama-server --version прошла: %s",
            (result.stdout or result.stderr).strip().splitlines()[0:1],
        )
        for source in staging.iterdir():
            if not source.is_file():
                continue
            target = BIN_DIR / source.name
            shutil.copy2(source, target)
            if os.name != "nt" and source.name == executable_name:
                target.chmod(target.stat().st_mode | 0o755)
    return tag


def _server_executable() -> Path | None:
    configured = os.environ.get("LLAMA_SERVER_BIN", "").strip()
    if configured:
        candidate = Path(configured).expanduser()
        if not candidate.is_absolute():
            candidate = ROOT_DIR / candidate
        if candidate.is_file():
            return candidate.resolve()
    project_server = ROOT_DIR / "bin" / (
        "llama-server.exe" if os.name == "nt" else "llama-server"
    )
    if project_server.is_file():
        return project_server
    located = shutil.which("llama-server")
    return Path(located) if located else None


def _server_devices(server: Path | None) -> tuple[str, ...]:
    if server is None:
        return ()
    output = _run_probe([str(server), "--list-devices"], timeout=8.0)
    devices = []
    for line in output.splitlines():
        entry = line.strip()
        if (
            not entry
            or entry.casefold() == "available devices:"
            or entry.casefold() == "(none)"
        ):
            continue
        devices.append(entry)
    return tuple(devices)


def _needs_server_install(
    server: Path | None,
    gpus: tuple[dict[str, object], ...],
    server_devices: tuple[str, ...],
) -> bool:
    configured = os.environ.get("LLAMA_SERVER_BIN", "").strip()
    if configured and server is not None:
        configured_path = Path(configured).expanduser()
        if not configured_path.is_absolute():
            configured_path = ROOT_DIR / configured_path
        if configured_path.is_file() and configured_path.resolve() == server.resolve():
            return False
    if server is None:
        return True
    return bool(gpus) and not server_devices


def _hardware_signature(profile: HardwareProfile) -> str:
    hardware = {
        "os": profile.os_name,
        "architecture": profile.architecture,
        "cpu": profile.cpu,
        "cpu_threads": profile.cpu_threads,
        "gpu_build_capabilities": _gpu_build_capabilities(),
        "gpus": [
            {
                "vendor": gpu.get("vendor"),
                "name": gpu.get("name"),
                "driver": gpu.get("driver"),
            }
            for gpu in profile.gpus
        ],
    }
    return hashlib.sha256(
        json.dumps(hardware, sort_keys=True, separators=(",", ":")).encode("utf-8")
    ).hexdigest()


def _gpu_build_capabilities() -> dict[str, bool]:
    vulkan_available = bool(
        os.environ.get("VULKAN_SDK")
        or shutil.which("vulkaninfo")
    )
    pkg_config = shutil.which("pkg-config")
    if not vulkan_available and pkg_config:
        try:
            vulkan_available = (
                subprocess.run(
                    [pkg_config, "--exists", "vulkan"],
                    check=False,
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                    timeout=2,
                ).returncode == 0
            )
        except subprocess.SubprocessError:
            vulkan_available = False
    return {
        "cuda": bool(shutil.which("nvcc") or os.environ.get("CUDA_PATH")),
        "vulkan": vulkan_available,
        "metal": platform.system() == "Darwin" and bool(shutil.which("xcrun")),
    }


def _read_profile() -> dict[str, object]:
    try:
        data = json.loads(PROFILE_FILE.read_text(encoding="utf-8"))
    except FileNotFoundError:
        logger.info("Профиль оборудования ещё не создан.")
        return {}
    except (OSError, UnicodeError, json.JSONDecodeError):
        logger.exception("Не удалось прочитать профиль оборудования.")
        return {}
    return data if isinstance(data, dict) else {}


def _can_reuse_cpu_fallback(
    cached: dict[str, object],
    profile: HardwareProfile,
    server: Path | None,
    devices: tuple[str, ...],
) -> bool:
    if server is None or devices or not profile.gpus:
        return False
    try:
        stat = server.stat()
    except OSError:
        return False
    return (
        cached.get("hardware_signature") == _hardware_signature(profile)
        and cached.get("gpu_build_attempted") is True
        and cached.get("install_method") in {"prebuilt", "compiled"}
        and cached.get("server_path") == str(server.resolve())
        and cached.get("server_mtime_ns") == stat.st_mtime_ns
        and cached.get("server_size") == stat.st_size
        and cached.get("llama_devices") == []
    )


def install_server(profile: HardwareProfile) -> ServerInstallation:
    try:
        release_tag = _install_prebuilt(profile)
        logger.info("llama-server установлен из готового релиза %s.", release_tag)
        return ServerInstallation("prebuilt", release_tag)
    except (OSError, RuntimeError, tarfile.TarError, zipfile.BadZipFile) as error:
        logger.warning(
            "Установка готового бинарника не удалась; переход к сборке: %s",
            error,
            exc_info=True,
        )
        print(
            f"Готовый бинарник не установлен ({error}); перехожу к сборке из исходников.",
            file=sys.stderr,
            flush=True,
        )

    if os.name == "nt":
        command = [
            "powershell",
            "-NoProfile",
            "-ExecutionPolicy",
            "Bypass",
            "-File",
            str(RESOURCE_ROOT / "scripts" / "install-llama-server.ps1"),
        ]
    else:
        command = [
            "bash",
            str(RESOURCE_ROOT / "scripts" / "install-llama-server.sh"),
        ]
    environment = os.environ.copy()
    environment["ASSISTANT_SKIP_PREBUILT"] = "1"
    environment["PYTHON"] = sys.executable
    environment["ASSISTANT_APP_ROOT"] = str(ROOT_DIR)
    if IS_FROZEN:
        environment["ASSISTANT_FROZEN"] = "1"
    print(
        "Собираю llama-server из исходников как резервный вариант.",
        flush=True,
    )
    return_code = _run_logged_command(
        command,
        cwd=ROOT_DIR,
        env=environment,
        output_label="llama.cpp source build",
    )
    if return_code:
        logger.error(
            "Сборка llama-server из исходников завершилась с кодом %s.",
            return_code,
        )
        raise RuntimeError(
            "Не удалось собрать llama-server. Установите CMake и C++-компилятор "
            "и проверьте сообщения сборки."
        )
    logger.info("llama-server собран из исходников.")
    return ServerInstallation("compiled", None)


def _record_installation_only(
    method: str,
    release_tag: str | None,
    profile: HardwareProfile,
) -> None:
    server = _server_executable()
    if server is None:
        raise RuntimeError("После установки не найден llama-server.")
    stat = server.stat()
    current = _read_profile()
    current.update({
        "hardware_signature": _hardware_signature(profile),
        "install_method": method,
        "release_tag": release_tag,
        "gpu_build_attempted": bool(profile.gpus),
        "llama_devices": list(_server_devices(server)),
        "server_path": str(server.resolve()),
        "server_mtime_ns": stat.st_mtime_ns,
        "server_size": stat.st_size,
    })
    temporary_path = PROFILE_FILE.with_suffix(".json.tmp")
    temporary_path.write_text(
        json.dumps(current, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    temporary_path.replace(PROFILE_FILE)


def download_model(url: str, destination: Path) -> None:
    """Download a model to a temporary file and resume interrupted transfers."""
    destination.parent.mkdir(parents=True, exist_ok=True)
    partial_path = destination.with_name(destination.name + ".part")
    print(f"Модель не найдена; скачиваю из Hugging Face: {destination.name}", flush=True)
    print("Размер файла может составлять несколько гигабайт.", flush=True)
    logger.info("Начата загрузка модели: %s", destination)

    for attempt in range(2):
        offset = partial_path.stat().st_size if partial_path.exists() else 0
        if offset:
            logger.info("Продолжаю загрузку модели с позиции %s байт.", offset)
        headers = {"User-Agent": "local-ai-desk/1.0"}
        if offset:
            headers["Range"] = f"bytes={offset}-"
        request = urllib.request.Request(url, headers=headers)
        try:
            response = urllib.request.urlopen(request, timeout=60)
        except urllib.error.HTTPError as error:
            if error.code == 416 and attempt == 0:
                partial_path.unlink(missing_ok=True)
                continue
            raise RuntimeError(
                f"Не удалось скачать модель (HTTP {error.code}): {error.reason}"
            ) from error
        except urllib.error.URLError as error:
            raise RuntimeError(f"Не удалось подключиться для скачивания модели: {error.reason}") from error

        with response:
            status = getattr(response, "status", response.getcode())
            if status not in {200, 206}:
                raise RuntimeError(f"Сервер вернул неожиданный HTTP-статус {status}.")
            append = offset > 0 and status == 206
            if append:
                content_range = response.headers.get("Content-Range", "")
                match = re.match(r"bytes (\d+)-\d+/(?:\d+|\*)", content_range)
                if match is None or int(match.group(1)) != offset:
                    raise RuntimeError("Сервер прислал некорректный диапазон докачки модели.")
            elif offset:
                offset = 0
            mode = "ab" if append else "wb"
            content_length = response.headers.get("Content-Length")
            range_match = re.match(
                r"bytes \d+-\d+/(\d+)",
                response.headers.get("Content-Range", ""),
            )
            total_bytes = (
                int(range_match.group(1))
                if range_match
                else (offset + int(content_length) if content_length else None)
            )
            downloaded = offset
            last_report = time.monotonic()
            with partial_path.open(mode) as output:
                while True:
                    chunk = response.read(1024 * 1024)
                    if not chunk:
                        break
                    output.write(chunk)
                    downloaded += len(chunk)
                    now = time.monotonic()
                    if now - last_report >= 1:
                        if total_bytes:
                            progress = min(100, downloaded * 100 // total_bytes)
                            print(
                                f"\rЗагрузка модели: {progress}% "
                                f"({downloaded // 1024**2} / {total_bytes // 1024**2} МБ)",
                                end="",
                                flush=True,
                            )
                        else:
                            print(
                                f"\rЗагружено: {downloaded // 1024**2} МБ",
                                end="",
                                flush=True,
                            )
                        last_report = now
            if total_bytes is not None and downloaded != total_bytes:
                raise RuntimeError(
                    f"Загрузка модели прервалась: получено {downloaded} из "
                    f"{total_bytes} байт. Запустите лаунчер повторно для докачки."
                )
            if downloaded < 4:
                raise RuntimeError("Скачанный файл слишком мал и не является GGUF-моделью.")
            with partial_path.open("rb") as model_file:
                if model_file.read(4) != b"GGUF":
                    raise RuntimeError(
                        "Скачанный файл не прошёл проверку формата GGUF; "
                        "проверьте URL модели."
                    )
            partial_path.replace(destination)
            logger.info(
                "Модель загружена и проверена: path=%s size=%s bytes",
                destination,
                downloaded,
            )
            print(
                f"\rМодель сохранена: {destination} "
                f"({downloaded // 1024**2} МБ)",
                flush=True,
            )
            return
    raise RuntimeError("Не удалось возобновить загрузку модели.")


def _select_model(cli_model: str | None) -> tuple[Path, bool]:
    configured = cli_model or os.environ.get("LOCAL_LLM_MODEL", "").strip()
    if configured:
        model_path = Path(configured).expanduser()
        if not model_path.is_absolute():
            model_path = ROOT_DIR / model_path
        return model_path, False
    return ROOT_DIR / DEFAULT_MODEL, True


def _save_profile(
    profile: HardwareProfile,
    model_path: Path,
    gpu_layers: str,
    devices: tuple[str, ...],
    server: Path,
    installation: ServerInstallation,
) -> None:
    stat = server.stat()
    data = {
        "schema_version": 1,
        "updated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "hardware_signature": _hardware_signature(profile),
        "os": profile.os_name,
        "architecture": profile.architecture,
        "cpu": profile.cpu,
        "cpu_threads": profile.cpu_threads,
        "ram_bytes": profile.ram_bytes,
        "gpus": list(profile.gpus),
        "gpu_build_capabilities": _gpu_build_capabilities(),
        "llama_devices": list(devices),
        "n_gpu_layers": gpu_layers,
        "install_method": installation.method,
        "release_tag": installation.release_tag,
        "model_path": str(model_path),
        "gpu_build_attempted": bool(profile.gpus),
        "server_path": str(server.resolve()),
        "server_mtime_ns": stat.st_mtime_ns,
        "server_size": stat.st_size,
    }
    temporary_path = PROFILE_FILE.with_suffix(".json.tmp")
    temporary_path.write_text(
        json.dumps(data, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    temporary_path.replace(PROFILE_FILE)


def main(argv: list[str] | None = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    configure_logging(ROOT_DIR)
    logger.info(
        "Запуск лаунчера: os=%s arch=%s python=%s frozen=%s",
        platform.system(),
        platform.machine(),
        platform.python_version(),
        IS_FROZEN,
    )
    if args == ["--prebuilt-only"]:
        try:
            profile = detect_hardware()
            logger.info("Профиль оборудования: %s", profile)
            release_tag = _install_prebuilt(profile)
            _record_installation_only("prebuilt", release_tag, profile)
            return 0
        except (OSError, RuntimeError, tarfile.TarError, zipfile.BadZipFile) as error:
            logger.exception("Проверка/установка готового llama-server не прошла.")
            print(f"Готовый llama-server недоступен: {error}", file=sys.stderr)
            return 1
    if args == ["--record-compiled"]:
        try:
            _record_installation_only("compiled", None, detect_hardware())
            return 0
        except (OSError, RuntimeError) as error:
            logger.exception("Не удалось сохранить профиль сборки.")
            print(f"Не удалось сохранить профиль сборки: {error}", file=sys.stderr)
            return 1
    try:
        venv_status = ensure_venv(args)
        if venv_status is not None:
            return venv_status
        install_requirements()

        parser = argparse.ArgumentParser(add_help=False)
        parser.add_argument("--model")
        launcher_args, assistant_args = parser.parse_known_args(args)
        if "-h" in args or "--help" in args:
            if IS_FROZEN:
                import assistant

                return assistant.main(args)
            return _call_assistant(
                [
                    str(_venv_python()),
                    str(RESOURCE_ROOT / "assistant.py"),
                    *args,
                ]
            )
        model_path, is_default_model = _select_model(launcher_args.model)
        print("[ЭТАП] Определение оборудования", flush=True)
        profile = detect_hardware()
        logger.info(
            "Оборудование: os=%s arch=%s cpu=%s threads=%s ram_bytes=%s gpus=%s",
            profile.os_name,
            profile.architecture,
            profile.cpu,
            profile.cpu_threads,
            profile.ram_bytes,
            profile.gpus,
        )
        print("[ЭТАП] Проверка/загрузка llama-server", flush=True)
        server = _server_executable()
        devices = _server_devices(server)
        logger.info(
            "Проверка llama-server: path=%s devices=%s",
            server,
            devices,
        )
        cached_profile = _read_profile()
        installation = ServerInstallation(
            str(cached_profile.get("install_method", "compiled")),
            (
                str(cached_profile["release_tag"])
                if cached_profile.get("release_tag")
                else None
            ),
        )
        if _needs_server_install(server, profile.gpus, devices):
            if not _can_reuse_cpu_fallback(cached_profile, profile, server, devices):
                installation = install_server(profile)
                server = _server_executable()
                devices = _server_devices(server)
            elif cached_profile.get("install_method") in {"prebuilt", "compiled"}:
                installation = ServerInstallation(
                    str(cached_profile["install_method"]),
                    (
                        str(cached_profile["release_tag"])
                        if cached_profile.get("release_tag")
                        else None
                    ),
                )
        if server is None:
            raise RuntimeError(
                "llama-server не найден после установки; см. сообщения сборки выше."
            )

        model_url = os.environ.get("LOCAL_LLM_MODEL_URL", "").strip()
        print("[ЭТАП] Проверка/загрузка модели GGUF", flush=True)
        if not model_path.is_file() or model_path.stat().st_size == 0:
            if is_default_model or model_url:
                selected_url = model_url or DEFAULT_MODEL_URL
                if not selected_url.startswith("https://"):
                    raise RuntimeError("URL модели должен использовать защищённый протокол HTTPS.")
                download_model(selected_url, model_path)
            else:
                raise RuntimeError(
                    f"Файл модели не найден: {model_path}. Укажите существующий "
                    "GGUF-файл или задайте LOCAL_LLM_MODEL_URL для загрузки."
                )
        else:
            logger.info(
                "Модель найдена: path=%s size=%s bytes",
                model_path,
                model_path.stat().st_size,
            )

        gpu_layers = "auto" if devices else "0"
        logger.info(
            "Параметры запуска: model=%s context=%s threads=%s gpu_layers=%s",
            model_path,
            next(
                (
                    value.split("=", 1)[1]
                    for value in assistant_args
                    if value.startswith("--context-size=")
                ),
                next(
                    (
                        assistant_args[index + 1]
                        for index, value in enumerate(assistant_args[:-1])
                        if value == "--context-size"
                    ),
                    "8192 (default)",
                ),
            ),
            profile.cpu_threads,
            gpu_layers,
        )
        _save_profile(
            profile,
            model_path,
            gpu_layers,
            devices,
            server,
            installation,
        )
        print(
            f"Оборудование: {profile.os_name}/{profile.architecture}, "
            f"CPU-потоков: {profile.cpu_threads}, "
            f"RAM: {profile.ram_bytes // 1024**3 if profile.ram_bytes else 'не определена'} ГБ, "
            f"GPU: {', '.join(str(gpu['name']) for gpu in profile.gpus) or 'не обнаружена'}, "
            f"llama.cpp: {'GPU ' + ', '.join(devices) if devices else 'CPU'}",
            flush=True,
        )

        if launcher_args.model:
            assistant_args = ["--model", str(model_path), *assistant_args]
        elif not any(arg == "--model" or arg.startswith("--model=") for arg in assistant_args):
            assistant_args.extend(["--model", str(model_path)])
        if (
            "--terminal" not in assistant_args
            and "--defer-model-load" not in assistant_args
        ):
            assistant_args.append("--defer-model-load")
        if not any(arg == "--threads" or arg.startswith("--threads=") for arg in assistant_args):
            assistant_args.extend(["--threads", str(profile.cpu_threads)])
        if not any(
            arg == "--gpu-layers" or arg.startswith("--gpu-layers=")
            for arg in assistant_args
        ):
            assistant_args.extend(["--gpu-layers", gpu_layers])
        if not any(
            arg == "--max-tokens" or arg.startswith("--max-tokens=")
            for arg in assistant_args
        ):
            assistant_args.extend(
                ["--max-tokens", str(DEFAULT_ASSISTANT_MAX_TOKENS)]
            )

        if IS_FROZEN:
            print("[ЭТАП] Запуск веб-интерфейса", flush=True)
            import assistant

            return assistant.main(assistant_args)

        print("[ЭТАП] Запуск веб-интерфейса", flush=True)
        command = [
            str(_venv_python()),
            str(RESOURCE_ROOT / "assistant.py"),
            *assistant_args,
        ]
        return _call_assistant(command)
    except (OSError, RuntimeError) as error:
        logger.exception("Подготовка запуска завершилась ошибкой.")
        print(f"Ошибка подготовки запуска: {error}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
