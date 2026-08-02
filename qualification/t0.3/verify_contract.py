#!/usr/bin/env python3
"""Offline qualification-only verifier for the frozen T0.3 contract."""

import argparse
import hashlib
import json
import re
import socket
import subprocess
import sys
from pathlib import Path

from jsonschema import Draft202012Validator
from referencing import Registry, Resource

ROOT = Path(__file__).resolve().parents[2]
CHECK_NAMES = (
    "schemas", "valid_messages", "invalid_case_inventory",
    "executable_schema_mutations", "contexts", "capabilities", "numeric_maps",
    "limits", "framing", "transition_inventory", "header", "dependencies",
    "manifests", "frozen_baseline", "documentation",
)


def strict_pairs(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"duplicate JSON key: {key}")
        result[key] = value
    return result


def load(path):
    return json.loads((ROOT / path).read_text(encoding="utf-8"), object_pairs_hook=strict_pairs)


def digest(path):
    data = (ROOT / path).read_bytes()
    return len(data), hashlib.sha256(data).hexdigest()


def header_constants(text):
    values = {}
    for name, number in re.findall(r"\b(TEMPLARITY_[A-Z0-9_]+)\s*=\s*([0-9]+)", text):
        values[name] = int(number)
    for name, bit in re.findall(r"#define\s+(TEMPLARITY_CAPABILITY_[A-Z0-9_]+)\s+\(UINT64_C\(1\) << ([0-9]+)\)", text):
        values[name] = 1 << int(bit)
    return values


def check_schemas(state):
    paths = [
        "schemas/templarity.render-request.v1.schema.json",
        "schemas/templarity.render-result.v1.schema.json",
        "schemas/templarity.tokenization-contract.v1.schema.json",
        "schemas/templarity.normalizer-contract.v1.schema.json",
        "schemas/templarity.worker-message.v1.schema.json",
    ]
    schemas = [load(path) for path in paths]
    for schema in schemas:
        Draft202012Validator.check_schema(schema)
    state["schemas"] = schemas
    state["registry"] = Registry().with_resources(
        (schema["$id"], Resource.from_contents(schema)) for schema in schemas
    )
    return len(schemas)


def check_valid_messages(state):
    if "schemas" not in state:
        check_schemas(state)
    worker = state["schemas"][-1]
    validator = Draft202012Validator(worker, registry=state["registry"])
    manifest = load("fixtures/t0.3/fixture-manifest.json")
    entries = manifest["valid_worker_messages"]
    if not entries:
        raise AssertionError("zero valid worker messages")
    seen = set()
    for entry in entries:
        data = load(entry["path"])
        validator.validate(data)
        if data["message"] in seen:
            raise AssertionError("duplicate valid message discriminator")
        seen.add(data["message"])
    required = {"renderer_hello", "worker_hello", "self_test_result", "render_request", "render_success", "render_failure", "shutdown_request", "shutdown_ack", "protocol_failure"}
    if seen != required:
        raise AssertionError(f"message coverage mismatch: {seen ^ required}")
    return len(entries)


def check_invalid_case_inventory(state):
    cases = load("fixtures/t0.3/invalid-cases.json")["cases"]
    if not cases:
        raise AssertionError("zero invalid cases")
    ids = [case["id"] for case in cases]
    if len(ids) != len(set(ids)):
        raise AssertionError("duplicate invalid case id")
    by_id = {case["id"]: case for case in cases}
    expected_layers = {
        "abi_validation": {"abi-null-pointer", "abi-struct-too-small", "abi-struct-larger-nonzero", "abi-version", "abi-reserved", "abi-null-nonzero-view", "abi-presence-absent-nonempty", "abi-presence-null-nonempty", "abi-unknown-enum", "abi-unknown-capability-bit", "abi-operational-limit-over-hard", "abi-frame-limit-incoherent", "abi-output-failure-atomic"},
        "negative_control": {"abi-struct-exact", "abi-struct-larger-zero", "abi-presence-value-empty", "logical-exact-fit", "diagnostic-exact-fit", "fallback-zero-capabilities", "fallback-multiple-capabilities", "frame-exact-fit"},
        "configuration": {"worker-explicit-relative-path", "registry-external-missing-digest", "registry-digest-mismatch", "registry-invalid-semantics"},
        "allocation": {"abi-emergency-oom"},
        "ownership": {"abi-wrong-library-release"},
        "strict_decode": {"invalid-utf8", "duplicate-key", "frame-invalid-utf8", "frame-utf8-bom", "frame-decoded-surrogate", "frame-duplicate-key", "protocol-noncanonical-integer"},
        "limit": {"logical-one-over", "abi-logical-limit-config-over", "logical-result-oversized", "worker-hello-combination-one-over"},
        "admission": {"worker-queue-saturated", "render-concurrency-saturated"},
        "error_construction": {"diagnostic-one-over"},
        "lifecycle": {"closed-renderer", "close-drain-timeout", "close-no-restart"},
        "comparison": {"compare-result-mismatch", "compare-error-mismatch"},
        "tuple": {"fallback-unsupported-profile", "fallback-unsupported-normalizer", "fallback-unsupported-processor", "fallback-unsupported-capabilities", "fallback-fieldwise-trap", "fallback-null-vs-value-processor"},
        "observation": {"fallback-unknown-no-contact", "fallback-evicted-no-contact", "fallback-stale-snapshot", "fallback-restart-session", "fallback-generation-overflow"},
        "framing": {"frame-one-over", "frame-truncated-prefix", "frame-truncated-body"},
        "schema": {"render-failure-detail-mismatch", "renderer-hello-missing-effective-limits", "message-unknown-field", "worker-hello-duplicate-tuple", "message-unknown", "protocol-version-unknown"},
        "correlation": {"session-id-mismatch", "worker-hello-nonce-mismatch", "effective-limits-identity-mismatch", "effective-limits-echo-mismatch", "request-id-mismatch"},
        "sequence": {"response-out-of-order", "request-id-exhaustion"},
        "phase_mapping": {"protocol-failure-before-worker-hello", "protocol-failure-before-self-test", "protocol-failure-during-shutdown"},
        "protocol_mapping": {"protocol-failure-invalid-message", "protocol-failure-unsupported-version", "protocol-failure-invalid-sequence", "protocol-failure-invalid-limits", "protocol-failure-internal-worker"},
        "logical_schema": {"logical-result-invalid-schema"},
        "logical_correlation": {"result-requirements-mismatch", "effective-limits-frame-mismatch"},
        "transport": {"worker-eof-before-request", "worker-eof-during-request", "worker-eof-after-response"},
        "timeout": {"worker-render-timeout"},
    }
    expected_by_id = {ident: layer for layer, identifiers in expected_layers.items() for ident in identifiers}
    if set(by_id) != set(expected_by_id):
        raise AssertionError(f"invalid case inventory mismatch: {set(by_id) ^ set(expected_by_id)}")
    for ident, layer in expected_by_id.items():
        if by_id[ident]["layer"] != layer:
            raise AssertionError(f"invalid case layer mismatch: {ident}")
    result_context_paths = {item["result_message"] for item in load("fixtures/t0.3/fixture-manifest.json")["result_contexts"]}
    for case in cases:
        if "base" not in case:
            continue
        base = load(case["base"])
        if base.get("message") in {"render_success", "render_failure"} and case["base"] not in result_context_paths:
            raise AssertionError(f"result-based invalid case has no resolvable context: {case['id']}")
    exact = {
        "abi-unknown-capability-bit": ("abi_validation", "InvalidArgument/UnknownCapabilityBits"),
        "invalid-utf8": ("strict_decode", "InvalidUtf8/InvalidUtf8"),
        "duplicate-key": ("strict_decode", "InvalidRequest/JsonDuplicateKey"),
        "fallback-unsupported-processor": ("tuple", "UnsupportedProcessor"),
        "frame-one-over": ("framing", "WorkerFailure/WorkerInvalidResponse before body allocation; terminate"),
        "worker-render-timeout": ("timeout", "WorkerFailure/WorkerTimeout; terminate and reap; no retry"),
        "close-drain-timeout": ("lifecycle", "WorkerFailure/WorkerTimeout; force terminate; Closed"),
    }
    for ident, (layer, expected) in exact.items():
        case = by_id[ident]
        if case["layer"] != layer or case.get("expected", case.get("expected_state")) != expected:
            raise AssertionError(f"invalid case contract mismatch: {ident}")
    protocol_mapping = load("contracts/t0.3/worker-protocol.json")["protocol_failure_mapping"]
    if protocol_mapping["receipt_slots"] != ["awaiting_worker_hello", "awaiting_self_test_result", "awaiting_render_response", "ready_idle", "awaiting_shutdown_ack"]:
        raise AssertionError("protocol failure receipt-slot mismatch")
    phases = protocol_mapping["phases"]
    if set(phases) != {"handshake_before_ready", "ready_render_active", "ready_idle", "closing_awaiting_shutdown_ack"}:
        raise AssertionError("protocol failure phase inventory mismatch")
    protocol_reasons = phases["ready_render_active"]
    reason_cases = {
        "invalid_message":"protocol-failure-invalid-message",
        "unsupported_version":"protocol-failure-unsupported-version",
        "invalid_sequence":"protocol-failure-invalid-sequence",
        "invalid_limits":"protocol-failure-invalid-limits",
        "internal_worker_failure":"protocol-failure-internal-worker",
    }
    for reason, ident in reason_cases.items():
        if protocol_reasons[reason] not in by_id[ident]["expected"]:
            raise AssertionError(f"protocol failure inventory mismatch: {reason}")
    expected_active = {
        "invalid_message":"WorkerFailure/WorkerInvalidResponse",
        "unsupported_version":"WorkerFailure/WorkerIncompatibleProtocol",
        "invalid_sequence":"WorkerFailure/WorkerInvalidResponse",
        "invalid_limits":"WorkerFailure/WorkerIncompatibleProtocol",
        "internal_worker_failure":"WorkerFailure/WorkerGeneralFailure",
    }
    if any(protocol_reasons[reason] != result for reason, result in expected_active.items()):
        raise AssertionError("protocol failure active-render reason mapping mismatch")
    handshake_phase = phases["handshake_before_ready"]
    expected_observations = {
        "invalid_message":"HandshakeFailed", "unsupported_version":"IncompatibleProtocol",
        "invalid_sequence":"HandshakeFailed", "invalid_limits":"IncompatibleProtocol",
        "internal_worker_failure":"HandshakeFailed",
    }
    for reason, observation in expected_observations.items():
        entry = handshake_phase[reason]
        if entry != {
            "observation":observation,
            "explicit_probe":f"Ok with {observation} snapshot",
            "lazy_render":f"FallbackUnavailable/Worker{'HandshakeFailed' if observation == 'HandshakeFailed' else 'IncompatibleProtocol'}",
        }:
            raise AssertionError(f"protocol failure handshake reason mapping mismatch: {reason}")
    if "do not treat the unestablished value as identity authority" not in handshake_phase["session_identity"]:
        raise AssertionError("protocol failure pre-hello identity rule missing")
    handshake = handshake_phase["invalid_sequence"]
    for ident in ("protocol-failure-before-worker-hello", "protocol-failure-before-self-test"):
        expected = by_id[ident]["expected"]
        if handshake["explicit_probe"] not in expected or handshake["lazy_render"] not in expected:
            raise AssertionError(f"protocol failure handshake-phase mismatch: {ident}")
    shutdown = phases["closing_awaiting_shutdown_ack"]
    for reason, result in expected_active.items():
        if shutdown[reason] != f"close returns {result}":
            raise AssertionError(f"protocol failure shutdown reason mapping mismatch: {reason}")
    if phases["ready_idle"] != {"api_result":"no API call fails", "fallback_state":"all Ready observations for the session become WorkerLost"}:
        raise AssertionError("protocol failure Ready-idle mapping mismatch")
    shutdown_expected = by_id["protocol-failure-during-shutdown"]["expected"]
    if shutdown["invalid_sequence"].removeprefix("close returns ") not in shutdown_expected or shutdown["resulting_renderer_state"] not in shutdown_expected:
        raise AssertionError("protocol failure shutdown-phase mismatch")
    return len(cases)


def check_executable_schema_mutations(state):
    if "schemas" not in state:
        check_schemas(state)
    validator = Draft202012Validator(state["schemas"][-1], registry=state["registry"])
    unknown = load("fixtures/t0.3/valid/shutdown-request.json")
    unknown["message"] = "unknown"
    version = load("fixtures/t0.3/valid/renderer-hello.json")
    version["protocol_version"] = 2
    detail = load("fixtures/t0.3/valid/render-failure.json")
    detail["detail"] = 42
    extra = load("fixtures/t0.3/valid/shutdown-request.json")
    extra["extra"] = True
    duplicate = load("fixtures/t0.3/valid/worker-hello.json")
    duplicate["supported_combinations"].append(duplicate["supported_combinations"][0])
    missing_limits = load("fixtures/t0.3/valid/renderer-hello.json")
    del missing_limits["effective_limits"]
    instances = (unknown, version, detail, extra, duplicate, missing_limits)
    for instance in instances:
        if validator.is_valid(instance):
            raise AssertionError("schema-negative worker mutation passed")
    return len(instances)


def check_contexts(state):
    request = load("fixtures/t0.3/valid/render-request.json")
    success = load("fixtures/t0.3/valid/render-success.json")
    renderer_hello = load("fixtures/t0.3/valid/renderer-hello.json")
    worker_hello = load("fixtures/t0.3/valid/worker-hello.json")
    manifest = load("fixtures/t0.3/fixture-manifest.json")
    context = manifest["result_contexts"]
    expected_outer = {"compatibility_profile": request["compatibility_profile"], "fallback_policy": request["fallback_policy"]}
    if len(context) != 2 or {item["result_message"] for item in context} != {"fixtures/t0.3/valid/render-success.json", "fixtures/t0.3/valid/render-failure.json"} or any(item["originating_request_message"] != "fixtures/t0.3/valid/render-request.json" or item["outer_call"] != expected_outer for item in context):
        raise AssertionError("unresolved result context")
    for item in context:
        message = load(item["result_message"])
        if message["session_identity"] != request["session_identity"] or message["request_id"] != request["request_id"]:
            raise AssertionError(f"wire correlation mismatch: {item['result_message']}")
    if success["session_identity"] != request["session_identity"] or success["request_id"] != request["request_id"]:
        raise AssertionError("wire correlation mismatch")
    if worker_hello["renderer_session_nonce"] != renderer_hello["session_nonce"]:
        raise AssertionError("handshake nonce correlation mismatch")
    limits = load("contracts/t0.3/limits.json")
    entries = limits["logical_limits"] + limits["operational_limits"]
    effective = renderer_hello["effective_limits"]
    if list(effective) != [entry["field"] for entry in entries]:
        raise AssertionError("effective limits field order mismatch")
    if effective != {entry["field"]: entry["default"] for entry in entries}:
        raise AssertionError("effective limits fixture values mismatch")
    canonical = json.dumps(effective, ensure_ascii=True, separators=(",", ":")).encode("utf-8")
    identity = "sha256:" + hashlib.sha256(canonical).hexdigest()
    if renderer_hello["limits_identity"] != identity or worker_hello["accepted_limits_identity"] != identity:
        raise AssertionError("effective limits identity/echo mismatch")
    if renderer_hello["maximum_frame_payload_bytes"] != effective["worker_frame_payload_bytes"] or worker_hello["maximum_frame_payload_bytes"] != effective["worker_frame_payload_bytes"]:
        raise AssertionError("effective frame limit correlation mismatch")
    logical_request, logical_result = request["request"], success["result"]
    if logical_result["compatibility_profile"] != request["compatibility_profile"] or logical_result["render_input_normalizer_identity"] != logical_request["render_input_normalizer_identity"] or logical_result["required_capabilities"] != ["StringContent"] or request["requirements"]["required_capability_bits"] != 1:
        raise AssertionError("logical correlation mismatch")
    return len(context)


def check_capabilities(state):
    source = load("contracts/t0.2/capabilities.json")["capabilities"]
    mapping = load("contracts/t0.3/capability-bits.json")
    caps = mapping["capabilities"]
    if [item["name"] for item in caps] != [item["name"] for item in source]:
        raise AssertionError("capability order mismatch")
    if [item["bit"] for item in caps] != list(range(22)):
        raise AssertionError("capability bits not contiguous")
    known_mask = sum(1 << item["bit"] for item in caps)
    if known_mask != int(mapping["all_known_bits_mask_hex"], 16) or known_mask != 0x3FFFFF:
        raise AssertionError("capability mask mismatch")
    header = header_constants((ROOT / "include/templarity/templarity.h").read_text())
    for item in caps:
        if header.get(item["c_constant"]) != 1 << item["bit"]:
            raise AssertionError(f"header capability mismatch: {item['name']}")
    if (1 << 22) & 0x3FFFFF:
        raise AssertionError("reserved bit admitted")
    return len(caps)


def check_numeric_maps(state):
    header = header_constants((ROOT / "include/templarity/templarity.h").read_text())
    statuses = load("contracts/t0.3/status-details.json")
    fallback = load("contracts/t0.3/fallback-states.json")
    for collection in (statuses["statuses"], statuses["details"], fallback["states"]):
        values = [entry["value"] for entry in collection]
        if len(values) != len(set(values)):
            raise AssertionError("duplicate public numeric value")
    def macro(prefix, name):
        return prefix + re.sub(r"(?<!^)(?=[A-Z])", "_", name).upper()
    for entry in statuses["statuses"]:
        if header.get(macro("TEMPLARITY_STATUS_", entry["name"])) != entry["value"]:
            raise AssertionError(f"status mismatch: {entry['name']}")
    for entry in statuses["details"]:
        if header.get(macro("TEMPLARITY_DETAIL_", entry["name"])) != entry["value"]:
            raise AssertionError(f"detail mismatch: {entry['name']}")
    for entry in fallback["states"]:
        if header.get(macro("TEMPLARITY_FALLBACK_STATE_", entry["name"])) != entry["value"]:
            raise AssertionError(f"fallback mismatch: {entry['name']}")
    abi = load("contracts/t0.3/abi.json")
    enum_prefixes = {
        "presence":"TEMPLARITY_PRESENCE_", "information_state":"TEMPLARITY_INFORMATION_",
        "fallback_policy":"TEMPLARITY_FALLBACK_", "backend":"TEMPLARITY_BACKEND_",
        "worker_discovery":"TEMPLARITY_WORKER_", "registry_source":"TEMPLARITY_REGISTRY_",
        "renderer_state":"TEMPLARITY_RENDERER_",
    }
    for enum_name, members in abi["enums"].items():
        if len(members.values()) != len(set(members.values())):
            raise AssertionError(f"duplicate enum value: {enum_name}")
        for name, value in members.items():
            if header.get(macro(enum_prefixes[enum_name], name)) != value:
                raise AssertionError(f"enum mismatch: {enum_name}/{name}")
    detail_names = {entry["name"] for entry in statuses["details"]}
    for status in statuses["statuses"]:
        if any(name not in detail_names for name in status.get("details", [])):
            raise AssertionError(f"unknown detail pairing: {status['name']}")
    detail_values = {entry["name"]: entry["value"] for entry in statuses["details"]}
    worker_failure_pairs = {
        "InvalidRequest": [detail_values[name] for name in next(x for x in statuses["statuses"] if x["name"] == "InvalidRequest")["details"]],
        "MissingTemplate": [detail_values[name] for name in next(x for x in statuses["statuses"] if x["name"] == "MissingTemplate")["details"]],
        "AmbiguousTemplate": [detail_values["TemplateAmbiguous"]],
        "MissingVariable": [detail_values["TemplateMissingVariable"]],
        "TemplateFailure": [detail_values["None"]],
    }
    worker_schema = load("schemas/templarity.worker-message.v1.schema.json")
    conditionals = worker_schema["$defs"]["render_failure"]["allOf"]
    by_category = {item["if"]["properties"]["category"]["const"]: item["then"]["properties"]["detail"] for item in conditionals}
    for category, values in worker_failure_pairs.items():
        rule = by_category[category]
        actual = rule.get("enum", [rule["const"]] if "const" in rule else None)
        if actual != values:
            raise AssertionError(f"worker failure detail mapping mismatch: {category}")
    resource = by_category["ResourceLimit"]
    if [resource["minimum"], resource["maximum"]] != next(x for x in statuses["statuses"] if x["name"] == "ResourceLimit")["detail_range"]:
        raise AssertionError("worker ResourceLimit detail range mismatch")
    return len(statuses["statuses"]) + len(statuses["details"]) + len(fallback["states"])


def check_limits(state):
    source = load("contracts/t0.2/bounds.json")["limits"]
    mapped = load("contracts/t0.3/limits.json")
    logical = mapped["logical_limits"]
    if len(source) != len(logical) or [x["name"] for x in source] != [x["name"] for x in logical]:
        raise AssertionError("T0.2 limit mapping is not bijective")
    for src, dst in zip(source, logical):
        if src["maximum"] != dst["hard_maximum"] or src["unit"] != dst["unit"] or not (0 < dst["default"] <= dst["hard_maximum"]):
            raise AssertionError(f"limit mismatch: {src['name']}")
    if [x["detail"] for x in logical] != list(range(1000, 1047)):
        raise AssertionError("limit details not contiguous")
    header = (ROOT / "include/templarity/templarity.h").read_text()
    constants = header_constants(header)
    for item in logical + mapped["operational_limits"]:
        if not re.search(rf"uint64_t\s+{re.escape(item['field'])}\s*;", header):
            raise AssertionError(f"missing ABI limit field: {item['field']}")
    for item in logical:
        name = "TEMPLARITY_DETAIL_LIMIT_" + item["name"].upper()
        if constants.get(name) != item["detail"]:
            raise AssertionError(f"limit detail/header mismatch: {item['name']}")
    worker_limits = load("schemas/templarity.worker-message.v1.schema.json")["$defs"]["effective_limits"]
    entries = logical + mapped["operational_limits"]
    fields = [item["field"] for item in entries]
    if worker_limits["required"] != fields or list(worker_limits["properties"]) != fields:
        raise AssertionError("worker effective-limit field mapping mismatch")
    for item in entries:
        rule = worker_limits["properties"][item["field"]]
        if rule != {"type":"integer", "minimum":1, "maximum":item["hard_maximum"]}:
            raise AssertionError(f"worker effective-limit bound mismatch: {item['field']}")
    return len(logical) + len(mapped["operational_limits"])


def check_framing(state):
    protocol = load("contracts/t0.3/worker-protocol.json")
    frame = protocol["frame_size_calculation"]
    calculated = 6 * frame["rendered_utf8_hard_max"] + 6 * frame["result_metadata_hard_max"] + frame["envelope_allowance"]
    if calculated != frame["maximum"] or calculated != protocol["framing"]["maximum_payload_bytes"] or calculated > frame["uint32_prefix_capacity"]:
        raise AssertionError("frame arithmetic mismatch")
    if 6 * 16777216 + frame["envelope_allowance"] != frame["render_request_maximum"]:
        raise AssertionError("render request frame arithmetic mismatch")
    if calculated + 1 <= protocol["framing"]["maximum_payload_bytes"]:
        raise AssertionError("frame one-over accepted")
    return calculated


def check_transition_inventory(state):
    cases = load("fixtures/t0.3/state-transitions.json")["cases"]
    if not cases:
        raise AssertionError("zero transitions")
    required = {"starting_state", "event", "resulting_state", "status", "worker_interaction"}
    for case in cases:
        if not required <= case.keys():
            raise AssertionError(f"incomplete transition: {case.get('id')}")
    ids = {case["id"] for case in cases}
    for required_id in ("open-close", "close-timeout", "unknown-get", "evicted-get", "ready-loss", "loss-restart", "loss-no-retry", "unsupported-processor"):
        if required_id not in ids:
            raise AssertionError(f"missing transition: {required_id}")
    fallback_states = {entry["name"] for entry in load("contracts/t0.3/fallback-states.json")["states"]}
    observed_states = {name for case in cases for name in fallback_states if name in case["resulting_state"]}
    if observed_states != fallback_states:
        raise AssertionError(f"fallback transition coverage mismatch: {observed_states ^ fallback_states}")
    return len(cases)


def check_header(state):
    text = (ROOT / "include/templarity/templarity.h").read_text(encoding="utf-8")
    required = ("extern \"C\"", "TEMPLARITY_API", "TEMPLARITY_CALL", "templarity_renderer_close", "templarity_renderer_create_requirements", "templarity_renderer_release")
    if any(token not in text for token in required):
        raise AssertionError("header contract surface missing")
    if "EXTERNAL_ENDPOINT" in text or "worker_endpoint" in text:
        raise AssertionError("external endpoint retained")
    declared = set(re.findall(r"TEMPLARITY_CALL\s+(templarity_[a-z0-9_]+)\s*\(", text))
    described = {entry["name"] for entry in load("contracts/t0.3/abi.json")["functions"]}
    if declared != described or len(declared) != 16:
        raise AssertionError(f"ABI function metadata mismatch: {declared ^ described}")
    examples = load("fixtures/t0.3/abi-examples.json")
    if [(x["name"], x["presence"], x["size"]) for x in examples["presence"]] != [("absent",0,0),("null",1,0),("empty",2,0),("value",2,1)]:
        raise AssertionError("presence examples mismatch")
    if [(x["name"], x["state"]) for x in examples["information"]] != [("not_applicable",0),("unknown",1),("available",2)]:
        raise AssertionError("information examples mismatch")
    if [x["accepted"] for x in examples["structure_sizes"]] != [False, True, True, False]:
        raise AssertionError("structure-size examples mismatch")
    if {x["case"]: (x["primary"], x["out_error"]) for x in examples["output_atomicity"]} != {"success":("owned_nonnull","null"), "ordinary_failure":("null","owned_nonnull"), "failure_without_error_output":("null","not_requested"), "emergency_oom":("null","null")}:
        raise AssertionError("failure atomicity examples mismatch")
    if set(examples["ownership"]) != {"renderer", "render_result", "error", "fallback_requirements", "fallback_snapshot"}:
        raise AssertionError("owned handle examples mismatch")
    return len(required)


def check_dependencies(state):
    lock = load("qualification/t0.3/dependency-lock.json")
    requirements_path = lock["requirements"]
    requirements = (ROOT / requirements_path).read_text(encoding="utf-8")
    distributions = lock["distributions"]
    if lock["runtime_network_authority"] is not False or "--only-binary=:all:" not in requirements:
        raise AssertionError("qualification dependency scope mismatch")
    if len(distributions) != 5 or len({item["project"] for item in distributions}) != len(distributions):
        raise AssertionError("qualification dependency inventory mismatch")
    for item in distributions:
        pin = f'{item["project"]}=={item["version"]}'
        hashed = f'--hash=sha256:{item["sha256"]}'
        if pin not in requirements or hashed not in requirements:
            raise AssertionError(f"unlocked qualification dependency: {item['project']}")
        if not re.fullmatch(r"[0-9a-f]{64}", item["sha256"]) or item["bytes"] <= 0:
            raise AssertionError(f"invalid qualification distribution identity: {item['project']}")
    if set(lock["licenses"]) != {item["project"] for item in distributions}:
        raise AssertionError("qualification dependency license inventory mismatch")
    return len(distributions)


def check_manifests(state):
    fixture = load("fixtures/t0.3/fixture-manifest.json")
    contract = load("contracts/t0.3/contract-manifest.json")
    count = 0
    evidence = load("qualification/t0.3/evidence-manifest.json")
    entries = fixture["valid_worker_messages"] + fixture["artifacts"] + evidence["artifacts"] + contract["artifacts"]
    paths = [entry["path"] for entry in entries]
    if len(paths) != len(set(paths)):
        raise AssertionError("duplicate artifact path across manifests")
    for entry in entries:
        actual = digest(entry["path"])
        if actual != (entry["bytes"], entry["sha256"]):
            raise AssertionError(f"artifact identity mismatch: {entry['path']}")
        count += 1
    identity_input = b"".join((entry["path"] + "\0" + entry["sha256"] + "\n").encode("utf-8") for entry in contract["artifacts"])
    if contract["contract_identity"] != "sha256:" + hashlib.sha256(identity_input).hexdigest():
        raise AssertionError("contract identity mismatch")
    return count


def check_frozen_baseline(state):
    frozen = load("qualification/t0.3/evidence-manifest.json")["frozen_baseline"]
    paths = frozen["paths"]
    changed = subprocess.run(["git", "diff", "--quiet", frozen["merged_main_commit"], "--", *paths], cwd=ROOT).returncode
    if changed != 0:
        raise AssertionError("frozen T0.1/T0.2 bytes changed")
    listing = subprocess.check_output(["bash", "-c", "find \"$@\" -type f -print0 | sort -z | xargs -0 sha256sum | sha256sum", "bash", *paths], cwd=ROOT, text=True).split()[0]
    if listing != frozen["sorted_sha256_listing_sha256"]:
        raise AssertionError("frozen baseline listing mismatch")
    return len(paths)


def check_documentation(state):
    plan = (ROOT / "doc/PROJECT_PLAN.md").read_text()
    contract = (ROOT / "doc/ERROR_ABI_WORKER_CONTRACT.md").read_text()
    stale = ("T0.3 remains the next task", "T0.3: Error, ABI, and worker contracts — current next task", "TEMPLARITY_WORKER_EXTERNAL_ENDPOINT", "worker_endpoint", "default_fallback_policy")
    if any(term in plan or term in contract for term in stale):
        raise AssertionError("stale T0.3 wording")
    if "T0.3: Error, ABI, and worker contracts — complete" not in plan or "Phase T1: Python reference and registry tooling — current next task" not in plan:
        raise AssertionError("phase status mismatch")
    for rel in ("README.md", "AGENTS.md", "doc/PROJECT_PLAN.md", "doc/ERROR_ABI_WORKER_CONTRACT.md"):
        path = ROOT / rel
        text = path.read_text(encoding="utf-8")
        if not path.read_bytes().endswith(b"\n"):
            raise AssertionError(f"missing EOF newline: {rel}")
        for target in re.findall(r"\[[^]]*\]\(([^)]+)\)", text):
            if "://" in target or target.startswith("#"):
                continue
            resolved = (path.parent / target.split("#", 1)[0]).resolve()
            if not resolved.exists():
                raise AssertionError(f"broken local link: {rel}: {target}")
    artifact_paths = [entry["path"] for entry in load("contracts/t0.3/contract-manifest.json")["artifacts"]]
    artifact_paths += [entry["path"] for entry in load("fixtures/t0.3/fixture-manifest.json")["valid_worker_messages"] + load("fixtures/t0.3/fixture-manifest.json")["artifacts"]]
    for rel in artifact_paths:
        path = ROOT / rel
        if not path.read_bytes().endswith(b"\n") or path.stat().st_mode & 0o111:
            raise AssertionError(f"artifact newline or executable mode mismatch: {rel}")
    return 2


CHECKS = {
    "schemas": check_schemas,
    "valid_messages": check_valid_messages,
    "invalid_case_inventory": check_invalid_case_inventory,
    "executable_schema_mutations": check_executable_schema_mutations,
    "contexts": check_contexts,
    "capabilities": check_capabilities,
    "numeric_maps": check_numeric_maps,
    "limits": check_limits,
    "framing": check_framing,
    "transition_inventory": check_transition_inventory,
    "header": check_header,
    "dependencies": check_dependencies,
    "manifests": check_manifests,
    "frozen_baseline": check_frozen_baseline,
    "documentation": check_documentation,
}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--checks", default=",".join(CHECK_NAMES))
    parser.add_argument("--expected", default="qualification/t0.3/expected-output.json")
    args = parser.parse_args()
    selected = [name for name in args.checks.split(",") if name]
    if not selected or any(name not in CHECKS for name in selected):
        raise SystemExit("at least one known check is required")
    socket.socket = lambda *a, **k: (_ for _ in ()).throw(RuntimeError("network forbidden during offline verification"))
    state, results = {}, {}
    for name in selected:
        results[name] = CHECKS[name](state)
    output = {"schema":"templarity.t0.3-qualification-output.v1","checks":results,"selected_count":len(selected),"result":"pass"}
    encoded = json.dumps(output, ensure_ascii=False, sort_keys=True, indent=2) + "\n"
    if selected == list(CHECK_NAMES):
        expected = (ROOT / args.expected).read_text(encoding="utf-8")
        if encoded != expected:
            raise AssertionError("qualification output mismatch")
    sys.stdout.write(encoded)


if __name__ == "__main__":
    main()
