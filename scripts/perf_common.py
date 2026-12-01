from __future__ import annotations

import http.client
import ipaddress
import json
import math
import os
from pathlib import Path
import re
import subprocess
from urllib.parse import urlsplit


def parse_local_url(base_url: str):
    parsed = urlsplit(base_url)
    if parsed.scheme not in {"http", "https"} or not parsed.hostname:
        raise ValueError("Укажите URL веб-чата с протоколом http:// или https://.")
    if parsed.username or parsed.password or parsed.query or parsed.fragment:
        raise ValueError("URL не должен содержать учетные данные, query или fragment.")
    hostname = parsed.hostname
    try:
        is_loopback = ipaddress.ip_address(hostname).is_loopback
    except ValueError:
        is_loopback = hostname.lower() == "localhost"
    if not is_loopback:
        raise ValueError("Нагрузочные и resource-тесты разрешены только на localhost.")
    try:
        port = parsed.port or (443 if parsed.scheme == "https" else 80)
    except ValueError as error:
        raise ValueError("Некорректный порт в URL.") from error
    prefix = parsed.path.rstrip("/")
    return parsed.scheme, hostname, port, prefix


def make_connection(base_url: str, timeout: float):
    scheme, hostname, port, _ = parse_local_url(base_url)
    if scheme == "https":
        return http.client.HTTPSConnection(hostname, port, timeout=timeout)
    return http.client.HTTPConnection(hostname, port, timeout=timeout)


def request_path(base_url: str, path: str) -> str:
    _, _, _, prefix = parse_local_url(base_url)
    return f"{prefix}{path}"


def auth_headers() -> dict[str, str]:
    token = os.environ.get("ASSISTANT_API_TOKEN", "")
    return {"Authorization": f"Bearer {token}"} if token else {}


def post_chat(
    base_url: str,
    prompt: str,
    *,
    timeout: float,
    turn_id: str,
):
    connection = make_connection(base_url, timeout)
    payload = json.dumps(
        {
            "message": prompt,
            "history": [],
            "turn_id": turn_id,
        },
        ensure_ascii=False,
    ).encode("utf-8")
    headers = {
        "Content-Type": "application/json",
        "Accept": "text/event-stream",
        **auth_headers(),
    }
    try:
        connection.request(
            "POST",
            request_path(base_url, "/api/chat"),
            body=payload,
            headers=headers,
        )
        response = connection.getresponse()
        return connection, response
    except Exception:
        connection.close()
        raise


def get_json(
    base_url: str,
    path: str,
    *,
    timeout: float,
) -> tuple[int, dict[str, object]]:
    connection = make_connection(base_url, timeout)
    try:
        connection.request(
            "GET",
            request_path(base_url, path),
            headers=auth_headers(),
        )
        response = connection.getresponse()
        body = response.read()
        try:
            payload = json.loads(body)
        except (json.JSONDecodeError, UnicodeDecodeError):
            payload = {}
        return response.status, payload if isinstance(payload, dict) else {}
    finally:
        connection.close()


def read_sse_event(response) -> dict[str, object] | None:
    while True:
        line = response.readline()
        if not line:
            return None
        if not line.startswith(b"data:"):
            continue
        try:
            event = json.loads(line[5:].strip())
        except (json.JSONDecodeError, UnicodeDecodeError):
            continue
        if isinstance(event, dict):
            return event


def drain_sse(response) -> tuple[str, str]:
    text_parts: list[str] = []
    status = ""
    error = ""
    while True:
        event = read_sse_event(response)
        if event is None:
            break
        if event.get("type") == "token":
            text = event.get("text")
            if isinstance(text, str):
                text_parts.append(text)
        elif event.get("type") == "error":
            error = str(event.get("error", "ошибка генерации"))
        elif event.get("type") == "done":
            status = str(event.get("status", ""))
            error = str(event.get("error", error))
            break
    return "".join(text_parts), error or status


def estimate_tokens(text: str) -> int:
    if not text:
        return 0
    characters = len(text)
    words = len(re.findall(r"\w+|[^\w\s]", text, flags=re.UNICODE))
    return max(1, math.ceil(characters / 4), math.ceil(words * 1.5))


def read_system_memory() -> dict[str, int] | None:
    meminfo = Path("/proc/meminfo")
    try:
        fields = {}
        for line in meminfo.read_text(encoding="ascii").splitlines():
            key, value = line.split(":", 1)
            fields[key] = int(value.strip().split()[0])
        total_kb = fields["MemTotal"]
        available_kb = fields["MemAvailable"]
    except (OSError, KeyError, ValueError, IndexError):
        return None
    return {
        "used_mb": round((total_kb - available_kb) / 1024),
        "total_mb": round(total_kb / 1024),
    }


def read_nvidia_vram() -> dict[str, int] | None:
    try:
        result = subprocess.run(
            [
                "nvidia-smi",
                "--query-gpu=memory.used,memory.total",
                "--format=csv,noheader,nounits",
            ],
            check=True,
            capture_output=True,
            text=True,
            timeout=3,
        )
    except (FileNotFoundError, subprocess.SubprocessError):
        return None
    devices = []
    for line in result.stdout.splitlines():
        try:
            used, total = (int(value.strip()) for value in line.split(",", 1))
        except (ValueError, TypeError):
            continue
        devices.append((used, total))
    if not devices:
        return None
    return {
        "used_mb": sum(item[0] for item in devices),
        "total_mb": sum(item[1] for item in devices),
    }


def read_amd_vram() -> dict[str, int] | None:
    devices = []
    for used_path in Path("/sys/class/drm").glob("card*/device/mem_info_vram_used"):
        total_path = used_path.with_name("mem_info_vram_total")
        try:
            used = int(used_path.read_text(encoding="ascii").strip())
            total = int(total_path.read_text(encoding="ascii").strip())
        except (OSError, ValueError):
            continue
        devices.append((used, total))
    if not devices:
        return None
    return {
        "used_mb": round(sum(item[0] for item in devices) / (1024 * 1024)),
        "total_mb": round(sum(item[1] for item in devices) / (1024 * 1024)),
    }


def read_vram() -> dict[str, object]:
    nvidia = read_nvidia_vram()
    if nvidia is not None:
        return {"source": "nvidia-smi", **nvidia}
    amd = read_amd_vram()
    if amd is not None:
        return {"source": "AMD DRM sysfs", **amd}
    return {"source": None, "used_mb": None, "total_mb": None}


def snapshot_resources(base_url: str, timeout: float) -> dict[str, object]:
    snapshot: dict[str, object] = {
        "ram": read_system_memory(),
        "vram": read_vram(),
        "server": None,
    }
    try:
        status, payload = get_json(base_url, "/api/status", timeout=timeout)
    except (OSError, http.client.HTTPException, ValueError):
        return snapshot
    if status == 200:
        resources = payload.get("resources")
        snapshot["server"] = resources if isinstance(resources, dict) else None
    return snapshot
