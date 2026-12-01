#!/usr/bin/env python3
"""Sample RAM/VRAM while measuring local chat generation throughput."""

from __future__ import annotations

import argparse
import json
import threading
import time
import uuid

if __package__:
    from .perf_common import (
        estimate_tokens,
        get_json,
        parse_local_url,
        post_chat,
        read_sse_event,
        snapshot_resources,
    )
else:
    from perf_common import (
        estimate_tokens,
        get_json,
        parse_local_url,
        post_chat,
        read_sse_event,
        snapshot_resources,
    )


DEFAULT_PROMPT = "Кратко опиши три практических способа улучшить надёжность локального AI-сервиса."


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Измерить RAM/VRAM и оценочную скорость генерации локальной модели."
    )
    parser.add_argument(
        "--base-url",
        default="http://127.0.0.1:5000",
        help="URL локального веб-чата (по умолчанию localhost:5000).",
    )
    parser.add_argument("--prompt", default=DEFAULT_PROMPT)
    parser.add_argument("--timeout", type=float, default=180.0)
    parser.add_argument(
        "--interval",
        type=float,
        default=1.0,
        help="Интервал замера ресурсов в секундах (0.2-10).",
    )
    return parser


def _metric_values(samples, key: str, field: str) -> list[float]:
    values = []
    for sample in samples:
        item = sample.get(key)
        if isinstance(item, dict):
            value = item.get(field)
            if isinstance(value, (int, float)):
                values.append(float(value))
    return values


def _summarize_memory(samples, key: str) -> dict[str, float | None]:
    used = _metric_values(samples, key, "used_mb")
    total = _metric_values(samples, key, "total_mb")
    return {
        "peak_used_mb": max(used) if used else None,
        "total_mb": max(total) if total else None,
    }


def run_measurement(
    base_url: str,
    *,
    prompt: str,
    timeout: float,
    interval: float,
) -> dict[str, object]:
    parse_local_url(base_url)
    status_code, status_payload = get_json(
        base_url,
        "/api/status",
        timeout=min(timeout, 10),
    )
    if status_code != 200:
        raise RuntimeError(
            f"Проверка API завершилась HTTP {status_code}: {status_payload}"
        )
    if status_payload.get("status") != "ready":
        raise RuntimeError(
            f"Модель не готова: {status_payload.get('error') or status_payload.get('status')}"
        )

    samples = [snapshot_resources(base_url, min(timeout, 5))]
    stop_sampling = threading.Event()

    def sample_loop() -> None:
        while not stop_sampling.wait(interval):
            samples.append(snapshot_resources(base_url, min(timeout, 5)))

    sampler = threading.Thread(
        target=sample_loop,
        name="resource-sampler",
        daemon=True,
    )
    sampler.start()

    request_started = time.monotonic()
    first_token_at: float | None = None
    response_text = ""
    terminal_status = ""
    error = ""
    connection = None
    try:
        connection, response = post_chat(
            base_url,
            prompt,
            timeout=timeout,
            turn_id=f"resource-measure-{uuid.uuid4()}",
        )
        if response.status != 200:
            body = response.read().decode("utf-8", errors="replace")
            raise RuntimeError(f"Chat API вернул HTTP {response.status}: {body}")
        if connection.sock is not None:
            connection.sock.settimeout(timeout)
        parts = []
        while True:
            event = read_sse_event(response)
            if event is None:
                break
            if event.get("type") == "token":
                if first_token_at is None:
                    first_token_at = time.monotonic()
                text = event.get("text")
                if isinstance(text, str):
                    parts.append(text)
            elif event.get("type") == "error":
                error = str(event.get("error", "ошибка генерации"))
            elif event.get("type") == "done":
                terminal_status = str(event.get("status", ""))
                error = str(event.get("error", error))
                break
        response_text = "".join(parts)
    finally:
        if connection is not None:
            connection.close()
        stop_sampling.set()
        sampler.join(timeout=max(1.0, interval * 2))
    completed_at = time.monotonic()
    samples.append(snapshot_resources(base_url, min(timeout, 5)))

    generation_seconds = (
        completed_at - first_token_at if first_token_at is not None else 0.0
    )
    estimated_tokens = estimate_tokens(response_text)
    ram = _summarize_memory(samples, "ram")
    vram = _summarize_memory(samples, "vram")
    server_memory = []
    server_cpu = []
    for sample in samples:
        server = sample.get("server")
        if not isinstance(server, dict):
            continue
        for field in ("memory_used_mb", "memory_total_mb", "cpu_percent"):
            value = server.get(field)
            if isinstance(value, (int, float)):
                server_memory.append((field, float(value)))
    for sample in samples:
        server = sample.get("server")
        if isinstance(server, dict) and isinstance(
            server.get("cpu_percent"), (int, float)
        ):
            server_cpu.append(float(server["cpu_percent"]))

    metrics: dict[str, object] = {
        "base_url": base_url,
        "model": status_payload.get("model"),
        "configured_max_tokens": status_payload.get("max_tokens"),
        "terminal_status": terminal_status,
        "error": error,
        "response_characters": len(response_text),
        "estimated_output_tokens": estimated_tokens,
        "generation_seconds_after_first_token": round(generation_seconds, 3),
        "estimated_tokens_per_second": (
            round(estimated_tokens / generation_seconds, 2)
            if generation_seconds > 0
            else None
        ),
        "time_to_first_token_seconds": (
            round(first_token_at - request_started, 3)
            if first_token_at is not None
            else None
        ),
        "resource_samples": len(samples),
        "system_ram": ram,
        "vram": vram,
        "vram_source": next(
            (
                sample["vram"].get("source")
                for sample in samples
                if isinstance(sample.get("vram"), dict)
                and sample["vram"].get("source")
            ),
            None,
        ),
        "server_peak_cpu_percent": max(server_cpu) if server_cpu else None,
        "server_peak_memory_used_mb": max(
            (
                value
                for field, value in server_memory
                if field == "memory_used_mb"
            ),
            default=None,
        ),
        "server_memory_total_mb": max(
            (
                value
                for field, value in server_memory
                if field == "memory_total_mb"
            ),
            default=None,
        ),
    }
    if terminal_status != "completed":
        raise RuntimeError(
            f"Генерация завершилась со статусом {terminal_status or 'unknown'}: "
            f"{error or 'терминальное событие не получено'}; "
            f"измерения: {json.dumps(metrics, ensure_ascii=False)}"
        )
    return metrics


def main() -> int:
    parser = build_parser()
    args = parser.parse_args()
    if args.timeout <= 0:
        parser.error("--timeout должен быть положительным.")
    if not 0.2 <= args.interval <= 10:
        parser.error("--interval должен быть в диапазоне от 0.2 до 10 секунд.")
    if not args.prompt.strip():
        parser.error("--prompt не должен быть пустым.")
    try:
        metrics = run_measurement(
            args.base_url,
            prompt=args.prompt,
            timeout=args.timeout,
            interval=args.interval,
        )
    except Exception as error:
        print(json.dumps({"ok": False, "error": str(error)}, ensure_ascii=False))
        return 1
    metrics["ok"] = True
    print(json.dumps(metrics, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
