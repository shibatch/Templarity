#!/usr/bin/python3
"""Execution-backed private worker fault peer for T4.5.7 qualification."""

from __future__ import annotations

import fcntl
import json
import os
from pathlib import Path
import select
import struct
import sys
import threading
import time
from typing import Any, BinaryIO


PROTOCOL = "templarity-private-pipe-v0.2.1"
SELF_TEST = "5ea8ddd371ff8f43215d5243da3b087bd4380c48d12e0f78ec170cd01f23d1f4"
ROOT = Path(__file__).resolve().parent.parent
MODE = (ROOT / "mode.txt").read_text(encoding="utf-8").strip()
LOG = ROOT / "events.jsonl"
COUNTER = ROOT / "generation.txt"


def next_generation() -> int:
    with COUNTER.open("a+", encoding="ascii") as stream:
        fcntl.flock(stream.fileno(), fcntl.LOCK_EX)
        stream.seek(0)
        current = int(stream.read() or "0") + 1
        stream.seek(0)
        stream.truncate()
        stream.write(str(current))
        stream.flush()
        os.fsync(stream.fileno())
        return current


GENERATION = next_generation()
ACTIVE_MODE = (MODE.removeprefix("first-") if GENERATION == 1 else "normal") \
    if MODE.startswith("first-") else MODE


def event(name: str, **fields: Any) -> None:
    value = {"event": name, "generation": GENERATION, "pid": os.getpid(), **fields}
    encoded = json.dumps(value, sort_keys=True, separators=(",", ":")) + "\n"
    descriptor = os.open(LOG, os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o600)
    try:
        os.write(descriptor, encoded.encode("utf-8"))
    finally:
        os.close(descriptor)


def read_exact(stream: BinaryIO, size: int) -> bytes:
    value = bytearray()
    while len(value) != size:
        part = stream.read(size - len(value))
        if not part:
            raise EOFError
        value.extend(part)
    return bytes(value)


def receive(stream: BinaryIO) -> tuple[dict[str, Any], int]:
    prefix = read_exact(stream, 4)
    size = struct.unpack("<I", prefix)[0]
    payload = read_exact(stream, size)
    return json.loads(payload.decode("utf-8")), size + 4


def send_bytes(stream: BinaryIO, payload: bytes) -> None:
    stream.write(struct.pack("<I", len(payload)))
    stream.write(payload)
    stream.flush()


def send(stream: BinaryIO, value: dict[str, Any]) -> None:
    send_bytes(stream, json.dumps(value, ensure_ascii=False, sort_keys=True,
                                  separators=(",", ":")).encode("utf-8"))


def pause_forever() -> None:
    while True:
        time.sleep(3600)


def start_control_eof_watch(source: BinaryIO) -> None:
    descriptor = os.dup(source.fileno())

    def watch() -> None:
        poller = select.poll()
        poller.register(descriptor, select.POLLHUP | select.POLLERR | select.POLLNVAL)
        while True:
            for _, observed in poller.poll():
                if observed & (select.POLLHUP | select.POLLERR | select.POLLNVAL):
                    os._exit(0)

    threading.Thread(target=watch, name="qualification-control-eof", daemon=True).start()


def success(request_id: int, operation_id: str, rendered: str = "ok") -> dict[str, Any]:
    return {
        "message": "success",
        "protocol": PROTOCOL,
        "request_id": request_id,
        "operation_id": operation_id,
        "rendered_utf8": rendered,
        "generation_spans": [],
    }


def main() -> int:
    event("exec", argv=sys.argv[1:])
    source = sys.stdin.buffer
    sink = sys.stdout.buffer
    if ACTIVE_MODE != "shutdown-ack-hang":
        start_control_eof_watch(source)
    if ACTIVE_MODE == "startup-hang":
        event("startup_blocked")
        pause_forever()
    try:
        hello, _ = receive(source)
    except EOFError:
        event("control_eof", phase="hello")
        return 0
    event("hello_received")
    if ACTIVE_MODE == "handshake-eof":
        return 2
    if ACTIVE_MODE == "handshake-malformed":
        send(sink, {"message": "hello", "protocol": "wrong"})
        return 2
    if ACTIVE_MODE == "handshake-duplicate":
        payload = (
            b'{"message":"hello","message":"hello","protocol":"' +
            PROTOCOL.encode() + b'","nonce":"' + str(hello.get("nonce", "")).encode() +
            b'","worker_implementation":"templarity-worker-v0.2-jinja",'
            b'"self_test":"' + SELF_TEST.encode() + b'"}'
        )
        send_bytes(sink, payload)
        return 2
    if ACTIVE_MODE == "handshake-hang":
        event("handshake_blocked")
        pause_forever()
    send(
        sink,
        {
            "message": "hello",
            "protocol": PROTOCOL,
            "nonce": hello.get("nonce"),
            "worker_implementation": "templarity-worker-v0.2-jinja",
            "self_test": SELF_TEST,
        },
    )
    event("handshake_sent")
    if ACTIVE_MODE == "exit-before-request":
        return 3
    if ACTIVE_MODE == "request-write-hang":
        event("request_read_blocked")
        pause_forever()
    if ACTIVE_MODE == "partial-request-exit":
        prefix = read_exact(source, 4)
        size = struct.unpack("<I", prefix)[0]
        portion = read_exact(source, min(size, 4096))
        event("partial_request", frame_size=size, bytes_read=len(portion))
        return 3

    while True:
        try:
            value, frame_bytes = receive(source)
        except EOFError:
            event("control_eof", phase="ready")
            return 0
        if value.get("message") == "shutdown":
            event("shutdown_received")
            if ACTIVE_MODE == "shutdown-eof":
                return 4
            if ACTIVE_MODE == "shutdown-malformed":
                send(sink, {"message": "shutdown", "protocol": "wrong"})
                return 4
            if ACTIVE_MODE == "shutdown-ignored":
                event("shutdown_blocked")
                pause_forever()
            if ACTIVE_MODE == "shutdown-ack-hang":
                send(sink, {"message": "shutdown", "protocol": PROTOCOL})
                event("shutdown_ack_sent")
                pause_forever()
            send(sink, {"message": "shutdown", "protocol": PROTOCOL})
            event("shutdown_ack_sent")
            return 0

        request_id = value.get("request_id")
        request = value.get("request", {})
        operation_id = request.get("operation_id", "")
        event(
            "request_received",
            request_id=request_id,
            operation_id=operation_id,
            frame_bytes=frame_bytes,
        )
        if ACTIVE_MODE == "response-eof":
            return 5
        if ACTIVE_MODE == "response-prefix-eof":
            sink.write(b"\x20\x00")
            sink.flush()
            return 5
        if ACTIVE_MODE == "response-payload-eof":
            sink.write(struct.pack("<I", 128) + b'{"message":"success"')
            sink.flush()
            return 5
        if ACTIVE_MODE == "response-hang":
            event("response_blocked", operation_id=operation_id)
            pause_forever()
        if ACTIVE_MODE == "response-gated":
            event("response_blocked", operation_id=operation_id)
            while not (ROOT / "release-response").exists():
                time.sleep(0.005)
        if ACTIVE_MODE == "response-malformed":
            send_bytes(sink, b"{")
            return 5
        if ACTIVE_MODE == "response-oversized":
            sink.write(struct.pack("<I", 50_677_405))
            sink.flush()
            return 5
        if ACTIVE_MODE == "response-duplicate":
            payload = json.dumps(success(request_id, operation_id), separators=(",", ":"))
            payload = payload.replace('{"message":"success",',
                                      '{"message":"success","message":"success",', 1)
            send_bytes(sink, payload.encode())
            return 5
        if ACTIVE_MODE == "response-stale":
            send(sink, success(0, operation_id))
            return 5
        if ACTIVE_MODE == "response-mismatched":
            send(sink, success(request_id, operation_id + "-wrong"))
            return 5
        if ACTIVE_MODE == "response-invalid-span":
            response = success(request_id, operation_id, "x")
            response["generation_spans"] = [{"start_byte": 1, "end_byte": 0}]
            send(sink, response)
            return 5
        if ACTIVE_MODE == "stderr-continuous":
            chunk = b"x" * 4096
            for _ in range(256):
                os.write(sys.stderr.fileno(), chunk)
            event("stderr_written", bytes=1_048_576)
        send(sink, success(request_id, operation_id, operation_id))
        event("response_sent", request_id=request_id, operation_id=operation_id)
        if ACTIVE_MODE == "response-then-exit":
            return 0


if __name__ == "__main__":
    raise SystemExit(main())
