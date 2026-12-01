#!/usr/bin/env python3
"""Exercise local chat concurrency, SSE disconnect handling, and generation lock."""

from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor, as_completed
import json
import sys
import threading
import time
import uuid

if __package__:
    from .perf_common import (
        drain_sse,
        get_json,
        parse_local_url,
        post_chat,
        read_sse_event,
    )
else:
    from perf_common import (
        drain_sse,
        get_json,
        parse_local_url,
        post_chat,
        read_sse_event,
    )


DEFAULT_PROMPT = (
    "Подробно объясни, как организовать безопасную обработку пользовательских "
    "документов в локальной системе, с конкретным пошаговым планом."
)
DEFAULT_READY_TIMEOUT = 330.0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Проверка локального chat API, конкурентного generation-lock и SSE."
    )
    parser.add_argument(
        "--base-url",
        default="http://127.0.0.1:5000",
        help="URL локального веб-чата (по умолчанию localhost:5000).",
    )
    parser.add_argument(
        "--contenders",
        type=int,
        default=3,
        help="Число параллельных запросов при занятом lock (1-4).",
    )
    parser.add_argument("--timeout", type=float, default=120.0)
    parser.add_argument(
        "--ready-timeout",
        type=float,
        default=DEFAULT_READY_TIMEOUT,
        help="Сколько ждать готовности модели (по умолчанию 330 секунд).",
    )
    parser.add_argument("--prompt", default=DEFAULT_PROMPT)
    return parser


def contender_request(
    base_url: str,
    prompt: str,
    timeout: float,
    barrier: threading.Barrier,
) -> dict[str, object]:
    barrier.wait(timeout=timeout)
    started = time.monotonic()
    connection, response = post_chat(
        base_url,
        prompt,
        timeout=timeout,
        turn_id=str(uuid.uuid4()),
    )
    try:
        body = response.read()
        return {
            "status": response.status,
            "elapsed_seconds": round(time.monotonic() - started, 3),
            "body": body.decode("utf-8", errors="replace")[:500],
        }
    finally:
        connection.close()


def wait_for_generation_state(
    base_url: str,
    *,
    expected: bool,
    timeout: float,
) -> bool:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        status, payload = get_json(base_url, "/api/status", timeout=5)
        if status == 200 and payload.get("generating") is expected:
            return True
        time.sleep(0.1)
    return False


def wait_for_model_ready(
    base_url: str,
    *,
    timeout: float,
    poll_interval: float = 2.0,
) -> dict[str, object]:
    deadline = time.monotonic() + timeout
    next_progress = time.monotonic() + 15
    last_payload: dict[str, object] = {}
    while True:
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            detail = last_payload.get("error") or last_payload.get("status", "unknown")
            raise RuntimeError(
                f"Модель не стала готова за {timeout:g} секунд: {detail}"
            )
        status_code, last_payload = get_json(
            base_url,
            "/api/status",
            timeout=min(5, remaining),
        )
        if status_code != 200:
            raise RuntimeError(
                f"Проверка API завершилась HTTP {status_code}: {last_payload}"
            )
        state = last_payload.get("status")
        if state == "ready":
            return last_payload
        if state != "loading":
            detail = last_payload.get("error") or f"статус {state}"
            raise RuntimeError(f"Модель не загрузилась: {detail}")
        now = time.monotonic()
        if now >= next_progress:
            elapsed = round(timeout - max(0, deadline - now))
            print(
                f"[load-test] модель загружается ({elapsed} сек.)",
                file=sys.stderr,
                flush=True,
            )
            next_progress = now + 15
        time.sleep(min(poll_interval, max(0, deadline - time.monotonic())))


def run_load_test(
    base_url: str,
    *,
    contenders: int,
    timeout: float,
    ready_timeout: float,
    prompt: str,
) -> dict[str, object]:
    parse_local_url(base_url)
    status_payload = wait_for_model_ready(base_url, timeout=ready_timeout)

    started = time.monotonic()
    leader_connection, leader_response = post_chat(
        base_url,
        prompt,
        timeout=timeout,
        turn_id=f"load-disconnect-{uuid.uuid4()}",
    )
    result: dict[str, object] = {
        "base_url": base_url,
        "leader_http_status": leader_response.status,
        "contenders": [],
        "sse_disconnect": "not_started",
        "generation_lock_released": False,
        "lock_reuse_http_status": None,
    }

    try:
        if leader_response.status != 200:
            body = leader_response.read().decode("utf-8", errors="replace")
            raise RuntimeError(
                f"Не удалось открыть SSE-поток: HTTP {leader_response.status}: {body}"
            )
        if leader_connection.sock is not None:
            leader_connection.sock.settimeout(timeout)
        if not wait_for_generation_state(
            base_url,
            expected=True,
            timeout=min(timeout, 10),
        ):
            raise RuntimeError(
                "Сервер не сообщил generating=true после начала лидирующего запроса."
            )

        first_event = read_sse_event(leader_response)
        if first_event is None or first_event.get("type") != "token":
            raise RuntimeError(
                f"Поток завершился до первого токена: {first_event!r}"
            )
        result["first_token_received"] = True

        barrier = threading.Barrier(contenders)
        contender_results = []
        with ThreadPoolExecutor(max_workers=contenders) as executor:
            futures = [
                executor.submit(
                    contender_request,
                    base_url,
                    prompt,
                    timeout,
                    barrier,
                )
                for _ in range(contenders)
            ]
            for future in as_completed(futures, timeout=timeout):
                contender_results.append(future.result())
        result["contenders"] = contender_results
        result["all_contenders_rejected_by_lock"] = all(
            item["status"] == 409 for item in contender_results
        )

        leader_response.close()
        leader_connection.close()
        result["sse_disconnect"] = "client_closed_after_first_token"

        released = wait_for_generation_state(
            base_url,
            expected=False,
            timeout=min(timeout, 20),
        )
        result["generation_lock_released"] = released
        if not released:
            raise RuntimeError(
                "generation-lock не освободился после закрытия SSE-соединения."
            )

        retry_connection, retry_response = post_chat(
            base_url,
            prompt,
            timeout=timeout,
            turn_id=f"load-lock-reuse-{uuid.uuid4()}",
        )
        try:
            result["lock_reuse_http_status"] = retry_response.status
            if retry_response.status == 200:
                _, terminal_status = drain_sse(retry_response)
                result["lock_reuse_terminal"] = terminal_status
            else:
                result["lock_reuse_error"] = retry_response.read().decode(
                    "utf-8",
                    errors="replace",
                )[:500]
        finally:
            retry_connection.close()
    finally:
        leader_response.close()
        leader_connection.close()

    result["elapsed_seconds"] = round(time.monotonic() - started, 3)
    return result


def main() -> int:
    parser = build_parser()
    args = parser.parse_args()
    if not 1 <= args.contenders <= 4:
        parser.error("--contenders должен быть в диапазоне от 1 до 4.")
    if args.timeout <= 0:
        parser.error("--timeout должен быть положительным.")
    if args.ready_timeout <= 0:
        parser.error("--ready-timeout должен быть положительным.")
    if not args.prompt.strip():
        parser.error("--prompt не должен быть пустым.")
    try:
        result = run_load_test(
            args.base_url,
            contenders=args.contenders,
            timeout=args.timeout,
            ready_timeout=args.ready_timeout,
            prompt=args.prompt,
        )
    except Exception as error:
        print(json.dumps({"ok": False, "error": str(error)}, ensure_ascii=False))
        return 1

    checks_passed = (
        result.get("all_contenders_rejected_by_lock") is True
        and result.get("generation_lock_released") is True
        and result.get("lock_reuse_http_status") == 200
        and result.get("lock_reuse_terminal") == "completed"
    )
    result["ok"] = checks_passed
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0 if checks_passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
