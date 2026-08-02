#!/usr/bin/env python3
"""Deterministic development-only runner for the frozen first profile."""

from __future__ import annotations

import argparse
import importlib.metadata
import os
from pathlib import Path
import platform
import resource
import sys
from typing import Any

from common import (
    ROOT,
    ContractError,
    canonical_json_bytes,
    checked_json_shape,
    exercise_network_guard,
    install_network_guard,
    read_bounded_file,
    require_exact_keys,
    require_relative_file,
    sha256_bytes,
    strict_json_bytes,
    strict_utf8,
)


PROFILE_ID = "hf-transformers-b3a36037-cpython314-jinja316-v1"
PROFILE_MANIFEST_SHA256 = "sha256:e6a05ffb15f48240bd650eccc43ea3dafa203ddcc72bd6f2cf1015f3484f628c"
ENVIRONMENT_LOCK_SHA256 = "sha256:676956624f9b84319598a57c76b47deafde42188c8105bf5c38305ec9d13ef49"
QUALIFICATION_EVIDENCE_SHA256 = "sha256:0289437fac9b7c01acadd995943ed6d0e44d464e0508336661af893be133af3b"
EXPECTED_PYTHON_EXECUTABLE_SHA256 = "sha256:b8d8288faefdd300201f43fcf00f6f539a27218eeed3a3dff5ab10b9c4c99700"
ADMISSION_POLICY_SHA256 = "sha256:3c56554e037d49d2ca46c4a5adbfa18b3601c6de392bb538c7201b18e2508555"
DEVELOPMENT_BOUNDS_SHA256 = "sha256:d2c3abf8778013afd854f4b16abdaefe281efb1875368b295117777cf1e36943"
MODEL_CARD_PARSER_SHA256 = "sha256:9d74d1f6f3b8f39e941beb80ce03c1496be41b0b7e9e7499a95ff091d2e62fc6"
REDISTRIBUTION_SHA256 = "sha256:6af1ef4e8b542e8cd6cccb57c91d813b32354824e6dd190d77177bda4cbe4b0f"
APACHE_LICENSE_SHA256 = "sha256:cfc7749b96f63bd31c3c42b5c471bf756814053e847c10f3eb003417bc523d30"
ADMISSION_SCHEMA_SHA256 = "sha256:2cefdb543cd803d8025d8c3751e1230f825b5cc3d60cc8d3df9d192ee5c08648"
TREE_EVIDENCE_SCHEMA_SHA256 = "sha256:a96f0a33d6a2e2f7d47dfc8a083a66a435bc7e095975989a770e7f746a63701c"
T1_1_CONTRACT_IDENTITY = "sha256:2d8796d21fcff6d94aeacdef7b4cfefd0129e79dc23ac5d83e5302e532d4bbe0"


def load_contract(path: str) -> Any:
    return strict_json_bytes((ROOT / path).read_bytes())


def load_authenticated_bounds() -> dict[str, int]:
    artifacts = (
        ("contracts/t1.1/admission-policy-v2.json", ADMISSION_POLICY_SHA256),
        ("contracts/t1.1/development-bounds-v2.json", DEVELOPMENT_BOUNDS_SHA256),
        ("contracts/t1.1/model-card-parser-v2.json", MODEL_CARD_PARSER_SHA256),
        ("contracts/t1.1/apache-2.0-redistribution-v2.json", REDISTRIBUTION_SHA256),
        ("LICENSES/Apache-2.0.txt", APACHE_LICENSE_SHA256),
        ("schemas/templarity.template-source-admission.v2.schema.json", ADMISSION_SCHEMA_SHA256),
        ("schemas/templarity.repository-tree-evidence.v1.schema.json", TREE_EVIDENCE_SCHEMA_SHA256),
    )
    for relative, expected in artifacts:
        if sha256_bytes((ROOT / relative).read_bytes()) != expected:
            raise ContractError("T1.1 runner contract artifact mismatch")
    return load_contract("contracts/t1.1/development-bounds-v2.json")["runner"]


def runner_implementation_identity() -> str:
    artifacts = ("tools/t1_1/common.py", "tools/t1_1/reference_runner.py")
    listing = b"".join(
        (relative + "\0" + sha256_bytes((ROOT / relative).read_bytes()) + "\n").encode()
        for relative in artifacts
    )
    return sha256_bytes(listing)


def set_resource_bounds(bounds: dict[str, int]) -> None:
    for resource_name, requested in (
        (resource.RLIMIT_AS, bounds["address_space_bytes"]),
        (resource.RLIMIT_CPU, bounds["cpu_seconds"]),
    ):
        current_soft, current_hard = resource.getrlimit(resource_name)
        hard = requested if current_hard == resource.RLIM_INFINITY else min(requested, current_hard)
        soft = hard if current_soft == resource.RLIM_INFINITY else min(hard, current_soft)
        resource.setrlimit(resource_name, (soft, current_hard))


def verify_environment() -> tuple[Any, Any]:
    profile_path = ROOT / "profiles/hf-transformers-b3a36037-cpython314-jinja316-v1/profile.json"
    lock_path = ROOT / "profiles/hf-transformers-b3a36037-cpython314-jinja316-v1/environment-lock.json"
    evidence_path = ROOT / "qualification/hf-transformers-b3a36037-cpython314-jinja316-v1/evidence-manifest.json"
    if sha256_bytes(profile_path.read_bytes()) != PROFILE_MANIFEST_SHA256:
        raise ContractError("frozen profile identity mismatch")
    if sha256_bytes(lock_path.read_bytes()) != ENVIRONMENT_LOCK_SHA256:
        raise ContractError("frozen environment lock identity mismatch")
    if sha256_bytes(evidence_path.read_bytes()) != QUALIFICATION_EVIDENCE_SHA256:
        raise ContractError("frozen qualification evidence identity mismatch")
    profile = load_contract(str(profile_path.relative_to(ROOT)))
    lock = load_contract(str(lock_path.relative_to(ROOT)))
    if platform.python_implementation() != "CPython" or platform.python_version() != "3.14.4":
        raise ContractError("interpreter identity mismatch")
    if sys.version != lock["python"]["build"]:
        raise ContractError("interpreter build identity mismatch")
    if sha256_bytes(Path(sys.executable).resolve().read_bytes()) != EXPECTED_PYTHON_EXECUTABLE_SHA256:
        raise ContractError("interpreter executable identity mismatch")
    operating_system = platform.freedesktop_os_release()
    if (
        platform.system() != "Linux"
        or platform.release() != "7.0.0-28-generic"
        or platform.machine() != "x86_64"
        or platform.libc_ver()[1] != "2.43"
        or operating_system.get("ID") != "ubuntu"
        or operating_system.get("VERSION_ID") != "26.04"
        or operating_system.get("VERSION_CODENAME") != "resolute"
    ):
        raise ContractError("qualification platform mismatch")
    installed = {
        dist.metadata["Name"]: dist.version
        for dist in importlib.metadata.distributions()
        if dist.metadata.get("Name") is not None
    }
    if installed != lock["runtime_distributions"]:
        raise ContractError("installed distribution set mismatch")
    import jinja2
    import transformers
    from transformers.utils import chat_template_utils

    expected_versions = profile["semantic_identity"]
    if (
        importlib.metadata.version("Jinja2") != expected_versions["jinja2"]
        or importlib.metadata.version("MarkupSafe") != expected_versions["markupsafe"]
        or importlib.metadata.version("transformers") != "5.15.0.dev0"
        or transformers.__version__ != "5.15.0.dev0"
    ):
        raise ContractError("semantic distribution identity mismatch")
    installed_root = Path(transformers.__file__).parent
    for item in profile["source_authority"]["source_files"]:
        source_prefix = "src/transformers/"
        if not item["path"].startswith(source_prefix):
            continue
        installed_path = installed_root / item["path"][len(source_prefix):]
        data = read_bounded_file(installed_path, 1048576)
        if len(data) != item["utf8_bytes"] or sha256_bytes(data) != "sha256:" + item["sha256"]:
            raise ContractError("installed Transformers source identity mismatch")
    return chat_template_utils, jinja2


def validate_input(value: Any, bounds: dict[str, int]) -> dict[str, Any]:
    request = require_exact_keys(
        value,
        {"schema", "compatibility_profile", "template_path", "conversations"},
        {"tools", "documents", "add_generation_prompt", "continue_final_message", "template_kwargs"},
    )
    if request["schema"] != "templarity.reference-runner-input.v1":
        raise ContractError("runner input schema mismatch")
    if request["compatibility_profile"] != PROFILE_ID:
        raise ContractError("unsupported compatibility profile")
    conversations = request["conversations"]
    if not isinstance(conversations, list) or not 1 <= len(conversations) <= bounds["conversations"]:
        raise ContractError("conversation count invalid")
    for conversation in conversations:
        if not isinstance(conversation, list) or not 1 <= len(conversation) <= bounds["messages_per_conversation"]:
            raise ContractError("message count invalid")
        if any(not isinstance(message, dict) for message in conversation):
            raise ContractError("message must be an object")
    if "tools" in request and request["tools"] is not None:
        if not isinstance(request["tools"], list) or any(not isinstance(item, dict) for item in request["tools"]):
            raise ContractError("tools must be data-only objects")
    if "documents" in request and request["documents"] is not None:
        if not isinstance(request["documents"], list) or any(not isinstance(item, dict) for item in request["documents"]):
            raise ContractError("documents must be objects")
    if "add_generation_prompt" in request and not isinstance(request["add_generation_prompt"], bool):
        raise ContractError("generation-prompt option invalid")
    continuation = request.get("continue_final_message", False)
    if not isinstance(continuation, bool) and continuation not in {"content", "reasoning", "reasoning_content"}:
        raise ContractError("continuation option invalid")
    if "template_kwargs" in request:
        if not isinstance(request["template_kwargs"], dict):
            raise ContractError("template kwargs must be an object")
        reserved = {
            "conversations", "tools", "documents", "chat_template",
            "continue_final_message", "add_generation_prompt",
        }
        if reserved & set(request["template_kwargs"]):
            raise ContractError("reserved template kwarg rejected")
    checked_json_shape(request, maximum_depth=bounds["json_nesting"], maximum_nodes=bounds["json_nodes"])
    return request


def reject_nondeterministic_template(template: str, ctu: Any, jinja2: Any) -> None:
    compiled = ctu._compile_jinja_template(template)
    parsed = compiled.environment.parse(template)
    rejected_names = {"strftime_now", "lipsum"}
    if any(node.name in rejected_names for node in parsed.find_all(jinja2.nodes.Name)):
        raise ContractError("nondeterministic template global rejected")
    if any(node.name == "random" for node in parsed.find_all(jinja2.nodes.Filter)):
        raise ContractError("nondeterministic template filter rejected")


def run(input_path: Path, source_root: Path) -> bytes:
    bounds = load_authenticated_bounds()
    raw = read_bounded_file(input_path, bounds["input_json_bytes"])
    request = validate_input(
        strict_json_bytes(
            raw,
            maximum_depth=bounds["json_nesting"],
            maximum_nodes=bounds["json_nodes"],
        ),
        bounds,
    )
    template_path = require_relative_file(source_root, request["template_path"])
    template_bytes = read_bounded_file(template_path, bounds["template_utf8_bytes"])
    template = strict_utf8(template_bytes)
    set_resource_bounds(bounds)
    ctu, jinja2 = verify_environment()
    reject_nondeterministic_template(template, ctu, jinja2)
    rendered, _indices = ctu.render_jinja_template(
        conversations=request["conversations"],
        tools=request.get("tools"),
        documents=request.get("documents"),
        chat_template=template,
        continue_final_message=request.get("continue_final_message", False),
        add_generation_prompt=request.get("add_generation_prompt", False),
        **request.get("template_kwargs", {}),
    )
    rendered_sizes = [len(item.encode("utf-8")) for item in rendered]
    if any(size > bounds["rendered_utf8_bytes"] for size in rendered_sizes):
        raise ContractError("rendered UTF-8 byte limit exceeded")
    observation = {
        "schema":"templarity.reference-runner-observation.v1",
        "compatibility_profile":PROFILE_ID,
        "reference_environment_identity":"sha256:676956624f9b84319598a57c76b47deafde42188c8105bf5c38305ec9d13ef49",
        "t1_1_contract_identity":T1_1_CONTRACT_IDENTITY,
        "runner_implementation_identity":runner_implementation_identity(),
        "input_identity":sha256_bytes(raw),
        "template_identity":sha256_bytes(template_bytes),
        "rendered":rendered,
        "rendered_utf8_bytes":rendered_sizes,
    }
    output = canonical_json_bytes(observation, newline=True)
    if len(output) > bounds["observation_json_bytes"]:
        raise ContractError("observation serialization byte limit exceeded")
    return output


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", type=Path)
    parser.add_argument("--source-root", type=Path)
    parser.add_argument("--self-test-network-guard", action="store_true")
    args = parser.parse_args()
    sys.dont_write_bytecode = True
    install_network_guard()
    try:
        if args.self_test_network_guard:
            if args.input is not None or args.source_root is not None or not exercise_network_guard():
                raise ContractError("network guard self-test failed")
            sys.stdout.write("PASS: runner network operation rejected\n")
            return
        if args.input is None or args.source_root is None:
            raise ContractError("input and source root are required")
        if os.environ.get("LC_ALL") != "C" or os.environ.get("TZ") != "UTC":
            raise ContractError("LC_ALL=C and TZ=UTC are required")
        if os.environ.get("PYTHONDONTWRITEBYTECODE") != "1" or not os.environ.get("PYTHONHASHSEED", "").isdigit():
            raise ContractError("deterministic Python environment is required")
        sys.stdout.buffer.write(run(args.input, args.source_root))
    except ContractError as error:
        sys.stderr.write(f"ERROR: {error}\n")
        raise SystemExit(2) from None


if __name__ == "__main__":
    main()
