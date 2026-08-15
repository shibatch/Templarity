"""Private pipe entry point for the ABI v0.2 Jinja fallback.

The protocol is intentionally not a public compatibility surface.  It is a
closed, length-prefixed exchange over inherited standard-input/output pipes.
"""

from __future__ import annotations

import hashlib
import json
import os
import select
import struct
import sys
import threading
import time
from typing import Any, BinaryIO

from .engine import LogicalFailure, render_python_request


PROTOCOL = "templarity-private-pipe-v0.2.1"
WORKER_IMPLEMENTATION = "templarity-worker-v0.2-jinja"
RENDERED_UTF8_MAXIMUM = 8 * 1024 * 1024
GENERATION_SPAN_MAXIMUM = 8192
JSON_WORST_ESCAPED_BYTE = 6
OPERATION_ID_MAXIMUM = 256
MAXIMUM_SPAN_OBJECT_BYTES = 41
MAXIMUM_SUCCESS_FIXED_BYTES = 157
MAXIMUM_FRAME_BYTES = (
    MAXIMUM_SUCCESS_FIXED_BYTES
    + JSON_WORST_ESCAPED_BYTE * OPERATION_ID_MAXIMUM
    + JSON_WORST_ESCAPED_BYTE * RENDERED_UTF8_MAXIMUM
    + GENERATION_SPAN_MAXIMUM * MAXIMUM_SPAN_OBJECT_BYTES
    + GENERATION_SPAN_MAXIMUM
    - 1
)
assert MAXIMUM_FRAME_BYTES == 50_677_404
LIMITS = {
    "raw_context_json": 1048576,
    "json_depth": 64,
    "json_nodes": 100000,
    "object_members": 16384,
    "object_members_total": 65536,
    "array_items": 65536,
    "array_items_total": 99994,
    "object_key": 1024,
    "string_value": 262144,
    "number_token": 768,
    "operation_id": 256,
    "tokenizer_identity": 512,
    "continuation_field_name": 1024,
    "template_source": 524288,
    "template_member_name": 256,
    "template_members": 64,
    "template_sources_total": 2097152,
    "template_ast_nodes": 200000,
    "include_inheritance_depth": 32,
    "loop_iterations": 100000,
    "range_items": 100000,
    "macro_template_recursion": 128,
    "generation_regions": 8192,
    "rendered_utf8": 8388608,
    "diagnostic_utf8": 4096,
    "operation_timeout": 600000,
}


class ProtocolError(Exception):
    """A private framing, decoding, or sequencing failure."""


def _start_control_eof_watch(source: BinaryIO) -> None:
    descriptor = os.dup(source.fileno())

    def watch() -> None:
        poller = select.poll()
        poller.register(descriptor, select.POLLHUP | select.POLLERR | select.POLLNVAL)
        try:
            while True:
                for _, observed in poller.poll():
                    if observed & (select.POLLHUP | select.POLLERR | select.POLLNVAL):
                        os._exit(0)
        finally:
            os.close(descriptor)

    threading.Thread(target=watch, name="templarity-control-eof", daemon=True).start()


def _pairs(items: list[tuple[str, Any]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for name, value in items:
        if name in result:
            raise ProtocolError("duplicate member")
        result[name] = value
    return result


def _integer(token: str) -> int:
    if token == "-0" or (token.startswith("0") and token != "0") or token.startswith("-0"):
        raise ProtocolError("non-canonical integer")
    return int(token)


def _strict_json(data: bytes) -> dict[str, Any]:
    if data.startswith(b"\xef\xbb\xbf"):
        raise ProtocolError("BOM")
    try:
        text = data.decode("utf-8", "strict")
    except UnicodeDecodeError as error:
        raise ProtocolError("UTF-8") from error
    try:
        value = json.loads(
            text,
            object_pairs_hook=_pairs,
            parse_int=_integer,
            parse_float=lambda _value: (_ for _ in ()).throw(ProtocolError("float")),
            parse_constant=lambda _value: (_ for _ in ()).throw(ProtocolError("constant")),
        )
    except ProtocolError:
        raise
    except (json.JSONDecodeError, RecursionError, ValueError) as error:
        raise ProtocolError("JSON") from error
    if type(value) is not dict:
        raise ProtocolError("top-level object")
    return value


def _exact(value: Any, names: set[str]) -> dict[str, Any]:
    if type(value) is not dict or set(value) != names:
        raise ProtocolError("closed object")
    return value


def _read_exact(stream: BinaryIO, size: int) -> bytes:
    value = bytearray()
    while len(value) != size:
        part = stream.read(size - len(value))
        if not part:
            raise EOFError
        value.extend(part)
    return bytes(value)


def _receive(stream: BinaryIO) -> dict[str, Any]:
    size = struct.unpack("<I", _read_exact(stream, 4))[0]
    if size > MAXIMUM_FRAME_BYTES:
        raise ProtocolError("frame bound")
    return _strict_json(_read_exact(stream, size))


def _send(stream: BinaryIO, value: dict[str, Any]) -> None:
    try:
        payload = json.dumps(
            value, ensure_ascii=False, allow_nan=False, separators=(",", ":")
        ).encode("utf-8")
    except (TypeError, ValueError, UnicodeError) as error:
        raise ProtocolError("response encoding") from error
    if len(payload) > MAXIMUM_FRAME_BYTES:
        raise ProtocolError("response frame bound")
    stream.write(struct.pack("<I", len(payload)))
    stream.write(payload)
    stream.flush()


def _bounded_diagnostic(value: str) -> str:
    encoded = value.encode("utf-8", "replace")
    if len(encoded) <= LIMITS["diagnostic_utf8"]:
        return value
    encoded = encoded[: LIMITS["diagnostic_utf8"]]
    while encoded:
        try:
            return encoded.decode("utf-8")
        except UnicodeDecodeError:
            encoded = encoded[:-1]
    return ""


def _hello(value: dict[str, Any]) -> tuple[str, str]:
    value = _exact(value, {"message", "protocol", "nonce"})
    if value["message"] != "hello" or value["protocol"] != PROTOCOL:
        raise ProtocolError("incompatible hello")
    nonce = value["nonce"]
    if (
        type(nonce) is not str
        or len(nonce) != 32
        or any(character not in "0123456789abcdef" for character in nonce)
    ):
        raise ProtocolError("nonce")
    self_test = hashlib.sha256(b"Templarity ABI v0.2 worker self-test").hexdigest()
    return nonce, self_test


def _request(value: dict[str, Any]) -> tuple[int, dict[str, Any], bytes, float]:
    value = _exact(
        value,
        {
            "message",
            "protocol",
            "request_id",
            "request",
            "context_json",
            "remaining_timeout_ms",
        },
    )
    if value["message"] != "render" or value["protocol"] != PROTOCOL:
        raise ProtocolError("render header")
    request_id = value["request_id"]
    remaining = value["remaining_timeout_ms"]
    request = value["request"]
    if (
        type(request_id) is not int
        or type(request_id) is bool
        or request_id < 1
        or request_id > (1 << 63) - 1
        or type(remaining) is not int
        or type(remaining) is bool
        or remaining < 0
        or remaining > LIMITS["operation_timeout"]
        or type(request) is not dict
        or type(value["context_json"]) is not str
    ):
        raise ProtocolError("render shape")
    _exact(
        request,
        {
            "operation_id",
            "template",
            "chat_options",
            "tokenization",
            "fallback_policy",
            "operation_timeout_ms",
        },
    )
    options = request["chat_options"]
    tokenization = request["tokenization"]
    timeout = request["operation_timeout_ms"]
    if (
        type(request["operation_id"]) is not str
        or type(options) is not dict
        or not set(options) <= {
            "add_generation_prompt",
            "continue_final_message",
            "track_generation",
        }
        or ("add_generation_prompt" in options and
            type(options["add_generation_prompt"]) not in {bool, type(None)})
        or ("continue_final_message" in options and
            type(options["continue_final_message"]) not in {bool, str, type(None)})
        or ("track_generation" in options and type(options["track_generation"]) is not bool)
        or type(tokenization) is not dict
        or set(tokenization) != {"tokenizer_identity", "add_special_tokens"}
        or type(tokenization["tokenizer_identity"]) is not str
        or type(tokenization["add_special_tokens"]) is not bool
        or request["fallback_policy"] != "AllowPython"
        or type(timeout) is not int
        or type(timeout) is bool
        or timeout < 0
        or timeout > LIMITS["operation_timeout"]
        or remaining > timeout
    ):
        raise ProtocolError("render request contract")
    context = value["context_json"].encode("utf-8")
    return request_id, request, context, time.monotonic() + remaining / 1000.0


def main() -> int:
    source = sys.stdin.buffer
    sink = sys.stdout.buffer
    _start_control_eof_watch(source)
    try:
        nonce, self_test = _hello(_receive(source))
        _send(
            sink,
            {
                "message": "hello",
                "protocol": PROTOCOL,
                "nonce": nonce,
                "worker_implementation": WORKER_IMPLEMENTATION,
                "self_test": self_test,
            },
        )
        last_request_id = 0
        while True:
            value = _receive(source)
            message = value.get("message")
            if message == "shutdown":
                _exact(value, {"message", "protocol"})
                if value["protocol"] != PROTOCOL:
                    raise ProtocolError("shutdown protocol")
                _send(sink, {"message": "shutdown", "protocol": PROTOCOL})
                return 0
            request_id, request, context, deadline = _request(value)
            if request_id <= last_request_id:
                raise ProtocolError("stale request")
            last_request_id = request_id
            operation_id = request.get("operation_id")
            if type(operation_id) is not str:
                raise ProtocolError("operation correlation")
            try:
                result = render_python_request(
                    request, context, LIMITS, deadline=deadline
                )
            except LogicalFailure as error:
                _send(
                    sink,
                    {
                        "message": "failure",
                        "protocol": PROTOCOL,
                        "request_id": request_id,
                        "operation_id": operation_id,
                        "category": error.category,
                        "detail": error.detail,
                        "diagnostic": None,
                    },
                )
                continue
            _send(
                sink,
                {
                    "message": "success",
                    "protocol": PROTOCOL,
                    "request_id": request_id,
                    "operation_id": operation_id,
                    "rendered_utf8": result["rendered_utf8"],
                    "generation_spans": result["generation_spans"],
                },
            )
    except EOFError:
        return 0
    except (ProtocolError, BrokenPipeError, OSError):
        return 2
    except Exception:
        return 3


if __name__ == "__main__":
    raise SystemExit(main())
