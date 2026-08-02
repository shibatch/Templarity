"""Shared bounded JSON, identity, path, and network helpers for T1.1."""

from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import socket
import stat
from typing import Any


ROOT = Path(__file__).resolve().parents[2]


class ContractError(ValueError):
    """A stable, path-free development-tool contract rejection."""


class _OpaqueJsonNumber:
    """A syntactically valid upstream JSON number that is not materialized."""

    __slots__ = ("lexeme",)

    def __init__(self, lexeme: str) -> None:
        self.lexeme = lexeme


def sha256_bytes(data: bytes) -> str:
    return "sha256:" + hashlib.sha256(data).hexdigest()


def read_bounded_file(path: Path, maximum: int) -> bytes:
    try:
        info = path.stat()
    except OSError as error:
        raise ContractError("evidence file unavailable") from error
    if not stat.S_ISREG(info.st_mode):
        raise ContractError("evidence path is not a regular file")
    if info.st_size > maximum:
        raise ContractError("file byte limit exceeded")
    try:
        data = path.read_bytes()
    except OSError as error:
        raise ContractError("evidence file unreadable") from error
    if len(data) != info.st_size:
        raise ContractError("file changed while reading")
    return data


def strict_utf8(data: bytes, *, allow_bom: bool = False) -> str:
    if not allow_bom and data.startswith(b"\xef\xbb\xbf"):
        raise ContractError("UTF-8 BOM is forbidden")
    try:
        text = data.decode("utf-8", errors="strict")
    except UnicodeDecodeError as error:
        raise ContractError("invalid UTF-8") from error
    if "\x00" in text:
        raise ContractError("embedded NUL is forbidden")
    return text


def _strict_pairs(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, value in pairs:
        if key in result:
            raise ContractError("duplicate JSON key")
        result[key] = value
    return result


def _precheck_json_nesting(text: str, maximum_depth: int) -> None:
    depth = 0
    in_string = False
    escaped = False
    for character in text:
        if in_string:
            if escaped:
                escaped = False
            elif character == "\\":
                escaped = True
            elif character == '"':
                in_string = False
        elif character == '"':
            in_string = True
        elif character in "[{":
            depth += 1
            if depth > maximum_depth:
                raise ContractError("JSON nesting limit exceeded")
        elif character in "]}":
            depth -= 1


def strict_json_bytes(
    data: bytes,
    *,
    maximum_depth: int | None = None,
    maximum_nodes: int | None = None,
    opaque_numbers: bool = False,
) -> Any:
    text = strict_utf8(data)
    if maximum_depth is not None:
        _precheck_json_nesting(text, maximum_depth)
    try:
        options: dict[str, Any] = {
            "object_pairs_hook": _strict_pairs,
            "parse_constant": lambda _value: (_ for _ in ()).throw(
                ContractError("non-finite JSON number")
            ),
        }
        if opaque_numbers:
            options.update(parse_int=_OpaqueJsonNumber, parse_float=_OpaqueJsonNumber)
        value = json.loads(text, **options)
    except ContractError:
        raise
    except (json.JSONDecodeError, UnicodeError, ValueError) as error:
        raise ContractError("invalid JSON") from error
    except RecursionError as error:
        raise ContractError("JSON nesting limit exceeded") from error
    if maximum_depth is not None or maximum_nodes is not None:
        checked_json_shape(
            value,
            maximum_depth=maximum_depth if maximum_depth is not None else 2**31 - 1,
            maximum_nodes=maximum_nodes if maximum_nodes is not None else 2**31 - 1,
            allow_opaque_numbers=opaque_numbers,
        )
    return value


def canonical_json_bytes(value: Any, *, newline: bool) -> bytes:
    try:
        encoded = json.dumps(
            value,
            ensure_ascii=False,
            allow_nan=False,
            sort_keys=True,
            separators=(",", ":"),
        ).encode("utf-8")
    except (TypeError, ValueError, UnicodeError) as error:
        raise ContractError("value is not canonical JSON") from error
    return encoded + (b"\n" if newline else b"")


def require_exact_keys(
    value: Any,
    required: set[str],
    optional: set[str] | frozenset[str] = frozenset(),
) -> dict[str, Any]:
    if not isinstance(value, dict):
        raise ContractError("expected JSON object")
    keys = set(value)
    if not required <= keys:
        raise ContractError("required field missing")
    if not keys <= required | optional:
        raise ContractError("unknown field")
    return value


def require_relative_file(root: Path, relative: Any) -> Path:
    if (
        not isinstance(relative, str)
        or not relative
        or "\x00" in relative
        or "\\" in relative
        or _utf8_length_exceeds(relative, 4096)
    ):
        raise ContractError("invalid repository-relative path")
    pure = PurePosixPath(relative)
    if (
        pure.is_absolute()
        or pure.as_posix() != relative
        or any(part in {"", ".", ".."} for part in pure.parts)
    ):
        raise ContractError("invalid repository-relative path")
    try:
        resolved_root = root.resolve(strict=True)
    except (OSError, ValueError) as error:
        raise ContractError("evidence root unavailable") from error
    try:
        candidate = (resolved_root / Path(*pure.parts)).resolve(strict=False)
    except (OSError, ValueError) as error:
        raise ContractError("invalid repository-relative path") from error
    if not candidate.is_relative_to(resolved_root):
        raise ContractError("path escapes evidence root")
    return candidate


def _utf8_length_exceeds(value: str, maximum: int) -> bool:
    try:
        return len(value.encode("utf-8")) > maximum
    except UnicodeEncodeError as error:
        raise ContractError("invalid repository-relative path") from error


def checked_json_shape(
    value: Any,
    *,
    maximum_depth: int,
    maximum_nodes: int,
    allow_opaque_numbers: bool = False,
) -> None:
    stack: list[tuple[Any, int]] = [(value, 1)]
    nodes = 0
    while stack:
        current, depth = stack.pop()
        nodes += 1
        if nodes > maximum_nodes:
            raise ContractError("JSON node limit exceeded")
        if depth > maximum_depth:
            raise ContractError("JSON nesting limit exceeded")
        if isinstance(current, dict):
            stack.extend((item, depth + 1) for item in current.values())
        elif isinstance(current, list):
            stack.extend((item, depth + 1) for item in current)
        elif isinstance(current, str):
            try:
                current.encode("utf-8")
            except UnicodeEncodeError as error:
                raise ContractError("decoded JSON string contains surrogate") from error
        elif isinstance(current, _OpaqueJsonNumber):
            if not allow_opaque_numbers:
                raise ContractError("unsupported JSON value")
        elif isinstance(current, float):
            raise ContractError("floating-point JSON values are forbidden")
        elif isinstance(current, int) and not isinstance(current, bool):
            if not -(2**63) <= current <= 2**63 - 1:
                raise ContractError("integer is outside signed 64-bit range")
        elif not isinstance(current, (str, int, bool, type(None))):
            raise ContractError("unsupported JSON value")


def reject_network(event: str, _arguments: tuple[object, ...]) -> None:
    if event.startswith("socket."):
        raise RuntimeError("network operation rejected")


def install_network_guard() -> None:
    import sys

    sys.addaudithook(reject_network)


def exercise_network_guard() -> bool:
    try:
        socket.socket()
    except RuntimeError as error:
        return str(error) == "network operation rejected"
    return False


def safe_unlink(path: Path) -> None:
    try:
        path.unlink()
    except FileNotFoundError:
        return
    except OSError as error:
        raise ContractError("partial publication cleanup failed") from error


def require_scratch_root(path: Path) -> Path:
    try:
        allowed = (Path.home() / "tmp").resolve()
        resolved = path.resolve(strict=False)
    except (OSError, ValueError) as error:
        raise ContractError("scratch path unavailable") from error
    if not resolved.is_relative_to(allowed) or resolved == allowed:
        raise ContractError("scratch path must be a task directory below ~/tmp")
    try:
        os.makedirs(resolved, exist_ok=True)
    except OSError as error:
        raise ContractError("scratch path unavailable") from error
    return resolved
