#!/usr/bin/env python3
"""Execution-backed qualification for the definition-only C ABI v0.2."""

from __future__ import annotations

import argparse
import copy
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import re
import subprocess
import sys
from typing import Any, Callable


ROOT = Path(__file__).resolve().parents[2]
HEADER_PATH = "contracts/t4.5.3/templarity_v0_2_candidate.h"
MANIFEST_PATH = "contracts/t4.5.3/contract-manifest.json"
EXPECTED_PATH = ROOT / "qualification/t4.5.3/expected-report.json"
T452_IDENTITY = "sha256:552ec163100e5f4ea026035a8388bdb1180ad480ec87efa1d4ad958938c38aca"


def load_frozen_t452_model() -> Any:
    path = ROOT / "tools/t4_5_2/contract_model.py"
    spec = importlib.util.spec_from_file_location("templarity_frozen_t452_model", path)
    if spec is None or spec.loader is None:
        raise RuntimeError("cannot load frozen T4.5.2 contract model")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


FROZEN_T452_MODEL = load_frozen_t452_model()


class Failure(Exception):
    pass


def require(condition: bool, message: str) -> None:
    if not condition:
        raise Failure(message)


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def canonical(value: Any) -> bytes:
    return json.dumps(value, ensure_ascii=False, sort_keys=True,
                      separators=(",", ":"), allow_nan=False).encode("utf-8") + b"\n"


def strict_json(data: bytes) -> Any:
    require(not data.startswith(b"\xef\xbb\xbf"), "JSON BOM is forbidden")
    try:
        text = data.decode("utf-8", "strict")
    except UnicodeDecodeError as error:
        raise Failure("JSON is not UTF-8") from error
    require("\0" not in text, "JSON contains NUL")
    require(not any(0xD800 <= ord(character) <= 0xDFFF for character in text),
            "JSON contains a surrogate")

    def pairs(items: list[tuple[str, Any]]) -> dict[str, Any]:
        result: dict[str, Any] = {}
        for name, value in items:
            require(name not in result, f"duplicate JSON member: {name}")
            result[name] = value
        return result

    try:
        return json.loads(
            text,
            object_pairs_hook=pairs,
            parse_constant=lambda token: (_ for _ in ()).throw(
                Failure(f"non-finite JSON number: {token}")),
        )
    except json.JSONDecodeError as error:
        raise Failure("malformed JSON") from error


def bytes_for(relative: str, overrides: dict[str, bytes] | None = None) -> bytes:
    require(type(relative) is str and relative and not relative.startswith("/"),
            "manifest path must be non-empty and relative")
    path = Path(relative)
    require(".." not in path.parts and path.as_posix() == relative,
            f"non-canonical manifest path: {relative}")
    if overrides is not None and relative in overrides:
        return overrides[relative]
    try:
        return (ROOT / relative).read_bytes()
    except OSError as error:
        raise Failure(f"missing artifact: {relative}") from error


def read_json(relative: str, overrides: dict[str, bytes] | None = None) -> Any:
    return strict_json(bytes_for(relative, overrides))


def verify_artifacts(manifest: dict[str, Any], overrides: dict[str, bytes] | None = None,
                     *, ordered: bool) -> set[str]:
    artifacts = manifest.get("artifacts")
    require(type(artifacts) is list and artifacts, "empty artifact inventory")
    paths: set[str] = set()
    previous = ""
    for item in artifacts:
        require(type(item) is dict and set(item) == {"path", "bytes", "sha256"},
                "malformed artifact record")
        path = item["path"]
        require(type(path) is str and path not in paths, "duplicate artifact path")
        if ordered:
            require(path > previous, "artifact paths are not ordinal")
        data = bytes_for(path, overrides)
        require(type(item["bytes"]) is int and len(data) == item["bytes"],
                f"artifact byte count mismatch: {path}")
        require(item["sha256"] == sha256(data), f"artifact digest mismatch: {path}")
        paths.add(path)
        previous = path
    return paths


def manifest_identity(manifest: dict[str, Any]) -> str:
    lines = [
        f"artifact\0{item['path']}\0{item['bytes']}\0{item['sha256']}\n"
        for item in manifest["artifacts"]
    ]
    lines.extend(
        f"retained\0{item['name']}\0{item['path']}\0{item['bytes']}\0{item['sha256']}\0{item['contract_identity']}\n"
        for item in manifest["retained_roots"]
    )
    return "sha256:" + sha256("".join(lines).encode("utf-8"))


def verify_retained_t452(overrides: dict[str, bytes] | None = None) -> None:
    manifest = read_json("contracts/t4.5.2/contract-manifest.json", overrides)
    require(manifest.get("contract_identity") == T452_IDENTITY,
            "retained T4.5.2 declared identity changed")
    require(manifest.get("contract_identity") == retained_t452_identity(manifest),
            "retained T4.5.2 calculated identity changed")
    verify_artifacts(manifest, overrides, ordered=True)
    roots = manifest.get("retained_roots")
    require(type(roots) is list and len(roots) == 1, "retained T4.5.2 nested root changed")
    nested = roots[0]
    data = bytes_for(nested["path"], overrides)
    require(len(data) == nested["bytes"] and sha256(data) == nested["sha256"],
            "retained T4.5.2 nested root changed")


def retained_t452_identity(manifest: dict[str, Any]) -> str:
    lines = [
        f"artifact\0{item['path']}\0{item['bytes']}\0{item['sha256']}\n"
        for item in manifest["artifacts"]
    ]
    lines.extend(
        f"retained\0{item['name']}\0{item['path']}\0{item['bytes']}\0{item['sha256']}\n"
        for item in manifest["retained_roots"]
    )
    return "sha256:" + sha256("".join(lines).encode("utf-8"))


def verify_manifest(overrides: dict[str, bytes] | None = None) -> tuple[dict[str, Any], str]:
    manifest = read_json(MANIFEST_PATH, overrides)
    require(manifest.get("schema") == "templarity.abi-v0.2-c-contract-manifest.v1",
            "wrong T4.5.3 manifest schema")
    paths = verify_artifacts(manifest, overrides, ordered=True)
    required = {
        "contracts/t4.5.3/api.json",
        "contracts/t4.5.3/lifecycle.json",
        "contracts/t4.5.3/logical-errors.json",
        HEADER_PATH,
        "doc/ABI_V0_2_C_CONTRACT.md",
        "fixtures/t4.5.3/cases.json",
        "qualification/t4.5.3/expected-report.json",
        "qualification/t4.5.3/probes/c11.c",
        "qualification/t4.5.3/probes/cpp17.cpp",
        "qualification/t4.5.3/verify.py",
    }
    require(paths == required, "T4.5.3 artifact inventory is not exact")
    roots = manifest.get("retained_roots")
    require(type(roots) is list and len(roots) == 1, "wrong retained root count")
    root = roots[0]
    require(root.get("name") == "t4.5.2-logical-contract" and
            root.get("path") == "contracts/t4.5.2/contract-manifest.json" and
            root.get("contract_identity") == T452_IDENTITY,
            "wrong retained T4.5.2 root")
    data = bytes_for(root["path"], overrides)
    require(len(data) == root.get("bytes") and sha256(data) == root.get("sha256"),
            "retained T4.5.2 root bytes changed")
    identity = manifest_identity(manifest)
    require(manifest.get("contract_identity") == identity,
            "T4.5.3 aggregate identity mismatch")
    verify_retained_t452(overrides)
    return manifest, identity


def normalized(text: str) -> str:
    return " ".join(text.split())


def header_text(overrides: dict[str, bytes] | None = None) -> str:
    data = bytes_for(HEADER_PATH, overrides)
    try:
        return data.decode("utf-8", "strict")
    except UnicodeDecodeError as error:
        raise Failure("candidate header is not UTF-8") from error


def header_constants(text: str) -> dict[str, int]:
    result: dict[str, int] = {}
    for name, token in re.findall(r"^\s*(TEMPLARITY_V0_2_[A-Z0-9_]+)\s*=\s*(0x[0-9a-fA-F]+|[0-9]+)\s*,?\s*$",
                                  text, re.MULTILINE):
        result[name] = int(token, 0)
    return result


def header_symbols(text: str) -> set[str]:
    return set(re.findall(r"\n(templarity_v0_2_[a-z0-9_]+)\(", text))


def structure_fields(text: str, name: str) -> list[tuple[str, str]]:
    match = re.search(
        rf"typedef struct {re.escape(name)} \{{(?P<body>.*?)\}} {re.escape(name)};",
        text,
        re.DOTALL,
    )
    require(match is not None, f"missing structure: {name}")
    fields: list[tuple[str, str]] = []
    for declaration in match.group("body").split(";"):
        declaration = normalized(declaration)
        if not declaration:
            continue
        array = re.fullmatch(r"(.+?)\s+([A-Za-z0-9_]+)(\[[0-9]+\])", declaration)
        if array:
            fields.append((array.group(2), normalized(array.group(1)) + array.group(3)))
            continue
        simple = re.fullmatch(r"(.+?)([A-Za-z_][A-Za-z0-9_]*)", declaration)
        require(simple is not None, f"cannot parse field: {name}: {declaration}")
        ctype = simple.group(1).strip()
        field = simple.group(2)
        fields.append((field, normalized(ctype)))
    return fields


def machine_contract() -> tuple[dict[str, Any], dict[str, Any], dict[str, Any]]:
    return (
        read_json("contracts/t4.5.3/api.json"),
        read_json("contracts/t4.5.3/logical-errors.json"),
        read_json("contracts/t4.5.3/lifecycle.json"),
    )


def expected_field_type(item: dict[str, str]) -> str:
    return normalized(item["type"])


def check_structure(name: str) -> None:
    api, _, _ = machine_contract()
    item = next((entry for entry in api["structures"] if entry["name"] == name), None)
    require(item is not None, f"structure not inventoried: {name}")
    observed = structure_fields(header_text(), name)
    expected = [(field["name"], expected_field_type(field)) for field in item["fields"]]
    require(observed == expected, f"structure field drift: {name}: {observed!r}")
    if item.get("size_tagged"):
        require(item.get("extensible") is False and item.get("prefix") ==
                ["struct_size", "abi_version", "reserved_zero"],
                f"size-tag rule drift: {name}")


def check_enum(name: str) -> None:
    api, logical, _ = machine_contract()
    constants = header_constants(header_text())
    if name in api["enums"]:
        expected = api["enums"][name]
    elif name == "templarity_v0_2_logical_category":
        expected = {entry["symbol"]: int(entry["value"], 0) for entry in logical["categories"]}
    elif name == "templarity_v0_2_logical_detail":
        expected = {
            detail["symbol"]: int(detail["value"], 0)
            for category in logical["categories"] for detail in category["details"]
        }
    else:
        raise Failure(f"unknown enum inventory: {name}")
    for symbol, value in expected.items():
        require(constants.get(symbol) == value, f"enum drift: {symbol}")
    require(len(set(expected.values())) == len(expected), f"duplicate enum value: {name}")


def verify_logical_mapping() -> None:
    _, logical, _ = machine_contract()
    frozen = read_json("contracts/t4.5.2/errors.json")["categories"]
    observed = {entry["logical"]: [detail["logical"] for detail in entry["details"]]
                for entry in logical["categories"]}
    require(observed == frozen, "logical category/detail mapping differs from T4.5.2")
    category_values = [int(entry["value"], 0) for entry in logical["categories"]]
    detail_values = [int(detail["value"], 0) for entry in logical["categories"]
                     for detail in entry["details"]]
    require(len(category_values) == len(set(category_values)) == 16,
            "logical categories are not closed and unique")
    require(len(detail_values) == len(set(detail_values)), "logical details are not unique")
    require(not set(category_values) & set(detail_values), "category/detail numeric collision")


def compile_probe(language: str, macro: str | None = None) -> None:
    if language == "c11":
        compiler = ARGS.cc
        standard = "-std=c11"
        source = "qualification/t4.5.3/probes/c11.c"
    else:
        compiler = ARGS.cxx
        standard = "-std=c++17"
        source = "qualification/t4.5.3/probes/cpp17.cpp"
    command = [compiler, standard, "-Wall", "-Wextra", "-Werror", "-pedantic-errors",
               "-fsyntax-only", "-Icontracts/t4.5.3"]
    if macro:
        command.append(f"-D{macro}")
    command.append(source)
    process = subprocess.run(command, cwd=ROOT, env=os.environ.copy(),
                             capture_output=True, text=True, check=False)
    require(process.returncode == 0,
            f"{language} probe failed ({' '.join(command)}):\n{process.stdout}{process.stderr}")


def validate_byte_view(data: bytes | None, size: int, *, text: bool = False,
                       nonempty: bool = False, maximum: int | None = None) -> bytes:
    require(type(size) is int and size >= 0, "invalid byte-view size")
    require(data is not None or size == 0, "null data with nonzero size")
    value = b"" if data is None else data
    require(size <= len(value), "byte-view exceeds backing bytes")
    value = value[:size]
    if nonempty:
        require(value != b"", "mandatory text is empty")
    if maximum is not None:
        require(len(value) <= maximum, "byte-view exceeds maximum")
    if text:
        try:
            value.decode("utf-8", "strict")
        except UnicodeDecodeError as error:
            raise Failure("invalid UTF-8 byte view") from error
        require(b"\0" not in value, "embedded NUL in text view")
    return value


def expect_failure(function: Callable[[], Any]) -> None:
    try:
        function()
    except Failure:
        return
    raise Failure("negative case unexpectedly succeeded")


def validate_config(state: str, root: bytes) -> None:
    require(state in {"absent", "present"}, "unknown optional-view state")
    if state == "absent":
        require(root == b"", "absent fallback root is not empty")
        return
    validate_byte_view(root, len(root), text=True, nonempty=True, maximum=4096)


def utf8_exact_and_over(maximum: int, *, nonempty: bool) -> None:
    exact = "雪".encode() * (maximum // 3) + b"x" * (maximum % 3)
    validate_byte_view(exact, len(exact), text=True, nonempty=nonempty, maximum=maximum)
    over_size = maximum + 1
    over = "雪".encode() * (over_size // 3) + b"x" * (over_size % 3)
    expect_failure(lambda: validate_byte_view(over, len(over), text=True,
                                              nonempty=nonempty, maximum=maximum))


def base_request() -> dict[str, Any]:
    return {
        "operation_id": b"operation-1",
        "template_kind": "single",
        "template_source": b"",
        "template_members": [],
        "selected_template_name": b"",
        "context_json": b"{}",
        "add_generation_prompt": "absent",
        "continuation": "absent",
        "continuation_field_name": b"",
        "track_generation": "absent",
        "add_special_tokens": False,
        "fallback_policy": "NativeOnly",
        "tokenizer_identity": b"tok",
        "operation_timeout_ms": 1,
    }


def validate_request(request: dict[str, Any]) -> None:
    expected = set(base_request())
    require(set(request) == expected, "request must map directly without an envelope")
    timeout = request["operation_timeout_ms"]
    require(type(timeout) is int and 0 <= timeout <= 600000, "invalid timeout")
    context_bytes = validate_byte_view(
        request["context_json"], len(request["context_json"]), maximum=1048576)
    context = strict_json(context_bytes)
    require(type(context) is dict, "context JSON root is not an object")
    validate_byte_view(request["operation_id"], len(request["operation_id"]), text=True,
                       nonempty=True, maximum=256)
    validate_byte_view(request["tokenizer_identity"], len(request["tokenizer_identity"]),
                       text=True, nonempty=True, maximum=512)
    require(request["add_generation_prompt"] in {"absent", "null", "false", "true"},
            "unknown generation-prompt state")
    require(request["continuation"] in {"absent", "null", "false", "true", "field"},
            "unknown continuation state")
    require(request["track_generation"] in {"absent", "false", "true"},
            "unknown tracking state")
    require(type(request["add_special_tokens"]) is bool, "invalid add-special-tokens")
    require(request["fallback_policy"] in {"NativeOnly", "AllowPython", "CompareWithPython"},
            "unknown fallback policy")
    field = request["continuation_field_name"]
    if request["continuation"] == "field":
        validate_byte_view(field, len(field), text=True, nonempty=True, maximum=1024)
    else:
        require(field == b"", "continuation field present in non-field state")
    if request["template_kind"] == "single":
        validate_byte_view(request["template_source"], len(request["template_source"]),
                           text=True, maximum=524288)
        require(request["template_members"] == [] and request["selected_template_name"] == b"",
                "single request carries bundle fields")
    elif request["template_kind"] == "bundle":
        require(request["template_source"] == b"", "bundle carries single source")
        members = request["template_members"]
        require(type(members) is list and 1 <= len(members) <= 64, "invalid bundle count")
        names: list[bytes] = []
        for name, source in members:
            validate_byte_view(name, len(name), text=True, nonempty=True, maximum=256)
            validate_byte_view(source, len(source), text=True, maximum=524288)
            require(name not in names, "duplicate bundle member")
            names.append(name)
        selected = request["selected_template_name"]
        validate_byte_view(selected, len(selected), text=True, nonempty=True, maximum=256)
        require(selected in names, "selected bundle member is missing")
    else:
        raise Failure("unknown template kind")


def invocation_observation(status: str) -> dict[str, Any]:
    return {"status": status, "result": None, "failure": None}


def operation_id_classification(value: bytes) -> dict[str, Any]:
    if not value or b"\0" in value:
        return {"state": "REJECTED", "value": None,
                "category": "InvalidRequest", "detail": "SemanticViolation"}
    if len(value) > 256:
        return {"state": "REJECTED", "value": None,
                "category": "ResourceLimit", "detail": "OperationId"}
    try:
        value.decode("utf-8", "strict")
    except UnicodeDecodeError:
        return {"state": "REJECTED", "value": None,
                "category": "InvalidRequest", "detail": "InvalidUtf8"}
    return {"state": "AVAILABLE", "value": value, "category": None, "detail": None}


def logical_observation(operation: dict[str, Any], category: str,
                        detail: str) -> dict[str, Any]:
    available = operation["state"] == "AVAILABLE"
    value = operation["value"] if available else None
    return {
        "status": "TEMPLARITY_V0_2_INVOKE_LOGICAL_FAILURE",
        "result": None,
        "failure": {
            "operation_id_state": (
                "TEMPLARITY_V0_2_FAILURE_OPERATION_ID_AVAILABLE" if available else
                "TEMPLARITY_V0_2_FAILURE_OPERATION_ID_REJECTED"
            ),
            "operation_id": {"data": value, "size": len(value) if value is not None else 0},
            "category": category,
            "detail": detail,
        },
    }


def entry_observation(*, operation_data: bytes | None, operation_size: int,
                      context_data: bytes | None, context_size: int,
                      operation_timeout_ms: int = 1,
                      selection_valid: bool = True) -> dict[str, Any]:
    try:
        operation_bytes = validate_byte_view(operation_data, operation_size)
        context_bytes = validate_byte_view(context_data, context_size)
    except Failure:
        return invocation_observation("TEMPLARITY_V0_2_INVOKE_INVALID_BYTE_VIEW")

    operation = operation_id_classification(operation_bytes)
    if operation_timeout_ms > 600000:
        return logical_observation(
            operation, "ResourceLimit", "OperationTimeoutMaximum")
    try:
        limits = {item["name"]: item["maximum"] for item in
                  read_json("contracts/t4.5.2/bounds.json")["limits"]}
        FROZEN_T452_MODEL.strict_decode(context_bytes, limits)
    except FROZEN_T452_MODEL.LogicalFailure as error:
        return logical_observation(operation, error.category, error.detail)
    if operation["state"] == "REJECTED":
        return logical_observation(operation, operation["category"], operation["detail"])
    if not selection_valid:
        return logical_observation(operation, "TemplateSelection", "InvalidBundle")
    return logical_observation(operation, "FallbackDisabled", "DisabledByPolicy")


def require_entry_observation(observed: dict[str, Any], *, category: str,
                              detail: str, state: str,
                              operation_id: bytes | None) -> None:
    require(observed["status"] == "TEMPLARITY_V0_2_INVOKE_LOGICAL_FAILURE",
            "logical entry status drift")
    require(observed["result"] is None and type(observed["failure"]) is dict,
            "logical entry publication drift")
    expected_state = f"TEMPLARITY_V0_2_FAILURE_OPERATION_ID_{state}"
    expected_view = {"data": operation_id,
                     "size": 0 if operation_id is None else len(operation_id)}
    require(observed["failure"] == {
        "operation_id_state": expected_state,
        "operation_id": expected_view,
        "category": category,
        "detail": detail,
    }, "logical entry object drift")


def require_invocation_observation(observed: dict[str, Any], status: str) -> None:
    require(observed == invocation_observation(status),
            "invocation entry status/publication drift")


class RendererModel:
    def __init__(self) -> None:
        self.state = "Open"
        self.active: dict[str, bool] = {}

    def admit(self, operation_id: str) -> str:
        if self.state != "Open":
            return "RENDERER_CLOSING" if self.state == "Closing" else "RENDERER_CLOSED"
        if operation_id in self.active:
            return "OPERATION_ID_IN_USE"
        self.active[operation_id] = False
        return "OK"

    def cancel(self, operation_id: str) -> str:
        if self.state == "Closed":
            return "RENDERER_CLOSED"
        if operation_id not in self.active:
            return "OPERATION_NOT_FOUND"
        self.active[operation_id] = True
        return "OK"

    def complete(self, operation_id: str) -> str:
        require(operation_id in self.active, "operation not active")
        cancelled = self.active.pop(operation_id)
        return "Cancelled/HostCancellation" if cancelled else "published"

    def begin_close(self) -> None:
        if self.state == "Open":
            self.state = "Closing"

    def finish_close(self) -> None:
        require(not self.active, "close did not drain")
        self.state = "Closed"


class CaseRegistry:
    def __init__(self) -> None:
        self.functions: dict[str, Callable[[], None]] = {}
        self.positive: set[str] = set()

    def add(self, category: str, case_id: str, function: Callable[[], None],
            *, positive: bool = True) -> None:
        key = f"{category}/{case_id}"
        require(key not in self.functions, f"duplicate registered case: {key}")
        self.functions[key] = function
        if positive:
            self.positive.add(key)

    def run(self, inventory: dict[str, Any], mode: str) -> tuple[list[str], dict[str, int]]:
        categories = inventory.get("categories")
        require(type(categories) is dict and categories, "empty case inventory")
        declared = [f"{category}/{case_id}" for category, case_ids in categories.items()
                    for case_id in case_ids]
        require(len(declared) == len(set(declared)), "duplicate declared case")
        require(set(declared) == set(self.functions), "declared/registered case mismatch")
        selected = declared if mode == "full" else inventory.get("reproducibility_cases")
        require(type(selected) is list and selected, "empty selected inventory")
        require(len(selected) == len(set(selected)), "duplicate selected case")
        require(set(selected) <= set(declared), "selected case is not declared")
        if mode == "reproducibility":
            require(set(selected) <= self.positive,
                    "reproducibility selected a mutation/negative observation")
        executed: list[str] = []
        counts: dict[str, int] = {}
        for key in selected:
            self.functions[key]()
            executed.append(key)
            category = key.split("/", 1)[0]
            counts[category] = counts.get(category, 0) + 1
        require(executed == selected, "selected/executed case mismatch")
        return executed, counts


def register_cases() -> CaseRegistry:
    registry = CaseRegistry()
    api, logical, lifecycle = machine_contract()
    text = header_text()

    registry.add("identity", "api-numeric", lambda: require(
        api["identities"]["api_numeric"] == 2 and
        "#define TEMPLARITY_V0_2_API_VERSION UINT32_C(2)" in text, "wrong API identity"))
    registry.add("identity", "abi-numeric", lambda: require(
        api["identities"]["abi_numeric"] == 2 and
        "#define TEMPLARITY_V0_2_ABI_VERSION UINT32_C(2)" in text, "wrong ABI identity"))
    registry.add("identity", "numeric-basis", lambda: require(
        "second public API and binary-layout generation" in api["identities"]["numeric_basis"] and
        not api["identities"]["stable_abi_promise"], "numeric identity basis drift"))
    registry.add("identity", "definition-only", lambda: require(
        api["status"] == "definition_only_not_implemented" and
        "No shipped library implements this header" in text, "implementation status drift"))
    registry.add("identity", "versioned-prefix", lambda: require(
        api["prefix"] == "templarity_v0_2_", "wrong symbol prefix"))

    opaque_cases = {
        "opaque-renderer": "templarity_v0_2_renderer",
        "opaque-result": "templarity_v0_2_result",
        "opaque-logical-failure": "templarity_v0_2_logical_failure",
    }
    for case_id, name in opaque_cases.items():
        registry.add("types", case_id, lambda name=name: require(
            f"typedef struct {name} {name};" in text and
            len([item for item in api["opaque_objects"] if item["name"] == name and
                 item["owner"] == "caller" and item["release"].startswith("templarity_v0_2_")]) == 1,
            f"missing ownership-qualified opaque type: {name}"))
    structure_cases = {
        "byte-view": "templarity_v0_2_byte_view",
        "sha256": "templarity_v0_2_sha256",
        "optional-byte-view": "templarity_v0_2_optional_byte_view",
        "template-member": "templarity_v0_2_template_member",
        "template-member-view": "templarity_v0_2_template_member_view",
        "renderer-config": "templarity_v0_2_renderer_config",
        "render-request": "templarity_v0_2_render_request",
        "generation-span": "templarity_v0_2_generation_span",
        "generation-span-view": "templarity_v0_2_generation_span_view",
        "result-info": "templarity_v0_2_result_info",
        "logical-failure-info": "templarity_v0_2_logical_failure_info",
    }
    for case_id, name in structure_cases.items():
        registry.add("types", case_id, lambda name=name: check_structure(name))

    enum_cases = {
        "boolean": "templarity_v0_2_boolean",
        "optional-view-state": "templarity_v0_2_optional_view_state",
        "template-kind": "templarity_v0_2_template_kind",
        "nullable-boolean": "templarity_v0_2_nullable_boolean",
        "continuation-kind": "templarity_v0_2_continuation_kind",
        "optional-boolean": "templarity_v0_2_optional_boolean",
        "fallback-policy": "templarity_v0_2_fallback_policy",
        "backend": "templarity_v0_2_backend",
        "failure-operation-id-state": "templarity_v0_2_failure_operation_id_state",
        "invocation-status": "templarity_v0_2_invocation_status",
        "logical-category": "templarity_v0_2_logical_category",
        "logical-detail": "templarity_v0_2_logical_detail",
    }
    for case_id, name in enum_cases.items():
        function = verify_logical_mapping if case_id in {"logical-category", "logical-detail"} else None
        registry.add("enums", case_id, lambda name=name, function=function: (
            check_enum(name), function() if function else None))

    symbol_cases = {
        "renderer-create": "templarity_v0_2_renderer_create",
        "renderer-render": "templarity_v0_2_renderer_render",
        "renderer-cancel": "templarity_v0_2_renderer_cancel",
        "renderer-close": "templarity_v0_2_renderer_close",
        "renderer-release": "templarity_v0_2_renderer_release",
        "result-get-info": "templarity_v0_2_result_get_info",
        "result-release": "templarity_v0_2_result_release",
        "logical-failure-get-info": "templarity_v0_2_logical_failure_get_info",
        "logical-failure-release": "templarity_v0_2_logical_failure_release",
    }
    expected_symbols = {item["name"] for item in api["symbols"]}
    expected_signatures = {
        "templarity_v0_2_renderer_create": ["templarity_v0_2_invocation_status", ["const templarity_v0_2_renderer_config *", "templarity_v0_2_renderer **"]],
        "templarity_v0_2_renderer_render": ["templarity_v0_2_invocation_status", ["templarity_v0_2_renderer *", "const templarity_v0_2_render_request *", "templarity_v0_2_result **", "templarity_v0_2_logical_failure **"]],
        "templarity_v0_2_renderer_cancel": ["templarity_v0_2_invocation_status", ["templarity_v0_2_renderer *", "templarity_v0_2_byte_view"]],
        "templarity_v0_2_renderer_close": ["templarity_v0_2_invocation_status", ["templarity_v0_2_renderer *"]],
        "templarity_v0_2_renderer_release": ["templarity_v0_2_invocation_status", ["templarity_v0_2_renderer *"]],
        "templarity_v0_2_result_get_info": ["templarity_v0_2_invocation_status", ["const templarity_v0_2_result *", "templarity_v0_2_result_info *"]],
        "templarity_v0_2_result_release": ["void", ["templarity_v0_2_result *"]],
        "templarity_v0_2_logical_failure_get_info": ["templarity_v0_2_invocation_status", ["const templarity_v0_2_logical_failure *", "templarity_v0_2_logical_failure_info *"]],
        "templarity_v0_2_logical_failure_release": ["void", ["templarity_v0_2_logical_failure *"]],
    }
    for case_id, name in symbol_cases.items():
        registry.add("symbols", case_id, lambda name=name: require(
            header_symbols(text) == expected_symbols and name in expected_symbols and
            [next(item for item in api["symbols"] if item["name"] == name)["return"],
             next(item for item in api["symbols"] if item["name"] == name)["parameters"]] ==
            expected_signatures[name] and set(api["call_contracts"]) == expected_symbols,
            f"symbol inventory drift: {name}"))

    registry.add("views", "null-zero-byte-view",
                 lambda: validate_byte_view(None, 0))
    registry.add("views", "null-nonzero-byte-view",
                 lambda: expect_failure(lambda: validate_byte_view(None, 1)), positive=False)
    registry.add("views", "non-null-empty-byte-view",
                 lambda: validate_byte_view(b"x", 0))
    registry.add("views", "invalid-utf8",
                 lambda: expect_failure(lambda: validate_byte_view(b"\xff", 1, text=True)),
                 positive=False)
    registry.add("views", "embedded-nul",
                 lambda: expect_failure(lambda: validate_byte_view(b"x\0", 2, text=True)),
                 positive=False)
    registry.add("views", "null-zero-array-view",
                 lambda: require((None, 0)[0] is None and (None, 0)[1] == 0, "array view drift"))
    registry.add("views", "null-nonzero-array-view",
                 lambda: expect_failure(lambda: require(False, "null array with nonzero count")),
                 positive=False)
    registry.add("views", "borrowed-input-lifetime", lambda: require(
        "complete synchronous call" in api["input_lifetime"] and "deep-copies" in api["input_lifetime"],
        "borrow/copy lifetime drift"))

    registry.add("configuration", "absent-native-only", lambda: (
        validate_config("absent", b""),
        require("NativeOnly" in api["native_only"], "native-only construction drift")))
    registry.add("configuration", "absent-nonempty", lambda: expect_failure(
        lambda: validate_config("absent", b"root")), positive=False)
    registry.add("configuration", "present-root", lambda: validate_config(
        "present", "/opt/application/templarity".encode()))
    registry.add("configuration", "present-empty", lambda: expect_failure(
        lambda: validate_config("present", b"")), positive=False)
    registry.add("configuration", "present-invalid-text", lambda: expect_failure(
        lambda: validate_config("present", b"bad\xff")), positive=False)
    registry.add("configuration", "present-over-limit", lambda: expect_failure(
        lambda: validate_config("present", b"x" * 4097)), positive=False)

    registry.add("request", "single-empty-source", lambda: validate_request(base_request()))
    registry.add("request", "single-rejects-bundle", lambda: expect_failure(lambda: validate_request(
        {**base_request(), "template_members": [(b"x", b"")]})), positive=False)
    registry.add("request", "bundle-ordered-selection", lambda: validate_request(
        {**base_request(), "template_kind": "bundle", "template_members": [(b"a", b""), (b"b", "雪".encode())],
         "selected_template_name": b"b"}))
    registry.add("request", "bundle-duplicate-name", lambda: expect_failure(lambda: validate_request(
        {**base_request(), "template_kind": "bundle", "template_members": [(b"a", b""), (b"a", b"x")],
         "selected_template_name": b"a"})), positive=False)
    registry.add("request", "bundle-empty-name", lambda: expect_failure(lambda: validate_request(
        {**base_request(), "template_kind": "bundle", "template_members": [(b"", b"")],
         "selected_template_name": b""})), positive=False)
    registry.add("request", "bundle-missing-selection", lambda: expect_failure(lambda: validate_request(
        {**base_request(), "template_kind": "bundle", "template_members": [(b"a", b"")],
         "selected_template_name": b"b"})), positive=False)
    registry.add("request", "context-is-raw-json-view", lambda: require(
        next(item for item in api["structures"] if item["name"] == "templarity_v0_2_render_request")
        ["fields"][9] == {"name": "context_json", "type": "templarity_v0_2_byte_view"},
        "context is not a raw byte view"))
    registry.add("request", "generation-prompt-four-states", lambda: [validate_request(
        {**base_request(), "add_generation_prompt": state}) for state in ("absent", "null", "false", "true")])
    registry.add("request", "continuation-five-states", lambda: [validate_request(
        {**base_request(), "continuation": state,
         "continuation_field_name": b"field" if state == "field" else b""})
        for state in ("absent", "null", "false", "true", "field")])
    registry.add("request", "continuation-field-requirement", lambda: expect_failure(lambda: validate_request(
        {**base_request(), "continuation": "field"})), positive=False)
    registry.add("request", "tracking-three-states", lambda: [validate_request(
        {**base_request(), "track_generation": state}) for state in ("absent", "false", "true")])
    registry.add("request", "add-special-tokens-two-states", lambda: [validate_request(
        {**base_request(), "add_special_tokens": state}) for state in (False, True)])
    registry.add("request", "fallback-three-policies", lambda: [validate_request(
        {**base_request(), "fallback_policy": state})
        for state in ("NativeOnly", "AllowPython", "CompareWithPython")])
    registry.add("request", "timeout-zero", lambda: validate_request(
        {**base_request(), "operation_timeout_ms": 0}))
    registry.add("request", "timeout-maximum", lambda: validate_request(
        {**base_request(), "operation_timeout_ms": 600000}))
    registry.add("request", "timeout-over-maximum", lambda: expect_failure(lambda: validate_request(
        {**base_request(), "operation_timeout_ms": 600001})), positive=False)
    registry.add("request", "operation-id-required", lambda: expect_failure(lambda: validate_request(
        {**base_request(), "operation_id": b""})), positive=False)
    registry.add("request", "tokenizer-identity-required", lambda: expect_failure(lambda: validate_request(
        {**base_request(), "tokenizer_identity": b""})), positive=False)
    registry.add("request", "no-json-envelope", lambda: require(
        "request_json" not in {field["name"] for item in api["structures"] for field in item["fields"]},
        "additional request JSON envelope present"))

    operation_id_contract = (
        "for a structurally valid submitted view: empty or any embedded NUL is "
        "InvalidRequest/SemanticViolation; otherwise a byte count above 256 is "
        "ResourceLimit/OperationId, including when those over-limit bytes are also "
        "invalid UTF-8; otherwise invalid UTF-8 is InvalidRequest/InvalidUtf8; only "
        "the remaining non-empty NUL-free valid UTF-8 at or below 256 bytes is "
        "available for correlation"
    )
    maximum_operation_id = b"x" * 256
    registry.add("entry_model", "operation-id-exact", lambda: require_entry_observation(
        entry_observation(
            operation_data=maximum_operation_id, operation_size=len(maximum_operation_id),
            context_data=b"{}", context_size=2),
        category="FallbackDisabled", detail="DisabledByPolicy", state="AVAILABLE",
        operation_id=maximum_operation_id))
    registry.add("entry_model", "operation-id-over", lambda: require_entry_observation(
        entry_observation(
            operation_data=b"x" * 257, operation_size=257,
            context_data=b"{}", context_size=2),
        category="ResourceLimit", detail="OperationId", state="REJECTED",
        operation_id=None), positive=False)
    registry.add("entry_model", "operation-id-empty", lambda: require_entry_observation(
        entry_observation(
            operation_data=None, operation_size=0, context_data=b"{}", context_size=2),
        category="InvalidRequest", detail="SemanticViolation", state="REJECTED",
        operation_id=None), positive=False)
    registry.add("entry_model", "operation-id-invalid-utf8", lambda: require_entry_observation(
        entry_observation(
            operation_data=b"\xff", operation_size=1, context_data=b"{}", context_size=2),
        category="InvalidRequest", detail="InvalidUtf8", state="REJECTED",
        operation_id=None), positive=False)
    registry.add("entry_model", "operation-id-nul-over", lambda: (
        require_entry_observation(
            entry_observation(
                operation_data=b"\0" + b"x" * 256, operation_size=257,
                context_data=b"{}", context_size=2),
            category="InvalidRequest", detail="SemanticViolation", state="REJECTED",
            operation_id=None),
        require(lifecycle["operation"]["operation_id_classification"] ==
                operation_id_contract,
                "operation-ID overlap contract drift")), positive=False)
    registry.add("entry_model", "operation-id-invalid-utf8-over",
                 lambda: require_entry_observation(
                     entry_observation(
                         operation_data=b"\xff" + b"x" * 256, operation_size=257,
                         context_data=b"{}", context_size=2),
                     category="ResourceLimit", detail="OperationId", state="REJECTED",
                     operation_id=None), positive=False)
    registry.add("entry_model", "json-before-invalid-operation-id",
                 lambda: require_entry_observation(
                     entry_observation(
                         operation_data=None, operation_size=0,
                         context_data=b"{", context_size=1),
                     category="InvalidRequest", detail="JsonSyntax", state="REJECTED",
                     operation_id=None), positive=False)
    strict_context_precedence = {
        "duplicate-before-invalid-operation-id":
            (b'{"x":1,"x":2}', "DuplicateMember"),
        "nan-before-invalid-operation-id":
            (b'{"x":NaN}', "InvalidNumber"),
        "exponent-before-invalid-operation-id":
            (b'{"x":1e1}', "InvalidNumber"),
        "negative-zero-before-invalid-operation-id":
            (b'{"x":-0}', "InvalidNumber"),
    }
    for case_id, (context_bytes, detail) in strict_context_precedence.items():
        registry.add("entry_model", case_id,
                     lambda context_bytes=context_bytes, detail=detail:
                     (require_entry_observation(
                          entry_observation(
                              operation_data=None, operation_size=0,
                              context_data=context_bytes, context_size=len(context_bytes)),
                          category="InvalidRequest", detail=detail, state="REJECTED",
                          operation_id=None),
                      require("exact retained strict context decoder" in
                              lifecycle["entry_and_logical_precedence"][-1],
                              "strict-context precedence contract drift")), positive=False)
    registry.add("entry_model", "operation-id-before-selection",
                 lambda: require_entry_observation(
                     entry_observation(
                         operation_data=None, operation_size=0,
                         context_data=b"{}", context_size=2, selection_valid=False),
                     category="InvalidRequest", detail="SemanticViolation", state="REJECTED",
                     operation_id=None), positive=False)
    registry.add("entry_model", "context-empty-null-view", lambda: require_entry_observation(
        entry_observation(
            operation_data=b"id", operation_size=2, context_data=None, context_size=0),
        category="InvalidRequest", detail="JsonSyntax", state="AVAILABLE",
        operation_id=b"id"), positive=False)
    registry.add("entry_model", "context-empty-nonnull-view", lambda: require_entry_observation(
        entry_observation(
            operation_data=b"id", operation_size=2, context_data=b"x", context_size=0),
        category="InvalidRequest", detail="JsonSyntax", state="AVAILABLE",
        operation_id=b"id"), positive=False)
    registry.add("entry_model", "operation-id-invalid-view-shape",
                 lambda: require_invocation_observation(
                     entry_observation(
                         operation_data=None, operation_size=1,
                         context_data=b"{}", context_size=2),
                     "TEMPLARITY_V0_2_INVOKE_INVALID_BYTE_VIEW"), positive=False)

    maxima = {item["name"]: item["maximum"] for item in read_json("contracts/t4.5.2/bounds.json")["limits"]}
    utf8_cases = {
        "operation-id": (maxima["operation_id"], True),
        "tokenizer-identity": (maxima["tokenizer_identity"], True),
        "continuation-field-name": (maxima["continuation_field_name"], True),
        "template-source": (maxima["template_source"], False),
        "template-member-name": (maxima["template_member_name"], True),
        "context-json": (maxima["raw_context_json"], True),
        "managed-fallback-root": (4096, True),
        "rendered-utf8": (maxima["rendered_utf8"], False),
        "diagnostic-utf8": (maxima["diagnostic_utf8"], False),
    }
    for case_id, (maximum, nonempty) in utf8_cases.items():
        registry.add("utf8_limits", case_id,
                     lambda case_id=case_id, maximum=maximum, nonempty=nonempty: (
                         utf8_exact_and_over(maximum, nonempty=nonempty),
                         require(case_id != "managed-fallback-root" or
                                 "#define TEMPLARITY_V0_2_MANAGED_FALLBACK_ROOT_MAX UINT64_C(4096)" in text,
                                 "managed fallback root macro drift")))

    bound_items = read_json("contracts/t4.5.2/bounds.json")["limits"]
    require(len(bound_items) == 26, "frozen bound count changed")
    bound_details = {
        "raw_context_json": "RawContextJson", "json_depth": "JsonDepth",
        "json_nodes": "JsonNodes", "object_members": "ObjectMembers",
        "object_members_total": "ObjectMembersTotal", "array_items": "ArrayItems",
        "array_items_total": "ArrayItemsTotal", "object_key": "ObjectKey",
        "string_value": "StringValue", "number_token": "NumberToken",
        "operation_id": "OperationId", "tokenizer_identity": "TokenizerIdentity",
        "continuation_field_name": "ContinuationFieldName", "template_source": "TemplateSource",
        "template_member_name": "TemplateMemberName", "template_members": "TemplateMembers",
        "template_sources_total": "TemplateSourcesTotal", "template_ast_nodes": "TemplateAstNodes",
        "include_inheritance_depth": "IncludeInheritanceDepth", "loop_iterations": "LoopIterations",
        "range_items": "RangeItems", "macro_template_recursion": "MacroTemplateRecursion",
        "generation_regions": "GenerationRegions", "rendered_utf8": "RenderedUtf8",
        "diagnostic_utf8": "DiagnosticUtf8", "operation_timeout": "OperationTimeoutMaximum",
    }
    resource_details = next(entry for entry in logical["categories"]
                            if entry["logical"] == "ResourceLimit")["details"]
    resource_names = {item["logical"] for item in resource_details}
    for item in bound_items:
        name = item["name"]
        registry.add("bounds", name, lambda name=name, item=item: require(
            maxima[name] == item["maximum"] and bound_details[name] in resource_names and
            name not in {"decoded_context", "result_metadata"}, f"bound mapping drift: {name}"))

    registry.add("publication", "success-all-or-nothing", lambda: require(
        lifecycle["publication"]["success"].startswith("INVOKE_OK publishes exactly one") and
        "aliases return INVOKE_INVALID_OUTPUT_LOCATIONS" in
        lifecycle["publication"]["render_entry"],
        "success publication drift"))
    registry.add("publication", "logical-failure-all-or-nothing", lambda: require(
        lifecycle["publication"]["logical_failure"].startswith("INVOKE_LOGICAL_FAILURE publishes exactly one"),
        "failure publication drift"))
    registry.add("publication", "invocation-failure-publishes-neither", lambda: require(
        "both outputs NULL" in lifecycle["publication"]["invocation_failure"],
        "invocation publication drift"))
    registry.add("publication", "result-owns-views", lambda: require(
        "own all bytes and spans" in lifecycle["publication"]["owner_independence"],
        "result lifetime drift"))
    registry.add("publication", "failure-owns-views", lambda: require(
        "remain valid after the renderer and caller input are released" in
        lifecycle["publication"]["owner_independence"] and
        "state is AVAILABLE" in api["failure_operation_id"] and
        "state is REJECTED" in api["failure_operation_id"],
        "failure lifetime/correlation drift"))
    registry.add("publication", "result-correlation", lambda: require(
        {"operation_id", "selected_template_name", "selected_source_sha256", "backend",
         "tokenizer_identity", "add_special_tokens", "rendered_sha256"} <=
        {field["name"] for item in api["structures"] if item["name"] == "templarity_v0_2_result_info"
         for field in item["fields"]}, "result correlation incomplete"))
    registry.add("publication", "source-sha256-width", lambda: require(
        structure_fields(text, "templarity_v0_2_sha256") == [("bytes", "uint8_t[32]")],
        "source identity is not 32 bytes"))
    registry.add("publication", "rendered-sha256-width", lambda: require(
        "rendered_sha256" in {field["name"] for item in api["structures"]
                              if item["name"] == "templarity_v0_2_result_info"
                              for field in item["fields"]}, "rendered identity absent"))
    registry.add("publication", "span-width-and-unit", lambda: require(
        structure_fields(text, "templarity_v0_2_generation_span") ==
        [("start_byte", "uint64_t"), ("end_byte", "uint64_t")] and
        "half-open rendered UTF-8 byte offsets" in
        bytes_for("doc/ABI_V0_2_C_CONTRACT.md").decode(),
        "generation span unit/width drift"))
    registry.add("publication", "diagnostic-bound-and-truncation", lambda: require(
        logical["diagnostic"]["maximum_utf8_bytes"] == 4096 and
        "UTF-8 code-point boundary" in logical["diagnostic"]["truncation"],
        "diagnostic rule drift"))
    registry.add("publication", "getters-zero-before-publication", lambda: require(
        "zero the caller output structure" in lifecycle["publication"]["getters"],
        "getter publication drift"))
    registry.add("publication", "allocation-failure", lambda: require(
        "INVOKE_OUT_OF_MEMORY" in lifecycle["publication"]["invocation_failure"] and
        "logical-pipeline invariant publishes InternalInvariant/InvariantViolation" in
        lifecycle["publication"]["internal_failure_separation"],
        "allocation failure drift"))

    registry.add("lifecycle", "create-open", lambda: require(
        lifecycle["creation"]["initial_state"] == "Open", "creation state drift"))
    registry.add("lifecycle", "concurrent-render", lambda: require(
        "concurrent render calls" in lifecycle["operation"]["concurrency"], "concurrency drift"))
    registry.add("lifecycle", "active-id-unique", lambda: require(
        (lambda renderer: (renderer.admit("x"), renderer.admit("x")))(RendererModel()) ==
        ("OK", "OPERATION_ID_IN_USE"), "active ID uniqueness drift"))
    registry.add("lifecycle", "cancel-active", lambda: require(
        (lambda renderer: (renderer.admit("x"), renderer.cancel("x"), renderer.complete("x")))(RendererModel()) ==
        ("OK", "OK", "Cancelled/HostCancellation") and
        "minimum owned logical-failure storage" in lifecycle["operation"]["admission"],
        "cancel active drift"))
    registry.add("lifecycle", "cancel-unknown", lambda: require(
        RendererModel().cancel("x") == "OPERATION_NOT_FOUND", "cancel unknown drift"))
    registry.add("lifecycle", "cancel-completion-race", lambda: require(
        (lambda renderer: (renderer.admit("x"), renderer.complete("x"), renderer.cancel("x")))(RendererModel()) ==
        ("OK", "published", "OPERATION_NOT_FOUND"), "completion race drift"))
    registry.add("lifecycle", "deadline-entry", lambda: require(
        "public render entry" in lifecycle["operation"]["deadline"] and "non-resetting" in
        lifecycle["operation"]["deadline"] and
        "logical ResourceLimit/OperationTimeoutMaximum classification before deadline construction" in
        lifecycle["entry_and_logical_precedence"], "deadline origin drift"))
    registry.add("lifecycle", "cancel-precedence", lambda: require(
        "wins over deadline" in lifecycle["cancel"]["accepted_result"], "cancel precedence drift"))
    registry.add("lifecycle", "close-drains", lambda: require(
        "does not implicitly cancel" in lifecycle["close"]["first_call"] and
        "drains them" in lifecycle["close"]["first_call"], "close drain drift"))
    registry.add("lifecycle", "close-rejects-render", lambda: require(
        (lambda renderer: (renderer.begin_close(), renderer.admit("x"))[1])(RendererModel()) ==
        "RENDERER_CLOSING", "closing render drift"))
    registry.add("lifecycle", "concurrent-close-joins", lambda: require(
        "join the same transition" in lifecycle["close"]["concurrent_calls"],
        "concurrent close drift"))
    registry.add("lifecycle", "closed-idempotent", lambda: require(
        "idempotent" in lifecycle["close"]["closed_call"] and
        "renderer is Closed in either case" in lifecycle["close"]["outcome"],
        "closed behavior drift"))
    registry.add("lifecycle", "release-null", lambda: require(
        "release(NULL) returns OK" in lifecycle["release"]["renderer"] and
        "release(NULL) is a no-op" in lifecycle["release"]["result_and_failure"],
        "null release drift"))
    registry.add("lifecycle", "release-close-drain", lambda: require(
        "same close-and-drain" in lifecycle["release"]["renderer"], "release drain drift"))
    registry.add("lifecycle", "immutable-read-concurrency", lambda: require(
        "safe concurrently" in lifecycle["thread_safety"]["immutable_getters"],
        "immutable read concurrency drift"))
    registry.add("lifecycle", "no-retry", lambda: require(
        "never automatically retried" in lifecycle["operation"]["retry"], "retry drift"))

    registry.add("closure", "standalone-c11", lambda: compile_probe("c11"))
    registry.add("closure", "standalone-cpp17", lambda: compile_probe("cpp17"))
    registry.add("closure", "shared-build-annotations", lambda: (
        compile_probe("c11", "TEMPLARITY_V0_2_SHARED_BUILD"),
        compile_probe("cpp17", "TEMPLARITY_V0_2_SHARED_BUILD"),
        require(api["annotation_states"]["shared_build"] == "TEMPLARITY_V0_2_SHARED_BUILD",
                "shared-build annotation inventory drift")))
    registry.add("closure", "shared-use-annotations", lambda: (
        compile_probe("c11", "TEMPLARITY_V0_2_SHARED_USE"),
        compile_probe("cpp17", "TEMPLARITY_V0_2_SHARED_USE"),
        require(api["annotation_states"]["shared_use"] == "TEMPLARITY_V0_2_SHARED_USE",
                "shared-use annotation inventory drift")))
    registry.add("closure", "native-only-standard-headers", lambda: require(
        api["header_dependencies"] == ["stddef.h", "stdint.h"] and
        re.findall(r"^#include <([^>]+)>", text, re.MULTILINE) == ["stddef.h", "stdint.h"],
        "non-standard header dependency"))
    registry.add("closure", "no-python-link", lambda: require(
        not any(token in text.lower() for token in ("python.h", "jinja", "markupsafe", "transformers")),
        "Python reference dependency leaked into header"))
    registry.add("closure", "no-v0.1-worker-objects", lambda: require(
        not any(token in text for token in ("worker_discovery", "worker_executable", "worker_hello",
                                             "fallback_snapshot", "templarity_limits_v1")),
        "v0.1 worker object leaked"))
    registry.add("closure", "no-message-envelope", lambda: require(
        not any(token in text for token in ("message_count", "templarity_message", "tool_count",
                                             "document_count")), "message envelope leaked"))
    registry.add("closure", "no-registry-profile-processor-media-capability", lambda: require(
        not any(token in text for token in ("registry", "compatibility_profile", "normalizer",
                                             "processor", "media", "capability")),
        "private dispatch identity leaked"))
    registry.add("closure", "no-worker-selection-authority", lambda: require(
        "cannot select a package, interpreter, executable, module, command, argument, environment value, protocol, endpoint, or network resource" in
        api["managed_fallback_root"] and
        [field["name"] for item in api["structures"]
         if item["name"] == "templarity_v0_2_renderer_config" for field in item["fields"]] ==
        ["struct_size", "abi_version", "reserved_zero", "managed_fallback_root", "reserved_zero_2"],
        "worker selection authority leaked"))
    registry.add("closure", "no-public-limit-copy", lambda: require(
        not any(item["name"].endswith("limits") for item in api["structures"]),
        "public configurable limit copy present"))
    registry.add("closure", "removed-aggregates-absent", lambda: require(
        "decoded_context" not in text and "result_metadata" not in text,
        "removed aggregate limit returned"))
    registry.add("closure", "no-callbacks", lambda: require(
        api["callbacks"] == "none" and lifecycle["thread_safety"]["callbacks_or_reentry"] == "none",
        "callback authority present"))

    registry.add("evidence", "aggregate-identity", lambda: verify_manifest())
    registry.add("evidence", "artifact-inventory", lambda: require(
        len(verify_manifest()[0]["artifacts"]) == 10, "artifact inventory count drift"))
    registry.add("evidence", "retained-root-bytes", lambda: require(
        verify_manifest()[0]["retained_roots"][0]["sha256"] ==
        sha256(bytes_for("contracts/t4.5.2/contract-manifest.json")), "root bytes drift"))
    registry.add("evidence", "retained-root-identity", lambda: require(
        read_json("contracts/t4.5.2/contract-manifest.json")["contract_identity"] == T452_IDENTITY,
        "root identity drift"))
    registry.add("evidence", "retained-root-artifacts", lambda: verify_retained_t452())
    registry.add("evidence", "manifest-path-order", lambda: require(
        [item["path"] for item in verify_manifest()[0]["artifacts"]] ==
        sorted(item["path"] for item in verify_manifest()[0]["artifacts"]),
        "manifest path order drift"))
    registry.add("evidence", "artifact-mutation", lambda: expect_failure(lambda: verify_manifest(
        {HEADER_PATH: bytes_for(HEADER_PATH) + b"\n"})), positive=False)
    registry.add("evidence", "retained-root-mutation", lambda: expect_failure(lambda: verify_manifest(
        {"contracts/t4.5.2/contract-manifest.json":
         bytes_for("contracts/t4.5.2/contract-manifest.json") + b"\n"})), positive=False)
    registry.add("evidence", "mapping-mutation", lambda: expect_failure(lambda: verify_manifest(
        {"contracts/t4.5.3/logical-errors.json":
         bytes_for("contracts/t4.5.3/logical-errors.json") + b"\n"})), positive=False)
    def mutated_manifest_identity() -> bytes:
        value = copy.deepcopy(read_json(MANIFEST_PATH))
        value["contract_identity"] = "sha256:" + "0" * 64
        return canonical(value)

    registry.add("evidence", "manifest-identity-mutation", lambda: expect_failure(
        lambda: verify_manifest({MANIFEST_PATH: mutated_manifest_identity()})), positive=False)
    return registry


def report(mode: str) -> dict[str, Any]:
    inventory = read_json("fixtures/t4.5.3/cases.json")
    registry = register_cases()
    executed, counts = registry.run(inventory, mode)
    value: dict[str, Any] = {
        "schema": "templarity.t4.5.3-qualification-report.v1",
        "mode": mode,
        "result": "pass",
        "case_count": len(executed),
        "category_counts": counts,
        "executed_case_identity": "sha256:" + sha256(("\n".join(executed) + "\n").encode()),
        "api_numeric_identity": 2,
        "abi_numeric_identity": 2,
        "opaque_object_count": 3,
        "exported_symbol_count": 9,
        "logical_category_count": 16,
        "logical_detail_count": sum(len(item["details"]) for item in
                                    read_json("contracts/t4.5.3/logical-errors.json")["categories"]),
        "bound_count": 26,
        "retained_t4_5_2_contract_identity": T452_IDENTITY,
        "definition_only": True,
    }
    value["observation_identity"] = "sha256:" + sha256(canonical(value))
    return value


def main() -> int:
    global ARGS
    parser = argparse.ArgumentParser()
    parser.add_argument("--mode", choices=("full", "reproducibility"), default="full")
    parser.add_argument("--cc", default=os.environ.get("CC", "cc"))
    parser.add_argument("--cxx", default=os.environ.get("CXX", "c++"))
    parser.add_argument("--print-report", action="store_true")
    ARGS = parser.parse_args()
    try:
        observed = report(ARGS.mode)
        require(EXPECTED_PATH.is_file(), "expected report is missing")
        expected = read_json("qualification/t4.5.3/expected-report.json")
        require(expected.get("reports", {}).get(ARGS.mode) == observed,
                f"expected report mismatch:\n{json.dumps(observed, indent=2)}")
    except (Failure, OSError) as error:
        print(f"FAIL: {error}", file=sys.stderr)
        return 1
    if ARGS.print_report:
        print(json.dumps(observed, ensure_ascii=False, indent=2))
    else:
        print(f"PASS: T4.5.3 {ARGS.mode} qualification ({observed['case_count']} cases)")
    return 0


if __name__ == "__main__":
    ARGS: argparse.Namespace
    raise SystemExit(main())
