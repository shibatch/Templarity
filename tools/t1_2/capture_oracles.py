#!/usr/bin/env python3
"""Failure-atomic offline oracle capture for the admitted T1.2 sources."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import sys
import tempfile
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
T1_1 = ROOT / "tools/t1_1"
sys.path.insert(0, str(T1_1))

from common import ContractError, canonical_json_bytes, sha256_bytes, strict_json_bytes  # noqa: E402
from admit_source import validate_record  # noqa: E402
import reference_runner  # noqa: E402

PROFILE = "hf-transformers-b3a36037-cpython314-jinja316-v1"
ENVIRONMENT = "sha256:676956624f9b84319598a57c76b47deafde42188c8105bf5c38305ec9d13ef49"
T1_1_CONTRACT = "sha256:2d8796d21fcff6d94aeacdef7b4cfefd0129e79dc23ac5d83e5302e532d4bbe0"
BOUNDS_IDENTITY = "sha256:ec26a299188b852f6c927608e2887c1c91f900c1eaa4d9d2611498e0e60310be"
PLAN_IDENTITY = "sha256:9d8e6b1f499128c5c05e23088ec060a5dce293060e0e112db4ab0c81f7325406"
SOURCES = (
    "mistral-7b-instruct-v0.1",
    "mistral-7b-instruct-v0.2",
    "mixtral-8x7b-instruct-v0.1",
)


def load(path: Path) -> Any:
    return strict_json_bytes(path.read_bytes())


def tool_identity() -> str:
    return sha256_bytes(Path(__file__).read_bytes())


def require_maximum(actual: int, maximum: int, message: str) -> None:
    if actual > maximum:
        raise ContractError(message)


def authenticated_contract_identity() -> str:
    manifest = load(ROOT / "contracts/t1.2/contract-manifest.json")
    expected_paths = {
        "contracts/t1.2/bounds.json", "contracts/t1.2/capture-plan.json",
        "schemas/templarity.t1.2-oracle-record.v1.schema.json",
        "tools/t1_2/capture_oracles.py",
    }
    if {item["path"] for item in manifest["artifacts"]} != expected_paths:
        raise ContractError("T1.2 contract manifest inventory mismatch")
    for item in manifest["artifacts"]:
        data = (ROOT / item["path"]).read_bytes()
        if len(data) != item["bytes"] or hashlib.sha256(data).hexdigest() != item["sha256"]:
            raise ContractError("T1.2 contract artifact mismatch")
    listing = b"".join((item["path"] + "\0" + item["sha256"] + "\n").encode() for item in manifest["artifacts"])
    identity = sha256_bytes(listing)
    if manifest["contract_identity"] != identity:
        raise ContractError("T1.2 contract identity mismatch")
    return identity


def request_identity(request: dict[str, Any]) -> str:
    return sha256_bytes(canonical_json_bytes(request, newline=False))


def required_capabilities(case: dict[str, Any]) -> list[str]:
    result = ["StringContent"]
    if any(message["role"] == "system" for message in case["messages"]):
        result.append("System")
    if "add_generation_prompt" in case["options"]:
        result.append("GenerationPrompt")
    if any(message["role"] == "tool" for message in case["messages"]):
        result.append("ToolResults")
    return result


def make_request(case: dict[str, Any], tokenizer_identity: str, plan: dict[str, Any]) -> dict[str, Any]:
    return {
        "schema":"templarity.t1.2-logical-render-request.v1",
        "compatibility_profile":PROFILE,
        "render_input_normalizer_identity":plan["render_input_normalizer_identity"],
        "processor_identity":None,
        "messages":case["messages"],
        "special_tokens":plan["special_tokens"],
        "tokenizer_identity":tokenizer_identity,
        "options":case["options"],
    }


def runner_request(case: dict[str, Any]) -> dict[str, Any]:
    value = {
        "schema":"templarity.reference-runner-input.v1",
        "compatibility_profile":PROFILE,
        "template_path":"chat_template.jinja",
        "conversations":[case["messages"]],
        "template_kwargs":{"bos_token":"<s>","eos_token":"</s>"},
    }
    if "add_generation_prompt" in case["options"]:
        value["add_generation_prompt"] = case["options"]["add_generation_prompt"]
    return value


def capture_source(slug: str, plan: dict[str, Any], plan_identity: str, contract_identity: str, scratch: Path) -> bytes:
    source_root = ROOT / "fixtures/t1.2/sources" / slug
    admission = load(source_root / "admission-record.json")
    if validate_record(admission, source_root) != (source_root / "admission-record.json").read_bytes():
        raise ContractError("published admission record is not canonical")
    container_bytes = (source_root / "tokenizer_config.json").read_bytes()
    container = json.loads(container_bytes)
    template = container["chat_template"]
    (scratch / "chat_template.jinja").write_text(template, encoding="utf-8")
    tokenizer_identity = "urn:templarity:tokenizer:sha256:" + hashlib.sha256(container_bytes).hexdigest()
    captured = []
    for case in plan["cases"]:
        logical = make_request(case, tokenizer_identity, plan)
        runner_input = canonical_json_bytes(runner_request(case), newline=True)
        input_path = scratch / "runner-input.json"
        input_path.write_bytes(runner_input)
        try:
            raw = reference_runner.run(input_path, scratch)
            observation = strict_json_bytes(raw)
            rendered = observation["rendered"][0]
            outcome = {
                "kind":"success",
                "rendered_utf8":rendered,
                "rendered_utf8_bytes":len(rendered.encode("utf-8")),
                "rendered_sha256":sha256_bytes(rendered.encode("utf-8")),
                "tokenization_contract":{
                    "schema":"templarity.tokenization-contract.v1",
                    "tokenizer_identity":tokenizer_identity,
                    "add_special_tokens":False,
                    "template_owns_bos":True,
                    "template_owns_eos":True,
                    "generation_prompt_applied":False,
                    "required_special_tokens":plan["special_tokens"],
                    "tokenizer_mode":None,
                    "media_annotations":[],
                },
            }
        except Exception as error:
            if type(error).__module__ != "jinja2.exceptions" or type(error).__name__ != "TemplateError":
                raise
            outcome = {"kind":"error","category":"reference_template_error","exception_type":"jinja2.exceptions.TemplateError","message":str(error)}
        if outcome["kind"] != case["expected"]:
            raise ContractError(f"unexpected outcome for {case['id']}")
        captured.append({"id":case["id"],"covers":case["covers"],"logical_request":logical,"logical_request_identity":request_identity(logical),"required_capabilities":required_capabilities(case),"outcome":outcome})
    repository = admission["official_repository"]
    record = {
        "schema":"templarity.t1.2-oracle-record.v1",
        "semantic_version":1,
        "source":{
            "repository_url":repository["url"],
            "revision":repository["revision"],
            "tree_identity":repository["tree_identity"],
            "source_path":repository["source_path"],
            "source_container_identity":admission["source"]["container_sha256"],
            "decoded_template_identity":admission["source"]["sha256"],
            "admission_record_identity":admission["provenance_record_identity"],
        },
        "capture":{"compatibility_profile":PROFILE,"reference_environment_identity":ENVIRONMENT,"t1_1_contract_identity":T1_1_CONTRACT,"t1_2_contract_identity":contract_identity,"capture_plan_identity":plan_identity,"capture_tool_identity":tool_identity()},
        "cases":captured,
        "record_identity":"sha256:" + "0" * 64,
    }
    payload = {key:value for key,value in record.items() if key != "record_identity"}
    record["record_identity"] = sha256_bytes(canonical_json_bytes(payload, newline=False))
    encoded = canonical_json_bytes(record, newline=True)
    bounds = load(ROOT / "contracts/t1.2/bounds.json")
    require_maximum(len(encoded), bounds["record_json_bytes"], "oracle record byte bound exceeded")
    return encoded


def capture(output: Path, *, qualification_fail_after_sources: int | None = None) -> None:
    if output.exists():
        raise ContractError("capture output already exists")
    plan_path = ROOT / "contracts/t1.2/capture-plan.json"
    plan_bytes = plan_path.read_bytes()
    bounds_bytes = (ROOT / "contracts/t1.2/bounds.json").read_bytes()
    if sha256_bytes(plan_bytes) != PLAN_IDENTITY or sha256_bytes(bounds_bytes) != BOUNDS_IDENTITY:
        raise ContractError("T1.2 capture contract artifact mismatch")
    plan = load(plan_path)
    bounds = strict_json_bytes(bounds_bytes)
    contract_identity = authenticated_contract_identity()
    if len(SOURCES) != bounds["sources"] or len(plan["cases"]) != bounds["cases_per_source"]:
        raise ContractError("T1.2 capture inventory bound mismatch")
    scratch_parent = Path.home() / "tmp"
    scratch_parent.mkdir(parents=True, exist_ok=True)
    work = Path(tempfile.mkdtemp(prefix="templarity-t1.2-capture-", dir=scratch_parent))
    stage = work / "oracles"
    stage.mkdir()
    try:
        total_bytes = 0
        for index, slug in enumerate(SOURCES):
            case_scratch = work / (slug + "-work")
            case_scratch.mkdir()
            data = capture_source(slug, plan, sha256_bytes(plan_bytes), contract_identity, case_scratch)
            total_bytes += len(data)
            require_maximum(total_bytes, bounds["capture_directory_bytes"], "capture directory byte bound exceeded")
            (stage / f"{slug}.json").write_bytes(data)
            if qualification_fail_after_sources is not None and index + 1 >= qualification_fail_after_sources:
                raise ContractError("injected capture failure")
        output.parent.mkdir(parents=True, exist_ok=True)
        os.rename(stage, output)
    finally:
        shutil.rmtree(work)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--qualification-fail-after-sources", type=int)
    args = parser.parse_args()
    sys.dont_write_bytecode = True
    try:
        if os.environ.get("LC_ALL") != "C" or os.environ.get("TZ") != "UTC":
            raise ContractError("capture locale and timezone must be fixed")
        capture(args.output, qualification_fail_after_sources=args.qualification_fail_after_sources)
        print("PASS: 3 sources x 12 cases captured atomically")
    except ContractError as error:
        print(f"ERROR: {error}", file=sys.stderr)
        raise SystemExit(2) from None


if __name__ == "__main__":
    main()
