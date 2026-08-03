#!/usr/bin/env python3
"""Failure-atomic offline oracle capture for the admitted T1.2 sources."""

from __future__ import annotations

import argparse
import ctypes
import errno
import hashlib
import json
import os
from pathlib import Path
import shutil
import sys
import tempfile
from typing import Any, Callable

ROOT = Path(__file__).resolve().parents[2]
T1_1 = ROOT / "tools/t1_1"
sys.path.insert(0, str(T1_1))

from common import ContractError, canonical_json_bytes, sha256_bytes, strict_json_bytes  # noqa: E402
from admit_source import validate_record  # noqa: E402
import reference_runner  # noqa: E402

PROFILE = "hf-transformers-b3a36037-cpython314-jinja316-v1"
ENVIRONMENT = "sha256:676956624f9b84319598a57c76b47deafde42188c8105bf5c38305ec9d13ef49"
T1_1_CONTRACT = "sha256:2d8796d21fcff6d94aeacdef7b4cfefd0129e79dc23ac5d83e5302e532d4bbe0"
SOURCES = (
    "mistral-7b-instruct-v0.1",
    "mistral-7b-instruct-v0.2",
    "mixtral-8x7b-instruct-v0.1",
)
CAPABILITY_ORDER = (
    "StringContent", "NullContent", "StructuredContent", "System", "Developer",
    "GenerationPrompt", "ContinueFinalMessage", "ThinkingInput", "ThinkingOption",
    "ReasoningEffort", "ModelIdentity", "ToolDefinitions", "ToolCalls", "ToolResults",
    "Documents", "ImagePlaceholder", "VideoPlaceholder", "AudioPlaceholder",
    "EnvironmentDate", "OrderedObjectObservation", "ResponseContract", "BuiltInTools",
)


def load(path: Path) -> Any:
    return strict_json_bytes(path.read_bytes())


def tool_identity() -> str:
    return sha256_bytes(Path(__file__).read_bytes())


def require_maximum(actual: int, maximum: int, message: str) -> None:
    if actual > maximum:
        raise ContractError(message)


def verify_capture_environment() -> None:
    if (
        os.environ.get("LC_ALL") != "C"
        or os.environ.get("TZ") != "UTC"
        or os.environ.get("PYTHONDONTWRITEBYTECODE") != "1"
        or os.environ.get("PYTHONHASHSEED") not in {"1", "987654"}
    ):
        raise ContractError("capture locale, timezone, bytecode, and hash seed must be fixed")


def authenticated_contract_identity() -> str:
    manifest = load(ROOT / "contracts/t1.2/contract-manifest.json")
    expected_paths = {
        "contracts/t1.2/bounds.json",
        "contracts/t1.2/capture-plan.json",
        "contracts/t1.2/development-tokenizer-contract.json",
        "schemas/templarity.t1.2-oracle-record.v2.schema.json",
        "tools/t1_2/capture_oracles.py",
    }
    if {item["path"] for item in manifest["artifacts"]} != expected_paths:
        raise ContractError("T1.2 contract manifest inventory mismatch")
    for item in manifest["artifacts"]:
        data = (ROOT / item["path"]).read_bytes()
        if len(data) != item["bytes"] or hashlib.sha256(data).hexdigest() != item["sha256"]:
            raise ContractError("T1.2 contract artifact mismatch")
    listing = b"".join(
        (item["path"] + "\0" + item["sha256"] + "\n").encode()
        for item in manifest["artifacts"]
    )
    identity = sha256_bytes(listing)
    if manifest["contract_identity"] != identity:
        raise ContractError("T1.2 contract identity mismatch")
    return identity


def request_identity(request: dict[str, Any]) -> str:
    return sha256_bytes(canonical_json_bytes(request, newline=False))


def selected_special_tokens(case: dict[str, Any], plan: dict[str, Any]) -> list[dict[str, Any]]:
    return case.get("special_tokens", plan["default_special_tokens"])


def make_request(case: dict[str, Any], template: str, plan: dict[str, Any]) -> dict[str, Any]:
    return {
        "schema":"templarity.render-request.v1",
        "template":{"owner":"tokenizer","bundle":{"kind":"single","source":template},"selection":{"mode":"profile_default"}},
        "render_input_normalizer_identity":plan["render_input_normalizer_identity"],
        "processor_identity":None,
        "messages":case["messages"],
        "special_tokens":selected_special_tokens(case, plan),
        "tokenizer_identity":plan["development_tokenizer_identity"],
        "options":case["options"],
    }


def required_capabilities(request: dict[str, Any]) -> list[str]:
    present: set[str] = set()
    for message in request["messages"]:
        if "content" in message:
            if isinstance(message["content"], str):
                present.add("StringContent")
            elif message["content"] is None:
                present.add("NullContent")
        if message["role"] == "system":
            present.add("System")
        if message["role"] == "developer":
            present.add("Developer")
        if message["role"] == "tool":
            present.add("ToolResults")
    if "add_generation_prompt" in request["options"]:
        present.add("GenerationPrompt")
    if "continue_final_message" in request["options"]:
        present.add("ContinueFinalMessage")
    return [name for name in CAPABILITY_ORDER if name in present]


def validate_request(request: Any, *, content_limit: int) -> None:
    required = {"schema","template","render_input_normalizer_identity","processor_identity","messages","special_tokens","tokenizer_identity","options"}
    if not isinstance(request, dict) or set(request) != required or request["schema"] != "templarity.render-request.v1":
        raise ContractError("T0.2 request shape mismatch")
    template = request["template"]
    if not isinstance(template, dict) or set(template) != {"owner","bundle","selection"} or template["owner"] != "tokenizer":
        raise ContractError("T0.2 template request mismatch")
    if set(template["bundle"]) != {"kind","source"} or template["bundle"]["kind"] != "single" or not isinstance(template["bundle"]["source"], str):
        raise ContractError("T0.2 single template bundle mismatch")
    if template["selection"] != {"mode":"profile_default"}:
        raise ContractError("T0.2 template selection mismatch")
    if request["processor_identity"] is not None or not isinstance(request["render_input_normalizer_identity"], str):
        raise ContractError("T0.2 identity tuple mismatch")
    tokenizer = request["tokenizer_identity"]
    if not isinstance(tokenizer, str) or not tokenizer.startswith("urn:templarity:tokenizer:sha256:") or len(tokenizer) != 96:
        raise ContractError("T0.2 tokenizer identity mismatch")
    messages = request["messages"]
    if not isinstance(messages, list) or not 1 <= len(messages) <= 4096:
        raise ContractError("T0.2 messages bound mismatch")
    for message in messages:
        if not isinstance(message, dict) or not {"role"} <= set(message) <= {"role","content"} or message["role"] not in {"system","developer","user","assistant","tool"}:
            raise ContractError("T0.2 message shape mismatch")
        if "content" in message:
            content = message["content"]
            if content is not None and not isinstance(content, str):
                raise ContractError("T0.2 message content mismatch")
            if isinstance(content, str):
                require_maximum(len(content.encode()), content_limit, "message content byte bound exceeded")
    tokens = request["special_tokens"]
    if not isinstance(tokens, list) or len(tokens) > 1024:
        raise ContractError("T0.2 special token bound mismatch")
    names = set()
    for token in tokens:
        if not isinstance(token, dict) or set(token) != {"name","value"} or not isinstance(token["name"], str) or not token["name"] or token["name"] in names or (token["value"] is not None and not isinstance(token["value"], str)):
            raise ContractError("T0.2 special token mismatch")
        names.add(token["name"])
    options = request["options"]
    if not isinstance(options, dict) or not set(options) <= {"add_generation_prompt","continue_final_message"}:
        raise ContractError("T0.2 options mismatch")
    if "add_generation_prompt" in options and options["add_generation_prompt"] not in {True, False, None}:
        raise ContractError("T0.2 generation option mismatch")
    if "continue_final_message" in options and options["continue_final_message"] is not None:
        continuation = options["continue_final_message"]
        if not isinstance(continuation, dict) or set(continuation) != {"enabled","final_field"} or type(continuation["enabled"]) is not bool or continuation["final_field"] not in {"content","reasoning","reasoning_content"}:
            raise ContractError("T0.2 continuation option mismatch")


def runner_request(request: dict[str, Any]) -> dict[str, Any]:
    value: dict[str, Any] = {
        "schema":"templarity.reference-runner-input.v1",
        "compatibility_profile":PROFILE,
        "template_path":"chat_template.jinja",
        "conversations":[request["messages"]],
        "template_kwargs":{item["name"]:item["value"] for item in request["special_tokens"]},
    }
    options = request["options"]
    if "add_generation_prompt" in options:
        value["add_generation_prompt"] = options["add_generation_prompt"]
    if "continue_final_message" in options:
        continuation = options["continue_final_message"]
        value["continue_final_message"] = (
            continuation["final_field"]
            if isinstance(continuation, dict) and continuation["enabled"]
            else False
        )
    return value


def tokenization_contract(request: dict[str, Any]) -> dict[str, Any]:
    tokens = [
        {"name":item["name"],"value":item["value"],"atomic":True}
        for item in request["special_tokens"] if isinstance(item["value"], str)
    ]
    by_name = {item["name"]:item["value"] for item in request["special_tokens"]}
    return {
        "schema":"templarity.tokenization-contract.v1",
        "tokenizer_identity":request["tokenizer_identity"],
        "add_special_tokens":False,
        "template_owns_bos":isinstance(by_name.get("bos_token"), str),
        "template_owns_eos":isinstance(by_name.get("eos_token"), str),
        "generation_prompt_applied":False,
        "required_special_tokens":tokens,
        "tokenizer_mode":None,
        "media_annotations":[],
    }


def make_result(request: dict[str, Any], rendered: str, raw_hash: str) -> dict[str, Any]:
    capabilities = required_capabilities(request)
    return {
        "schema":"templarity.render-result.v1",
        "rendered_utf8":rendered,
        "backend":"python",
        "selected_template_name":None,
        "raw_hash":raw_hash,
        "canonical_hash":None,
        "canonicalizer_version":None,
        "compatibility_profile":PROFILE,
        "render_input_normalizer_identity":request["render_input_normalizer_identity"],
        "registry_semantic_identity":None,
        "registry_entry_identity":None,
        "native_formatter_identity":None,
        "response_contract_identity":None,
        "required_capabilities":capabilities,
        "exercised_capabilities":capabilities,
        "tokenization_contract":tokenization_contract(request),
    }


def validate_result(result: Any, request: dict[str, Any], *, rendered_limit: int) -> None:
    keys = {"schema","rendered_utf8","backend","selected_template_name","raw_hash","canonical_hash","canonicalizer_version","compatibility_profile","render_input_normalizer_identity","registry_semantic_identity","registry_entry_identity","native_formatter_identity","response_contract_identity","required_capabilities","exercised_capabilities","tokenization_contract"}
    if not isinstance(result, dict) or set(result) != keys or result["schema"] != "templarity.render-result.v1" or result["backend"] != "python":
        raise ContractError("T0.2 result shape mismatch")
    if any(result[name] is not None for name in ("selected_template_name","canonical_hash","canonicalizer_version","registry_semantic_identity","registry_entry_identity","native_formatter_identity","response_contract_identity")):
        raise ContractError("T0.2 Python result identity mismatch")
    rendered = result["rendered_utf8"]
    if not isinstance(rendered, str):
        raise ContractError("T0.2 rendered value mismatch")
    require_maximum(len(rendered.encode()), rendered_limit, "rendered byte bound exceeded")
    capabilities = required_capabilities(request)
    if result["compatibility_profile"] != PROFILE or result["render_input_normalizer_identity"] != request["render_input_normalizer_identity"] or result["required_capabilities"] != capabilities or result["exercised_capabilities"] != capabilities or result["tokenization_contract"] != tokenization_contract(request):
        raise ContractError("T0.2 request/result correlation mismatch")


def canonical_oracle_bytes(record: dict[str, Any], *, maximum: int) -> bytes:
    encoded = canonical_json_bytes(record, newline=True)
    require_maximum(len(encoded), maximum, "oracle record byte bound exceeded")
    return encoded


def capture_source(slug: str, plan: dict[str, Any], plan_identity: str, contract_identity: str, scratch: Path) -> bytes:
    bounds = load(ROOT / "contracts/t1.2/bounds.json")
    source_root = ROOT / "fixtures/t1.2/sources" / slug
    admission = load(source_root / "admission-record.json")
    if validate_record(admission, source_root) != (source_root / "admission-record.json").read_bytes():
        raise ContractError("published admission record is not canonical")
    container_bytes = (source_root / "tokenizer_config.json").read_bytes()
    template = json.loads(container_bytes)["chat_template"]
    template_bytes = template.encode()
    raw_hash = sha256_bytes(template_bytes)
    (scratch / "chat_template.jinja").write_text(template, encoding="utf-8")
    captured = []
    for case in plan["cases"]:
        request = make_request(case, template, plan)
        validate_request(request, content_limit=bounds["message_content_utf8_bytes"])
        input_path = scratch / "runner-input.json"
        input_path.write_bytes(canonical_json_bytes(runner_request(request), newline=True))
        try:
            observation = strict_json_bytes(reference_runner.run(input_path, scratch))
            result = make_result(request, observation["rendered"][0], raw_hash)
            validate_result(result, request, rendered_limit=bounds["rendered_utf8_bytes"])
            outcome: dict[str, Any] = {
                "kind":"success",
                "result":result,
                "result_identity":sha256_bytes(canonical_json_bytes(result, newline=False)),
            }
        except Exception as error:
            if isinstance(error, ContractError):
                raise
            exception_type = type(error).__module__ + "." + type(error).__name__
            if exception_type not in {
                "builtins.TypeError",
                "jinja2.exceptions.TemplateError",
                "jinja2.exceptions.UndefinedError",
            }:
                raise
            outcome = {
                "kind":"error",
                "error":{
                    "category":"reference_template_error",
                    "exception_type":exception_type,
                    "message":str(error),
                },
            }
        if outcome["kind"] != case["expected"]:
            raise ContractError(f"unexpected outcome for {case['id']}")
        captured.append({
            "id":case["id"],
            "covers":case["covers"],
            "request":request,
            "request_identity":request_identity(request),
            "outer_call":{"compatibility_profile":PROFILE,"fallback_policy":plan["fallback_policy"]},
            "outcome":outcome,
        })
    repository = admission["official_repository"]
    record = {
        "schema":"templarity.t1.2-oracle-record.v2",
        "semantic_version":2,
        "source":{
            "repository_url":repository["url"],
            "revision":repository["revision"],
            "tree_identity":repository["tree_identity"],
            "source_path":repository["source_path"],
            "source_container_identity":admission["source"]["container_sha256"],
            "decoded_template_identity":admission["source"]["sha256"],
            "admission_record_identity":admission["provenance_record_identity"],
        },
        "capture":{
            "compatibility_profile":PROFILE,
            "reference_environment_identity":ENVIRONMENT,
            "t1_1_contract_identity":T1_1_CONTRACT,
            "t1_2_contract_identity":contract_identity,
            "capture_plan_identity":plan_identity,
            "capture_tool_identity":tool_identity(),
            "development_tokenizer_identity":plan["development_tokenizer_identity"],
        },
        "cases":captured,
        "record_identity":"sha256:" + "0" * 64,
    }
    payload = {key:value for key,value in record.items() if key != "record_identity"}
    record["record_identity"] = sha256_bytes(canonical_json_bytes(payload, newline=False))
    return canonical_oracle_bytes(record, maximum=bounds["record_json_bytes"])


def _rename_noreplace(source: Path, destination: Path) -> None:
    libc = ctypes.CDLL(None, use_errno=True)
    try:
        renameat2 = libc.renameat2
    except AttributeError as error:
        raise ContractError("atomic no-replace publication unavailable") from error
    renameat2.argtypes = [ctypes.c_int, ctypes.c_char_p, ctypes.c_int, ctypes.c_char_p, ctypes.c_uint]
    renameat2.restype = ctypes.c_int
    if renameat2(-100, os.fsencode(source), -100, os.fsencode(destination), 1) != 0:
        value = ctypes.get_errno()
        if value == errno.EEXIST:
            raise ContractError("capture output already exists")
        raise ContractError(f"atomic no-replace publication failed: errno {value}")


def publish_directory(
    stage: Path,
    output: Path,
    *,
    maximum_bytes: int,
    qualification_after_preflight: Callable[[], None] | None = None,
) -> None:
    if output.exists():
        raise ContractError("capture output already exists")
    files = [path for path in stage.iterdir() if path.is_file()]
    if len(files) != len(list(stage.iterdir())):
        raise ContractError("capture staging directory contains non-file entry")
    require_maximum(sum(path.stat().st_size for path in files), maximum_bytes, "capture directory byte bound exceeded")
    if qualification_after_preflight is not None:
        qualification_after_preflight()
    _rename_noreplace(stage, output)


def capture(
    output: Path,
    *,
    qualification_fail_after_sources: int | None = None,
    qualification_race_destination: bool = False,
) -> None:
    verify_capture_environment()
    if output.exists():
        raise ContractError("capture output already exists")
    plan_path = ROOT / "contracts/t1.2/capture-plan.json"
    plan_bytes = plan_path.read_bytes()
    bounds = load(ROOT / "contracts/t1.2/bounds.json")
    plan = strict_json_bytes(plan_bytes)
    contract_identity = authenticated_contract_identity()
    if len(SOURCES) != bounds["sources"] or len(plan["cases"]) != bounds["cases_per_source"]:
        raise ContractError("T1.2 capture inventory bound mismatch")
    scratch_parent = Path.home() / "tmp"
    scratch_parent.mkdir(parents=True, exist_ok=True)
    work = Path(tempfile.mkdtemp(prefix="templarity-t1.2-capture-", dir=scratch_parent))
    stage = work / "oracles"
    stage.mkdir()
    try:
        for index, slug in enumerate(SOURCES):
            case_scratch = work / (slug + "-work")
            case_scratch.mkdir()
            data = capture_source(slug, plan, sha256_bytes(plan_bytes), contract_identity, case_scratch)
            (stage / f"{slug}.json").write_bytes(data)
            if qualification_fail_after_sources is not None and index + 1 >= qualification_fail_after_sources:
                raise ContractError("injected capture failure")
        output.parent.mkdir(parents=True, exist_ok=True)
        hook = (lambda: output.mkdir()) if qualification_race_destination else None
        publish_directory(stage, output, maximum_bytes=bounds["capture_directory_bytes"], qualification_after_preflight=hook)
    finally:
        shutil.rmtree(work)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--qualification-fail-after-sources", type=int)
    parser.add_argument("--qualification-race-destination", action="store_true")
    args = parser.parse_args()
    sys.dont_write_bytecode = True
    try:
        capture(
            args.output,
            qualification_fail_after_sources=args.qualification_fail_after_sources,
            qualification_race_destination=args.qualification_race_destination,
        )
        print(f"PASS: {len(SOURCES)} sources x {load(ROOT / 'contracts/t1.2/bounds.json')['cases_per_source']} cases captured atomically")
    except ContractError as error:
        print(f"ERROR: {error}", file=sys.stderr)
        raise SystemExit(2) from None


if __name__ == "__main__":
    main()
