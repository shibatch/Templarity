#!/usr/bin/env python3
from __future__ import annotations

import argparse
import ctypes
import hashlib
import json
from pathlib import Path
import sys
from typing import Any


ROOT = Path(__file__).resolve().parents[2]
PROFILE = "hf-transformers-b3a36037-cpython314-jinja316-v1"
NORMALIZER = (
    "urn:templarity:normalizer:hft-b3a36037:none:v1:sha256:"
    "cefe34c1e00b9b58ba155772c30838354ec0aa526c7ceec6f8475e54808d308f"
)
CAPABILITIES = (
    "StringContent", "NullContent", "StructuredContent", "System", "Developer",
    "GenerationPrompt", "ContinueFinalMessage", "ThinkingInput", "ThinkingOption",
    "ReasoningEffort", "ModelIdentity", "ToolDefinitions", "ToolCalls", "ToolResults",
    "Documents", "ImagePlaceholder", "VideoPlaceholder", "AudioPlaceholder",
    "EnvironmentDate", "OrderedObjectObservation", "ResponseContract", "BuiltInTools",
)
EXPECTED_SOURCES = (
    (
        "mistral-7b-instruct-v0.1",
        "https://huggingface.co/mistralai/Mistral-7B-Instruct-v0.1",
        "ec5deb64f2c6e6fa90c1abf74a91d5c93a9669ca",
    ),
    (
        "mistral-7b-instruct-v0.2",
        "https://huggingface.co/mistralai/Mistral-7B-Instruct-v0.2",
        "63a8b081895390a26e140280378bc85ec8bce07a",
    ),
    (
        "mixtral-8x7b-instruct-v0.1",
        "https://huggingface.co/mistralai/Mixtral-8x7B-Instruct-v0.1",
        "eba92302a2861cdc0098cc54bc9f17cb2c47eb61",
    ),
)


class Failure(Exception):
    pass


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def canonical(value: Any, *, newline: bool = False) -> bytes:
    result = json.dumps(
        value, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False,
    ).encode()
    return result + (b"\n" if newline else b"")


def strict_json(data: bytes) -> Any:
    if data.startswith(b"\xef\xbb\xbf"):
        raise Failure("BOM is not permitted")
    try:
        text = data.decode("utf-8", "strict")
    except UnicodeDecodeError as error:
        raise Failure("invalid UTF-8") from error
    if any(0xD800 <= ord(character) <= 0xDFFF for character in text):
        raise Failure("surrogate scalar is not permitted")

    def pairs(items: list[tuple[str, Any]]) -> dict[str, Any]:
        result: dict[str, Any] = {}
        for key, value in items:
            if key in result:
                raise Failure("duplicate JSON member")
            result[key] = value
        return result

    try:
        return json.loads(
            text,
            object_pairs_hook=pairs,
            parse_float=lambda _value: (_ for _ in ()).throw(Failure("float rejected")),
            parse_constant=lambda _value: (_ for _ in ()).throw(Failure("constant rejected")),
        )
    except json.JSONDecodeError as error:
        raise Failure("invalid JSON") from error


def load(path: Path) -> Any:
    return strict_json(path.read_bytes())


def canonical_path(value: Any) -> str:
    if type(value) is not str or not value or value.startswith("/"):
        raise Failure("manifest path is not canonical")
    parts = value.split("/")
    if any(part in {"", ".", ".."} for part in parts):
        raise Failure("manifest path is not canonical")
    return value


def verify_manifest_artifacts(manifest: dict[str, Any]) -> dict[str, bytes]:
    observed: dict[str, bytes] = {}
    artifacts = manifest.get("artifacts")
    if type(artifacts) is not list or not artifacts:
        raise Failure("manifest artifact inventory is empty")
    for item in artifacts:
        if type(item) is not dict or not {"path", "bytes", "sha256"} <= set(item):
            raise Failure("manifest artifact shape mismatch")
        relative = canonical_path(item["path"])
        if relative in observed:
            raise Failure("duplicate manifest artifact")
        data = (ROOT / relative).read_bytes()
        digest = sha256(data)
        if len(data) != item["bytes"] or digest != item["sha256"]:
            raise Failure(f"artifact identity mismatch: {relative}")
        observed[relative] = data
    return observed


def record_identity(record: dict[str, Any], field: str) -> str:
    payload = {key: value for key, value in record.items() if key != field}
    return "sha256:" + sha256(canonical(payload))


def capability_bits(names: list[str]) -> int:
    if len(names) != len(set(names)):
        raise Failure("duplicate capability name")
    bits = 0
    for name in names:
        try:
            bits |= 1 << CAPABILITIES.index(name)
        except ValueError as error:
            raise Failure("unknown capability name") from error
    return bits


def authenticate_source(slug: str, url: str, revision: str,
                        oracle: dict[str, Any], artifacts: dict[str, bytes]) -> None:
    admission_relative = f"fixtures/t1.2/sources/{slug}/admission-record.json"
    container_relative = f"fixtures/t1.2/sources/{slug}/tokenizer_config.json"
    admission_bytes = artifacts[admission_relative]
    admission = strict_json(admission_bytes)
    if canonical(admission, newline=True) != admission_bytes:
        raise Failure(f"non-canonical admission record: {slug}")
    if admission.get("provenance_record_identity") != record_identity(
            admission, "provenance_record_identity"):
        raise Failure(f"admission record identity mismatch: {slug}")
    repository = admission.get("official_repository")
    if type(repository) is not dict or repository.get("url") != url or \
            repository.get("revision") != revision or \
            repository.get("source_path") != "tokenizer_config.json":
        raise Failure(f"admission repository correlation mismatch: {slug}")
    if admission.get("admission_decision", {}).get("decision") != "admitted":
        raise Failure(f"source is not admitted: {slug}")
    container_bytes = artifacts[container_relative]
    source = admission.get("source")
    if type(source) is not dict or source.get("container_bytes") != len(container_bytes) or \
            source.get("container_sha256") != "sha256:" + sha256(container_bytes):
        raise Failure(f"admission source-container mismatch: {slug}")
    container = strict_json(container_bytes)
    template = container.get("chat_template") if type(container) is dict else None
    if type(template) is not str or source.get("decoded_utf8_bytes") != len(template.encode()) or \
            source.get("sha256") != "sha256:" + sha256(template.encode()):
        raise Failure(f"admission decoded-template mismatch: {slug}")
    oracle_source = oracle.get("source")
    expected = {
        "repository_url": repository["url"],
        "revision": repository["revision"],
        "tree_identity": repository["tree_identity"],
        "source_path": repository["source_path"],
        "source_container_identity": source["container_sha256"],
        "decoded_template_identity": source["sha256"],
        "admission_record_identity": admission["provenance_record_identity"],
    }
    if oracle_source != expected:
        raise Failure(f"oracle source/admission correlation mismatch: {slug}")


def authenticate_evidence(*, complete: bool) -> list[dict[str, Any]]:
    qualification_manifest = load(ROOT / "qualification/t1.2/evidence-manifest.json")
    qualification_artifacts = verify_manifest_artifacts(qualification_manifest)
    required_manifests = {
        "contracts/t1.2/contract-manifest.json",
        "fixtures/t1.2/fixture-manifest.json",
    }
    if not required_manifests <= set(qualification_artifacts):
        raise Failure("T1.2 qualification manifest closure is incomplete")

    contract = strict_json(qualification_artifacts["contracts/t1.2/contract-manifest.json"])
    contract_artifacts = verify_manifest_artifacts(contract)
    listing = b"".join(
        (item["path"] + "\0" + item["sha256"] + "\n").encode()
        for item in contract["artifacts"]
    )
    if contract.get("contract_identity") != "sha256:" + sha256(listing):
        raise Failure("T1.2 contract identity mismatch")

    fixture = strict_json(qualification_artifacts["fixtures/t1.2/fixture-manifest.json"])
    fixture_artifacts = verify_manifest_artifacts(fixture)
    plan_bytes = contract_artifacts["contracts/t1.2/capture-plan.json"]
    plan = strict_json(plan_bytes)
    plan_identity = "sha256:" + sha256(plan_bytes)
    if plan.get("schema") != "templarity.t1.2-capture-plan.v2" or \
            plan.get("compatibility_profile") != PROFILE or len(plan.get("cases", [])) != 27:
        raise Failure("T1.2 capture plan mismatch")

    oracles: list[dict[str, Any]] = []
    for slug, url, revision in EXPECTED_SOURCES:
        relative = f"fixtures/t1.2/oracles/{slug}.json"
        if relative not in fixture_artifacts:
            raise Failure(f"oracle is not authenticated by fixture manifest: {slug}")
        oracle_bytes = fixture_artifacts[relative]
        oracle = strict_json(oracle_bytes)
        if canonical(oracle, newline=True) != oracle_bytes or \
                oracle.get("record_identity") != record_identity(oracle, "record_identity"):
            raise Failure(f"oracle record identity mismatch: {slug}")
        capture = oracle.get("capture")
        if type(capture) is not dict or capture.get("compatibility_profile") != PROFILE or \
                capture.get("capture_plan_identity") != plan_identity or \
                len(oracle.get("cases", [])) != 27:
            raise Failure(f"oracle capture correlation mismatch: {slug}")
        authenticate_source(slug, url, revision, oracle, fixture_artifacts)
        for item in oracle["cases"]:
            if item.get("request_identity") != "sha256:" + sha256(canonical(item.get("request"))):
                raise Failure(f"request identity mismatch: {slug}/{item.get('id')}")
            if item.get("outer_call") != {
                    "compatibility_profile": PROFILE, "fallback_policy": "AllowPython"}:
                raise Failure(f"outer-call correlation mismatch: {slug}/{item.get('id')}")
            outcome = item.get("outcome")
            if type(outcome) is not dict or outcome.get("kind") not in {"success", "error"}:
                raise Failure(f"oracle outcome mismatch: {slug}/{item.get('id')}")
            if outcome["kind"] == "success":
                result = outcome.get("result")
                if outcome.get("result_identity") != "sha256:" + sha256(canonical(result)):
                    raise Failure(f"result identity mismatch: {slug}/{item.get('id')}")
        oracles.append(oracle)

    if complete:
        case_ids = [item["id"] for item in plan["cases"]]
        first_cases = oracles[0]["cases"]
        if [item["id"] for item in first_cases] != case_ids or \
                any(oracle["cases"] != first_cases for oracle in oracles[1:]):
            raise Failure("the three oracle records do not contain one identical case set")
        exercised_bits = sorted({
            capability_bits(derived_capabilities(item["request"])) for item in first_cases
        })
        if exercised_bits != [0, 1, 2, 3, 9, 11, 33, 65, 8193]:
            raise Failure("retained matrix does not derive the expected nine requirements tuples")
        equivalence = strict_json(
            fixture_artifacts["fixtures/t1.2/equivalence-report.json"])
        if equivalence.get("capture_plan_identity") != plan_identity or \
                equivalence.get("exercised_case_ids") != case_ids or \
                equivalence.get("result") != "equivalent_within_exercised_scope" or \
                equivalence.get("decoded_template_identity") != \
                oracles[0]["source"]["decoded_template_identity"]:
            raise Failure("T1.2 equivalence evidence mismatch")
        expected_members = [
            {
                "repository_url": url,
                "revision": revision,
                "oracle_path": f"fixtures/t1.2/oracles/{slug}.json",
                "oracle_record_identity": oracle["record_identity"],
            }
            for (slug, url, revision), oracle in zip(EXPECTED_SOURCES, oracles, strict=True)
        ]
        if equivalence.get("members") != expected_members:
            raise Failure("T1.2 equivalence-member correlation mismatch")
    return oracles


class StringView(ctypes.Structure):
    _fields_ = [("data", ctypes.c_void_p), ("size", ctypes.c_size_t)]


class OptionalString(ctypes.Structure):
    _fields_ = [("presence", ctypes.c_int32), ("reserved_zero", ctypes.c_uint32),
                ("value", StringView)]


class InformationString(ctypes.Structure):
    _fields_ = [("state", ctypes.c_int32), ("reserved_zero", ctypes.c_uint32),
                ("value", StringView)]


LIMIT_NAMES = (
    "request_json", "json_nesting", "json_nodes", "templates", "template_name",
    "template_source", "template_sources_total", "messages", "role",
    "content_blocks_per_message", "content_blocks_total", "text_or_reasoning_value",
    "text_values_total", "reasoning_values_total", "tool_definitions", "tool_calls",
    "tool_results", "tool_or_function_name", "tool_call_id",
    "tool_definitions_and_arguments", "documents", "documents_raw_slice",
    "ordered_object_members", "ordered_object_key", "media_blocks", "media_id",
    "media_metadata", "special_tokens", "special_token_name", "special_token_value",
    "special_token_values_total", "built_in_tools", "option_non_identity_string",
    "profile_or_authenticated_identity", "rendered_utf8", "media_annotations",
    "emitted_media_literal", "media_required_metadata_names",
    "media_required_metadata_name", "fixed_media_expansion_count",
    "media_count_validation_rule", "tokenizer_mode", "logical_capability_set",
    "canonicalizer_version", "result_metadata", "concurrent_renders",
    "queued_worker_requests", "worker_startup_timeout_ms", "worker_handshake_timeout_ms",
    "worker_render_timeout_ms", "worker_shutdown_timeout_ms", "worker_frame_payload_bytes",
    "diagnostic_bytes", "retained_availability_observations",
)


class Limits(ctypes.Structure):
    _fields_ = [
        ("struct_size", ctypes.c_size_t), ("abi_version", ctypes.c_uint32),
        ("reserved_zero", ctypes.c_uint32),
    ] + [(name, ctypes.c_uint64) for name in LIMIT_NAMES]


class RendererConfig(ctypes.Structure):
    _fields_ = [
        ("struct_size", ctypes.c_size_t), ("abi_version", ctypes.c_uint32),
        ("reserved_zero", ctypes.c_uint32), ("worker_discovery", ctypes.c_int32),
        ("registry_source", ctypes.c_int32), ("reserved_zero_2", ctypes.c_uint32),
        ("external_registry_path", StringView), ("external_registry_sha256", StringView),
        ("worker_executable", StringView), ("limits", Limits),
    ]


class RenderRequest(ctypes.Structure):
    _fields_ = [
        ("struct_size", ctypes.c_size_t), ("abi_version", ctypes.c_uint32),
        ("reserved_zero", ctypes.c_uint32), ("request_json", StringView),
        ("compatibility_profile", StringView), ("fallback_policy", ctypes.c_int32),
        ("reserved_zero_2", ctypes.c_uint32),
    ]


class RequirementsInfo(ctypes.Structure):
    _fields_ = [
        ("struct_size", ctypes.c_size_t), ("abi_version", ctypes.c_uint32),
        ("reserved_zero", ctypes.c_uint32), ("compatibility_profile", StringView),
        ("render_input_normalizer_identity", StringView),
        ("processor_identity", OptionalString), ("required_capability_bits", ctypes.c_uint64),
    ]


class ResultInfo(ctypes.Structure):
    _fields_ = [
        ("struct_size", ctypes.c_size_t), ("abi_version", ctypes.c_uint32),
        ("reserved_zero", ctypes.c_uint32), ("backend", ctypes.c_int32),
        ("reserved_zero_2", ctypes.c_uint32), ("required_capability_bits", ctypes.c_uint64),
        ("exercised_capability_bits", ctypes.c_uint64), ("rendered_utf8", StringView),
        ("selected_template_name", OptionalString), ("raw_hash", StringView),
        ("canonical_hash", OptionalString), ("canonicalizer_version", OptionalString),
        ("compatibility_profile", StringView), ("render_input_normalizer_identity", StringView),
        ("registry_semantic_identity", OptionalString),
        ("registry_entry_identity", OptionalString),
        ("native_formatter_identity", OptionalString),
        ("response_contract_identity", OptionalString),
        ("tokenization_contract_json", StringView),
    ]


class FallbackInfo(ctypes.Structure):
    _fields_ = [
        ("struct_size", ctypes.c_size_t), ("abi_version", ctypes.c_uint32),
        ("reserved_zero", ctypes.c_uint32), ("state", ctypes.c_int32),
        ("reserved_zero_2", ctypes.c_uint32), ("observation_generation", ctypes.c_uint64),
        ("worker_session_identity", InformationString),
        ("worker_protocol_identity", InformationString),
        ("worker_implementation_identity", InformationString),
        ("reference_environment_identity", InformationString), ("diagnostic", StringView),
    ]


class ErrorInfo(ctypes.Structure):
    _fields_ = [
        ("struct_size", ctypes.c_size_t), ("abi_version", ctypes.c_uint32),
        ("reserved_zero", ctypes.c_uint32), ("status", ctypes.c_int32),
        ("detail", ctypes.c_int32), ("fallback_state", ctypes.c_int32),
        ("has_fallback_requirements", ctypes.c_uint32),
        ("fallback_requirements", ctypes.c_void_p),
        ("registry_semantic_identity", InformationString), ("diagnostic", StringView),
    ]


def configure_library(path: Path) -> ctypes.CDLL:
    library = ctypes.CDLL(str(path))
    pointer = ctypes.POINTER(ctypes.c_void_p)
    library.templarity_renderer_create.argtypes = [ctypes.POINTER(RendererConfig), pointer, pointer]
    library.templarity_renderer_create.restype = ctypes.c_int32
    library.templarity_renderer_close.argtypes = [ctypes.c_void_p, pointer]
    library.templarity_renderer_close.restype = ctypes.c_int32
    library.templarity_renderer_release.argtypes = [ctypes.c_void_p]
    library.templarity_renderer_release.restype = ctypes.c_int32
    library.templarity_renderer_create_requirements.argtypes = [
        ctypes.c_void_p, ctypes.POINTER(RenderRequest), pointer, pointer]
    library.templarity_renderer_create_requirements.restype = ctypes.c_int32
    library.templarity_fallback_requirements_get_info.argtypes = [
        ctypes.c_void_p, ctypes.POINTER(RequirementsInfo)]
    library.templarity_fallback_requirements_get_info.restype = ctypes.c_int32
    library.templarity_fallback_requirements_release.argtypes = [ctypes.c_void_p]
    library.templarity_fallback_requirements_release.restype = None
    library.templarity_renderer_get_fallback_info.argtypes = [
        ctypes.c_void_p, ctypes.c_void_p, pointer, pointer]
    library.templarity_renderer_get_fallback_info.restype = ctypes.c_int32
    library.templarity_fallback_snapshot_get_info.argtypes = [
        ctypes.c_void_p, ctypes.POINTER(FallbackInfo)]
    library.templarity_fallback_snapshot_get_info.restype = ctypes.c_int32
    library.templarity_fallback_snapshot_release.argtypes = [ctypes.c_void_p]
    library.templarity_fallback_snapshot_release.restype = None
    library.templarity_renderer_render.argtypes = [
        ctypes.c_void_p, ctypes.POINTER(RenderRequest), pointer, pointer]
    library.templarity_renderer_render.restype = ctypes.c_int32
    library.templarity_render_result_get_info.argtypes = [ctypes.c_void_p,
                                                           ctypes.POINTER(ResultInfo)]
    library.templarity_render_result_get_info.restype = ctypes.c_int32
    library.templarity_render_result_release.argtypes = [ctypes.c_void_p]
    library.templarity_render_result_release.restype = None
    library.templarity_error_get_info.argtypes = [ctypes.c_void_p, ctypes.POINTER(ErrorInfo)]
    library.templarity_error_get_info.restype = ctypes.c_int32
    library.templarity_error_release.argtypes = [ctypes.c_void_p]
    library.templarity_error_release.restype = None
    return library


def retained_view(data: bytes) -> tuple[StringView, ctypes.Array[Any]]:
    storage = ctypes.create_string_buffer(data)
    return StringView(ctypes.cast(storage, ctypes.c_void_p), len(data)), storage


def view_bytes(value: StringView) -> bytes:
    if value.size == 0:
        return b""
    if not value.data:
        raise Failure("non-empty ABI view has a null pointer")
    return ctypes.string_at(value.data, value.size)


def optional_value(value: OptionalString) -> str | None:
    if value.presence == 1:
        if value.value.data or value.value.size:
            raise Failure("null optional string has a value")
        return None
    if value.presence != 2:
        raise Failure("unexpected optional-string presence")
    return view_bytes(value.value).decode()


def make_request(case: dict[str, Any], policy: int = 2) -> tuple[RenderRequest, list[Any]]:
    request_bytes = canonical(case["request"])
    request_view, request_storage = retained_view(request_bytes)
    profile_view, profile_storage = retained_view(PROFILE.encode())
    request = RenderRequest(
        ctypes.sizeof(RenderRequest), 1, 0, request_view, profile_view, policy, 0,
    )
    return request, [request_storage, profile_storage]


def create_renderer(library: ctypes.CDLL, worker: Path) -> ctypes.c_void_p:
    worker_view, worker_storage = retained_view(str(worker).encode())
    config = RendererConfig()
    config.struct_size = ctypes.sizeof(RendererConfig)
    config.abi_version = 1
    config.worker_discovery = 2
    config.registry_source = 0
    config.worker_executable = worker_view
    config.limits.struct_size = ctypes.sizeof(Limits)
    config.limits.abi_version = 1
    renderer = ctypes.c_void_p()
    error = ctypes.c_void_p()
    status = library.templarity_renderer_create(ctypes.byref(config), ctypes.byref(renderer),
                                                 ctypes.byref(error))
    _ = worker_storage
    if status != 0 or not renderer.value or error.value:
        if error.value:
            library.templarity_error_release(error)
        if renderer.value:
            library.templarity_renderer_release(renderer)
        raise Failure(f"renderer creation failed: status={status}")
    return renderer


def close_renderer(library: ctypes.CDLL, renderer: ctypes.c_void_p) -> None:
    error = ctypes.c_void_p(1)
    status = library.templarity_renderer_close(renderer, ctypes.byref(error))
    has_error = bool(error.value)
    if has_error:
        library.templarity_error_release(error)
    release_status = library.templarity_renderer_release(renderer)
    if status != 0 or has_error:
        raise Failure(f"renderer close failed: status={status}")
    if release_status != 0:
        raise Failure("renderer release failed")


def requirements(library: ctypes.CDLL, renderer: ctypes.c_void_p, request: RenderRequest,
                 expected_bits: int) -> ctypes.c_void_p:
    handle = ctypes.c_void_p(1)
    error = ctypes.c_void_p(1)
    status = library.templarity_renderer_create_requirements(
        renderer, ctypes.byref(request), ctypes.byref(handle), ctypes.byref(error))
    if status != 0 or not handle.value or error.value:
        if error.value:
            library.templarity_error_release(error)
        raise Failure(f"requirements creation failed: status={status}")
    info = RequirementsInfo()
    info.struct_size = ctypes.sizeof(RequirementsInfo)
    info.abi_version = 1
    if library.templarity_fallback_requirements_get_info(handle, ctypes.byref(info)) != 0 or \
            view_bytes(info.compatibility_profile).decode() != PROFILE or \
            view_bytes(info.render_input_normalizer_identity).decode() != NORMALIZER or \
            info.processor_identity.presence != 1 or info.required_capability_bits != expected_bits:
        library.templarity_fallback_requirements_release(handle)
        raise Failure("public requirements information mismatch")
    return handle


def ready_session(library: ctypes.CDLL, renderer: ctypes.c_void_p,
                  requirement: ctypes.c_void_p) -> str:
    snapshot = ctypes.c_void_p(1)
    error = ctypes.c_void_p(1)
    status = library.templarity_renderer_get_fallback_info(
        renderer, requirement, ctypes.byref(snapshot), ctypes.byref(error))
    if status != 0 or not snapshot.value or error.value:
        if error.value:
            library.templarity_error_release(error)
        raise Failure("non-probing fallback snapshot failed")
    try:
        info = FallbackInfo()
        info.struct_size = ctypes.sizeof(FallbackInfo)
        info.abi_version = 1
        if library.templarity_fallback_snapshot_get_info(snapshot, ctypes.byref(info)) != 0 or \
                info.state != 11 or info.worker_session_identity.state != 2:
            raise Failure("fallback did not remain Ready after a reference outcome")
        return view_bytes(info.worker_session_identity.value).decode()
    finally:
        library.templarity_fallback_snapshot_release(snapshot)


def verify_result(library: ctypes.CDLL, handle: ctypes.c_void_p,
                  expected: dict[str, Any]) -> None:
    info = ResultInfo()
    info.struct_size = ctypes.sizeof(ResultInfo)
    info.abi_version = 1
    if library.templarity_render_result_get_info(handle, ctypes.byref(info)) != 0:
        raise Failure("result getter failed")
    required_bits = capability_bits(expected["required_capabilities"])
    exercised_bits = capability_bits(expected["exercised_capabilities"])
    ordinary = {
        "rendered_utf8": view_bytes(info.rendered_utf8).decode(),
        "raw_hash": view_bytes(info.raw_hash).decode(),
        "compatibility_profile": view_bytes(info.compatibility_profile).decode(),
        "render_input_normalizer_identity": view_bytes(
            info.render_input_normalizer_identity).decode(),
    }
    if info.backend != 2 or ordinary != {key: expected[key] for key in ordinary} or \
            info.required_capability_bits != required_bits or \
            info.exercised_capability_bits != exercised_bits:
        raise Failure("public result scalar mismatch")
    optionals = {
        "selected_template_name": optional_value(info.selected_template_name),
        "canonical_hash": optional_value(info.canonical_hash),
        "canonicalizer_version": optional_value(info.canonicalizer_version),
        "registry_semantic_identity": optional_value(info.registry_semantic_identity),
        "registry_entry_identity": optional_value(info.registry_entry_identity),
        "native_formatter_identity": optional_value(info.native_formatter_identity),
        "response_contract_identity": optional_value(info.response_contract_identity),
    }
    if optionals != {key: expected[key] for key in optionals}:
        raise Failure("public result optional identity mismatch")
    tokenization = view_bytes(info.tokenization_contract_json)
    expected_tokenization = canonical(expected["tokenization_contract"])
    if tokenization != expected_tokenization or strict_json(tokenization) != \
            expected["tokenization_contract"]:
        raise Failure("canonical tokenization contract mismatch")


def verify_error(library: ctypes.CDLL, handle: ctypes.c_void_p,
                 expected: dict[str, Any]) -> None:
    exception_type = expected["exception_type"]
    expected_pair = (12, 44) if exception_type == "jinja2.exceptions.UndefinedError" else (16, 0)
    if exception_type not in {
            "jinja2.exceptions.UndefinedError", "jinja2.exceptions.TemplateError",
            "builtins.TypeError"}:
        raise Failure("unexpected retained reference exception type")
    info = ErrorInfo()
    info.struct_size = ctypes.sizeof(ErrorInfo)
    info.abi_version = 1
    if library.templarity_error_get_info(handle, ctypes.byref(info)) != 0 or \
            (info.status, info.detail) != expected_pair or info.fallback_state != 0 or \
            info.has_fallback_requirements != 0 or info.fallback_requirements:
        raise Failure("stable public error mapping mismatch")


def execute_cases(library: ctypes.CDLL, worker: Path, cases: list[dict[str, Any]],
                  *, include_errors: bool) -> tuple[int, int]:
    successes = [item for item in cases if item["outcome"]["kind"] == "success"]
    errors = [item for item in cases if item["outcome"]["kind"] == "error"]
    if len(successes) != 17 or len(errors) != 10:
        raise Failure("retained oracle count is not 17 success / 10 error")
    sequence = successes
    if include_errors:
        sequence = []
        for error_case, success_case in zip(errors, successes, strict=False):
            sequence.extend((error_case, success_case))
        sequence.extend(successes[len(errors):])
    renderer = create_renderer(library, worker)
    pending_error_session: str | None = None
    observed_successes = 0
    observed_errors = 0
    try:
        for case in sequence:
            expected = case["outcome"]
            expected_bits = capability_bits(
                expected["result"]["required_capabilities"]
                if expected["kind"] == "success" else derived_capabilities(case["request"])
            )
            request, retained = make_request(case)
            requirement = requirements(library, renderer, request, expected_bits)
            result = ctypes.c_void_p(1)
            error = ctypes.c_void_p(1)
            try:
                status = library.templarity_renderer_render(
                    renderer, ctypes.byref(request), ctypes.byref(result), ctypes.byref(error))
                _ = retained
                if expected["kind"] == "success":
                    if status != 0 or not result.value or error.value:
                        raise Failure(f"public success failed: {case['id']} status={status}")
                    verify_result(library, result, expected["result"])
                    observed_successes += 1
                else:
                    if result.value or not error.value:
                        raise Failure(f"public error was not failure-atomic: {case['id']}")
                    verify_error(library, error, expected["error"])
                    if status not in {12, 16}:
                        raise Failure(f"public error status mismatch: {case['id']}")
                    observed_errors += 1
                session = ready_session(library, renderer, requirement)
                if pending_error_session is not None and session != pending_error_session:
                    raise Failure("template error terminated the reusable worker session")
                pending_error_session = session if expected["kind"] == "error" else None
            finally:
                if result.value:
                    library.templarity_render_result_release(result)
                if error.value:
                    library.templarity_error_release(error)
                library.templarity_fallback_requirements_release(requirement)
    finally:
        close_renderer(library, renderer)
    return observed_successes, observed_errors


def derived_capabilities(request: dict[str, Any]) -> list[str]:
    names: set[str] = set()
    for message in request["messages"]:
        if "content" in message:
            names.add("NullContent" if message["content"] is None else "StringContent")
        if message["role"] == "system":
            names.add("System")
        elif message["role"] == "developer":
            names.add("Developer")
        elif message["role"] == "tool":
            names.add("ToolResults")
    if "add_generation_prompt" in request["options"]:
        names.add("GenerationPrompt")
    if "continue_final_message" in request["options"]:
        names.add("ContinueFinalMessage")
    return [name for name in CAPABILITIES if name in names]


def verify_compare_fail_closed(library: ctypes.CDLL, nonexistent_worker: Path,
                               case: dict[str, Any]) -> None:
    if nonexistent_worker.exists() or not nonexistent_worker.is_absolute():
        raise Failure("nonexistent worker proof path is invalid")
    renderer = create_renderer(library, nonexistent_worker)
    try:
        request, retained = make_request(case, policy=3)
        result = ctypes.c_void_p(1)
        error = ctypes.c_void_p(1)
        status = library.templarity_renderer_render(
            renderer, ctypes.byref(request), ctypes.byref(result), ctypes.byref(error))
        _ = retained
        if status != 6 or result.value or not error.value:
            raise Failure("CompareWithPython did not fail before worker startup")
        try:
            info = ErrorInfo()
            info.struct_size = ctypes.sizeof(ErrorInfo)
            info.abi_version = 1
            if library.templarity_error_get_info(error, ctypes.byref(info)) != 0 or \
                    (info.status, info.detail) != (6, 61):
                raise Failure("CompareWithPython fail-closed detail mismatch")
        finally:
            library.templarity_error_release(error)
        if nonexistent_worker.exists():
            raise Failure("CompareWithPython contacted the nonexistent worker path")
    finally:
        close_renderer(library, renderer)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--mode", required=True, choices=("full", "reproducibility"))
    parser.add_argument("--library", required=True, type=Path)
    parser.add_argument("--worker", required=True, type=Path)
    parser.add_argument("--nonexistent-worker", type=Path)
    arguments = parser.parse_args()
    if sys.implementation.name != "cpython" or sys.version_info[:3] != (3, 14, 4):
        raise Failure("qualification requires exact CPython 3.14.4")
    library_path = arguments.library.resolve()
    worker_path = arguments.worker.resolve()
    if not library_path.is_file() or not worker_path.is_file() or not worker_path.is_absolute():
        raise Failure("library and worker must be existing absolute files")
    oracles = authenticate_evidence(complete=arguments.mode == "full")
    library = configure_library(library_path)
    successes, errors = execute_cases(
        library, worker_path, oracles[0]["cases"], include_errors=arguments.mode == "full")
    if arguments.mode == "full":
        if arguments.nonexistent_worker is None:
            raise Failure("--nonexistent-worker is required in full mode")
        verify_compare_fail_closed(library, arguments.nonexistent_worker,
                                   oracles[0]["cases"][0])
        print(
            "PASS: T3.5 authenticated 3 equivalent records and executed "
            f"{successes} success / {errors} error unique public-ABI cases"
        )
    else:
        print(f"PASS: T3.5 positive reproducibility executed {successes} success cases")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Failure as error:
        print(f"FAIL: {error}", file=sys.stderr)
        raise SystemExit(1) from None
