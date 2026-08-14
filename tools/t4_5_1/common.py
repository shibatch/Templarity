"""Shared bounded evidence helpers for the T4.5.1 investigation."""

from __future__ import annotations

import hashlib
import json
import math
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parents[2]


class InvestigationError(Exception):
    """A stable qualification-input or comparison failure."""


def sha256_bytes(data: bytes) -> str:
    return "sha256:" + hashlib.sha256(data).hexdigest()


def canonical_json_bytes(value: Any, *, newline: bool = True) -> bytes:
    try:
        encoded = json.dumps(
            value,
            ensure_ascii=False,
            allow_nan=False,
            sort_keys=True,
            separators=(",", ":"),
        ).encode("utf-8")
    except (TypeError, ValueError, UnicodeError) as error:
        raise InvestigationError("value is not finite JSON-compatible data") from error
    return encoded + (b"\n" if newline else b"")


def strict_json_bytes(data: bytes, *, maximum_bytes: int) -> Any:
    if len(data) > maximum_bytes:
        raise InvestigationError("JSON byte bound exceeded")
    if data.startswith(b"\xef\xbb\xbf"):
        raise InvestigationError("UTF-8 BOM is not permitted")
    try:
        text = data.decode("utf-8", "strict")
    except UnicodeDecodeError as error:
        raise InvestigationError("malformed UTF-8") from error
    if any(0xD800 <= ord(character) <= 0xDFFF for character in text):
        raise InvestigationError("decoded surrogate is not permitted")

    def pairs(items: list[tuple[str, Any]]) -> dict[str, Any]:
        result: dict[str, Any] = {}
        for name, value in items:
            if name in result:
                raise InvestigationError("duplicate JSON member")
            result[name] = value
        return result

    try:
        value = json.loads(
            text,
            object_pairs_hook=pairs,
            parse_constant=lambda _token: (_ for _ in ()).throw(
                InvestigationError("non-finite JSON number")
            ),
        )
    except InvestigationError:
        raise
    except (json.JSONDecodeError, UnicodeError, ValueError, RecursionError) as error:
        raise InvestigationError("invalid JSON") from error
    validate_json_domain(value)
    return value


def validate_json_domain(value: Any, *, maximum_depth: int = 64, maximum_nodes: int = 100_000) -> None:
    stack: list[tuple[Any, int]] = [(value, 1)]
    nodes = 0
    while stack:
        current, depth = stack.pop()
        nodes += 1
        if nodes > maximum_nodes:
            raise InvestigationError("JSON node bound exceeded")
        if depth > maximum_depth:
            raise InvestigationError("JSON depth bound exceeded")
        if type(current) is dict:
            if any(type(name) is not str or "\x00" in name for name in current):
                raise InvestigationError("invalid JSON object member")
            stack.extend((item, depth + 1) for item in reversed(tuple(current.values())))
        elif type(current) is list:
            stack.extend((item, depth + 1) for item in reversed(current))
        elif type(current) is str:
            if "\x00" in current:
                raise InvestigationError("NUL is outside the investigation domain")
            try:
                current.encode("utf-8")
            except UnicodeEncodeError as error:
                raise InvestigationError("invalid JSON string") from error
        elif type(current) is float:
            if not math.isfinite(current):
                raise InvestigationError("non-finite JSON number")
        elif type(current) not in {int, bool, type(None)}:
            raise InvestigationError("value is outside the JSON-only domain")


def load_json(path: Path, *, maximum_bytes: int) -> Any:
    try:
        data = path.read_bytes()
    except OSError as error:
        raise InvestigationError(f"cannot read {path}") from error
    return strict_json_bytes(data, maximum_bytes=maximum_bytes)


def qualified_exception(error: BaseException) -> dict[str, str]:
    return {
        "exception_type": f"{type(error).__module__}.{type(error).__name__}",
        "message": str(error),
    }


def utf8_spans(rendered: str, character_spans: list[tuple[int, int]]) -> list[list[int]]:
    result = []
    for start, end in character_spans:
        result.append([
            len(rendered[:start].encode("utf-8")),
            len(rendered[:end].encode("utf-8")),
        ])
    return result


def validate_case_bounds(case: dict[str, Any], bounds: dict[str, int]) -> None:
    template = case.get("template")
    if type(template) is not dict:
        raise InvestigationError("case template is missing")
    kind = template.get("kind")
    if kind == "single":
        sources = [template.get("source")]
    elif kind == "bundle":
        members = template.get("members")
        if type(members) is not list or len(members) > bounds["named_template_members"]:
            raise InvestigationError("named-template member bound exceeded")
        sources = [item.get("source") if type(item) is dict else None for item in members]
    else:
        raise InvestigationError("unknown template kind")
    if any(type(source) is not str for source in sources):
        raise InvestigationError("template source must be a string")
    sizes = [len(source.encode("utf-8")) for source in sources]
    if any(size > bounds["template_source_utf8_bytes"] for size in sizes):
        raise InvestigationError("template-source byte bound exceeded")
    if sum(sizes) > bounds["named_template_sources_utf8_bytes"]:
        raise InvestigationError("template-source aggregate bound exceeded")
    projected = {
        "messages": case.get("messages", []),
        "tools": case.get("tools"),
        "documents": case.get("documents"),
        "context": case.get("context", {}),
        "add_generation_prompt": case.get("add_generation_prompt", False),
        "continue_final_message": case.get("continue_final_message", False),
    }
    if len(canonical_json_bytes(projected, newline=False)) > bounds["context_json_bytes"]:
        raise InvestigationError("projected-context byte bound exceeded")
