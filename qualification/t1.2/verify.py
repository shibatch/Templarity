#!/usr/bin/env python3
"""Offline qualification for admitted T1.2 Mistral legacy oracle fixtures."""

from __future__ import annotations

import argparse
from copy import deepcopy
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools/t1_1"))
sys.path.insert(0, str(ROOT / "tools/t1_2"))

from common import ContractError, canonical_json_bytes, exercise_network_guard, sha256_bytes, strict_json_bytes  # noqa: E402
from admit_source import validate_record  # noqa: E402
import capture_oracles  # noqa: E402

SOURCES = {
    "mistral-7b-instruct-v0.1":("ec5deb64f2c6e6fa90c1abf74a91d5c93a9669ca","c76145aab07b7d7d48c0629ce91a0d9417272212"),
    "mistral-7b-instruct-v0.2":("63a8b081895390a26e140280378bc85ec8bce07a","017a4d34ac79aabb5bd83822de4f9d8934c33c99"),
    "mixtral-8x7b-instruct-v0.1":("eba92302a2861cdc0098cc54bc9f17cb2c47eb61","ede5dcb5374426065937f21ec484831d45c03a89"),
}
PROFILE = "hf-transformers-b3a36037-cpython314-jinja316-v1"
NORMALIZER = "urn:templarity:normalizer:hft-b3a36037:none:v1:sha256:cefe34c1e00b9b58ba155772c30838354ec0aa526c7ceec6f8475e54808d308f"
EXPECTED_POLICY = "For these three exact revisions, the immutable model card in the official publisher repository declares license: apache-2.0. The complete-tree, README, source-identity, root-license, NOTICE, and per-file checks reported no conflicting license or source-specific restriction. The privacy-policy text in extra_gated_description is treated here as an access or data-handling notice, not as a conflicting license term governing redistribution of the admitted chat-template source. The exact tokenizer_config.json source is therefore approved under the current Apache-2.0-only Templarity admission policy."
EXPECTED_ATTRIBUTION = "Mistral AI official model repository. Retain the exact repository URL, commit, tree, source path, README identity, source-container identity, and decoded-template identity in the corresponding admission and provenance records, together with the Apache-2.0 attribution and redistribution record."
EXPECTED_COPYRIGHT = "No per-file copyright or license notice was identified in the admitted tokenizer_config.json source. Retain any applicable upstream copyright and attribution notices found in the authenticated repository evidence, together with the Apache-2.0 redistribution obligations."


def load(relative: str) -> Any:
    return strict_json_bytes((ROOT / relative).read_bytes())


def exact_keys(value: Any, keys: set[str]) -> None:
    if not isinstance(value, dict) or set(value) != keys:
        raise ContractError("object shape mismatch")


def validate_oracle(value: Any, slug: str, raw: bytes | None = None) -> None:
    exact_keys(value, {"schema","semantic_version","source","capture","cases","record_identity"})
    if value["schema"] != "templarity.t1.2-oracle-record.v1" or value["semantic_version"] != 1:
        raise ContractError("oracle version mismatch")
    source_root = ROOT / "fixtures/t1.2/sources" / slug
    admission = load(f"fixtures/t1.2/sources/{slug}/admission-record.json")
    repository = admission["official_repository"]
    expected_source = {
        "repository_url":repository["url"], "revision":repository["revision"],
        "tree_identity":repository["tree_identity"], "source_path":"tokenizer_config.json",
        "source_container_identity":admission["source"]["container_sha256"],
        "decoded_template_identity":admission["source"]["sha256"],
        "admission_record_identity":admission["provenance_record_identity"],
    }
    if value["source"] != expected_source:
        raise ContractError("source correlation mismatch")
    plan_bytes = (ROOT / "contracts/t1.2/capture-plan.json").read_bytes()
    plan = strict_json_bytes(plan_bytes)
    expected_capture = {
        "compatibility_profile":PROFILE,
        "reference_environment_identity":capture_oracles.ENVIRONMENT,
        "t1_1_contract_identity":capture_oracles.T1_1_CONTRACT,
        "t1_2_contract_identity":capture_oracles.authenticated_contract_identity(),
        "capture_plan_identity":sha256_bytes(plan_bytes),
        "capture_tool_identity":capture_oracles.tool_identity(),
    }
    if value["capture"] != expected_capture or len(value["cases"]) != 12:
        raise ContractError("capture identity or case count mismatch")
    container = (source_root / "tokenizer_config.json").read_bytes()
    tokenizer = "urn:templarity:tokenizer:sha256:" + hashlib.sha256(container).hexdigest()
    seen = set()
    for actual, planned in zip(value["cases"], plan["cases"], strict=True):
        exact_keys(actual, {"id","covers","logical_request","logical_request_identity","required_capabilities","outcome"})
        if actual["id"] != planned["id"] or actual["id"] in seen or actual["covers"] != planned["covers"]:
            raise ContractError("case inventory mismatch")
        seen.add(actual["id"])
        request = actual["logical_request"]
        expected_request = capture_oracles.make_request(planned, tokenizer, plan)
        if request != expected_request or request["processor_identity"] is not None or request["render_input_normalizer_identity"] != NORMALIZER:
            raise ContractError("logical request mismatch")
        for message in request["messages"]:
            if len(message["content"].encode()) > 4096:
                raise ContractError("message content bound exceeded")
        if actual["logical_request_identity"] != capture_oracles.request_identity(request):
            raise ContractError("logical request identity mismatch")
        if actual["required_capabilities"] != capture_oracles.required_capabilities(planned):
            raise ContractError("required capabilities mismatch")
        outcome = actual["outcome"]
        if outcome["kind"] == "success":
            exact_keys(outcome, {"kind","rendered_utf8","rendered_utf8_bytes","rendered_sha256","tokenization_contract"})
            rendered = outcome["rendered_utf8"].encode()
            if len(rendered) > 65536 or outcome["rendered_utf8_bytes"] != len(rendered) or outcome["rendered_sha256"] != sha256_bytes(rendered):
                raise ContractError("rendered identity mismatch")
            contract = outcome["tokenization_contract"]
            if contract != {"schema":"templarity.tokenization-contract.v1","tokenizer_identity":tokenizer,"add_special_tokens":False,"template_owns_bos":True,"template_owns_eos":True,"generation_prompt_applied":False,"required_special_tokens":plan["special_tokens"],"tokenizer_mode":None,"media_annotations":[]}:
                raise ContractError("tokenization contract mismatch")
        elif outcome != {"kind":"error","category":"reference_template_error","exception_type":"jinja2.exceptions.TemplateError","message":outcome.get("message")} or outcome["message"] not in {
            "After the optional system message, conversation roles must alternate user/assistant/user/assistant/...",
            "Only user and assistant roles are supported, with the exception of an initial optional system message!",
        }:
            raise ContractError("structured error mismatch")
    payload = {key:item for key,item in value.items() if key != "record_identity"}
    if value["record_identity"] != sha256_bytes(canonical_json_bytes(payload, newline=False)):
        raise ContractError("record identity mismatch")
    canonical = canonical_json_bytes(value, newline=True)
    if raw is not None and canonical != raw:
        raise ContractError("record is not canonical")


def check_contracts() -> int:
    bounds = load("contracts/t1.2/bounds.json")
    plan = load("contracts/t1.2/capture-plan.json")
    schema = load("schemas/templarity.t1.2-oracle-record.v1.schema.json")
    if bounds["sources"] != 3 or bounds["cases_per_source"] != 12 or len(plan["cases"]) != 12:
        raise AssertionError("T1.2 bounds or plan mismatch")
    if schema.get("$schema") != "https://json-schema.org/draft/2020-12/schema" or schema.get("additionalProperties") is not False or set(schema["required"]) != set(schema["properties"]):
        raise AssertionError("oracle schema is not closed and fully required")
    return 3


def check_admissions() -> int:
    for slug, (revision, tree) in SOURCES.items():
        root = ROOT / "fixtures/t1.2/sources" / slug
        raw = (root / "admission-record.json").read_bytes()
        record = strict_json_bytes(raw)
        if validate_record(record, root) != raw:
            raise AssertionError("admission record is not published canonical output")
        if record["official_repository"]["revision"] != revision or record["official_repository"]["tree_identity"] != tree:
            raise AssertionError("exact revision mismatch")
        if record["repository_authority"]["classification"] != "official_publisher_repository" or record["repository_authority"]["reviewed_by"] != "Templarity project owner":
            raise AssertionError("human authority decision mismatch")
        if record["license_review"]["reviewed_by"] != "Templarity project owner" or record["license_review"]["exact_file_coverage_decision"] != "approved" or record["license_review"]["conflicting_terms_decision"] != "reviewed_no_conflict" or record["license_review"]["per_file_terms_decision"] != "reviewed_no_conflict":
            raise AssertionError("human license review mismatch")
        if record["admission_decision"]["policy_judgment"] != EXPECTED_POLICY or record["copyright_and_attribution"] != {"attribution_decision":"retain","attribution_text":EXPECTED_ATTRIBUTION,"copyright_notices":[EXPECTED_COPYRIGHT]}:
            raise AssertionError("human decision text mismatch")
    return 3


def check_oracles() -> int:
    bodies = []
    for slug in SOURCES:
        raw = (ROOT / "fixtures/t1.2/oracles" / f"{slug}.json").read_bytes()
        value = strict_json_bytes(raw)
        validate_oracle(value, slug, raw)
        bodies.append(value["cases"])
    if not all(body == bodies[0] for body in bodies[1:]):
        raise AssertionError("identical raw template did not produce equivalent fixture bodies")
    return 36


def mutate(identifier: str, base: dict[str, Any]) -> tuple[dict[str, Any], bytes | None]:
    value = deepcopy(base)
    raw = None
    if identifier == "unknown-top-level-field": value["extra"] = 1
    elif identifier == "missing-top-level-field": del value["capture"]
    elif identifier == "wrong-schema": value["schema"] = "wrong"
    elif identifier == "wrong-semantic-version": value["semantic_version"] = 2
    elif identifier == "repository-revision-mismatch": value["source"]["revision"] = "0" * 40
    elif identifier == "repository-tree-mismatch": value["source"]["tree_identity"] = "0" * 40
    elif identifier == "source-container-identity-mismatch": value["source"]["source_container_identity"] = "sha256:" + "0" * 64
    elif identifier == "decoded-template-identity-mismatch": value["source"]["decoded_template_identity"] = "sha256:" + "0" * 64
    elif identifier == "admission-identity-mismatch": value["source"]["admission_record_identity"] = "sha256:" + "0" * 64
    elif identifier == "capture-profile-mismatch": value["capture"]["compatibility_profile"] = "wrong"
    elif identifier == "capture-environment-mismatch": value["capture"]["reference_environment_identity"] = "sha256:" + "0" * 64
    elif identifier == "capture-contract-mismatch": value["capture"]["t1_2_contract_identity"] = "sha256:" + "0" * 64
    elif identifier == "capture-plan-mismatch": value["capture"]["capture_plan_identity"] = "sha256:" + "0" * 64
    elif identifier == "capture-tool-mismatch": value["capture"]["capture_tool_identity"] = "sha256:" + "0" * 64
    elif identifier == "case-count-under": value["cases"].pop()
    elif identifier == "duplicate-case-id": value["cases"][1]["id"] = value["cases"][0]["id"]
    elif identifier == "request-identity-mismatch": value["cases"][0]["logical_request_identity"] = "sha256:" + "0" * 64
    elif identifier == "processor-non-null": value["cases"][0]["logical_request"]["processor_identity"] = "x"
    elif identifier == "normalizer-mismatch": value["cases"][0]["logical_request"]["render_input_normalizer_identity"] = "x"
    elif identifier == "tokenizer-identity-mismatch": value["cases"][0]["logical_request"]["tokenizer_identity"] = "x"
    elif identifier == "required-capabilities-mismatch": value["cases"][0]["required_capabilities"] = ["System"]
    elif identifier == "content-one-over": value["cases"][0]["logical_request"]["messages"][0]["content"] = "x" * 4097
    elif identifier == "rendered-byte-count-mismatch": value["cases"][0]["outcome"]["rendered_utf8_bytes"] += 1
    elif identifier == "rendered-digest-mismatch": value["cases"][0]["outcome"]["rendered_sha256"] = "sha256:" + "0" * 64
    elif identifier == "error-category-mismatch": value["cases"][9]["outcome"]["category"] = "wrong"
    elif identifier == "error-message-mismatch": value["cases"][9]["outcome"]["message"] = "wrong"
    elif identifier == "record-identity-mismatch": value["record_identity"] = "sha256:" + "0" * 64
    elif identifier == "noncanonical-record": raw = json.dumps(value, indent=2).encode() + b"\n"
    else: raise AssertionError(f"unimplemented negative case: {identifier}")
    return value, raw


def check_negative() -> int:
    inventory = load("fixtures/t1.2/negative-cases.json")["cases"]
    if len(inventory) != len(set(inventory)):
        raise AssertionError("duplicate negative case")
    base = load("fixtures/t1.2/oracles/mistral-7b-instruct-v0.1.json")
    for identifier in inventory:
        value, raw = mutate(identifier, base)
        try:
            validate_oracle(value, "mistral-7b-instruct-v0.1", raw)
        except ContractError:
            continue
        raise AssertionError(f"negative case accepted: {identifier}")
    return len(inventory)


def check_bounds() -> int:
    def bounded_content(value: str) -> None:
        if len(value.encode("utf-8")) > 4096:
            raise ContractError("message content bound exceeded")
    bounded_content("x" * 4096)
    try: bounded_content("x" * 4097)
    except ContractError: pass
    else: raise AssertionError("one-over message bound accepted")
    bounds = load("contracts/t1.2/bounds.json")
    for maximum, message in ((bounds["rendered_utf8_bytes"], "rendered"),(bounds["record_json_bytes"], "record"),(bounds["capture_directory_bytes"], "directory")):
        capture_oracles.require_maximum(maximum, maximum, message)
        try: capture_oracles.require_maximum(maximum + 1, maximum, message)
        except ContractError: pass
        else: raise AssertionError(f"one-over {message} bound accepted")
    return 8


def check_reproducibility(scratch: Path) -> int:
    output = scratch / "recaptured"
    capture_oracles.capture(output)
    for slug in SOURCES:
        if (output / f"{slug}.json").read_bytes() != (ROOT / "fixtures/t1.2/oracles" / f"{slug}.json").read_bytes():
            raise AssertionError("recapture differs")
    failed = scratch / "failed"
    try: capture_oracles.capture(failed, qualification_fail_after_sources=1)
    except ContractError: pass
    else: raise AssertionError("injected capture failure accepted")
    if failed.exists(): raise AssertionError("failure-atomic capture leaked output")
    before = {p.name:p.read_bytes() for p in output.iterdir()}
    try: capture_oracles.capture(output)
    except ContractError: pass
    else: raise AssertionError("capture overwrote existing output")
    if before != {p.name:p.read_bytes() for p in output.iterdir()}:
        raise AssertionError("collision changed existing capture")
    return 5


def check_network() -> int:
    if not exercise_network_guard():
        raise AssertionError("network guard did not reject operation")
    for tool in ("tools/t1_1/reference_runner.py", "tools/t1_1/admit_source.py"):
        result = subprocess.run([sys.executable, str(ROOT / tool), "--self-test-network-guard"], cwd=ROOT, env={"LC_ALL":"C","TZ":"UTC","PYTHONDONTWRITEBYTECODE":"1"}, capture_output=True, check=False)
        if result.returncode != 0: raise AssertionError(f"network self-test failed: {tool}")
    return 3


def check_manifest_file(relative: str) -> int:
    manifest = load(relative)
    for artifact in manifest["artifacts"]:
        data = (ROOT / artifact["path"]).read_bytes()
        if len(data) != artifact["bytes"] or hashlib.sha256(data).hexdigest() != artifact["sha256"]:
            raise AssertionError(f"manifest artifact mismatch: {artifact['path']}")
    return len(manifest["artifacts"])


def check_manifests() -> int:
    contract = load("contracts/t1.2/contract-manifest.json")
    listing = b"".join((item["path"] + "\0" + item["sha256"] + "\n").encode() for item in contract["artifacts"])
    if contract["contract_identity"] != sha256_bytes(listing):
        raise AssertionError("T1.2 contract identity mismatch")
    count = check_manifest_file("contracts/t1.2/contract-manifest.json")
    count += check_manifest_file("fixtures/t1.2/fixture-manifest.json")
    count += check_manifest_file("qualification/t1.2/evidence-manifest.json")
    return count


def check_equivalence() -> int:
    report = load("fixtures/t1.2/equivalence-report.json")
    plan_identity = sha256_bytes((ROOT / "contracts/t1.2/capture-plan.json").read_bytes())
    if report["capture_plan_identity"] != plan_identity or report["result"] != "equivalent_within_exercised_scope":
        raise AssertionError("equivalence report scope mismatch")
    for member in report["members"]:
        oracle = load(member["oracle_path"])
        if member["oracle_record_identity"] != oracle["record_identity"] or member["revision"] != oracle["source"]["revision"]:
            raise AssertionError("equivalence member correlation mismatch")
    if report["exercised_case_ids"] != [item["id"] for item in load("contracts/t1.2/capture-plan.json")["cases"]]:
        raise AssertionError("equivalence exercised scope mismatch")
    return len(report["members"])


def check_frozen() -> int:
    paths = ("contracts/t0.2","fixtures/t0.2","contracts/t0.3","fixtures/t0.3","qualification/t0.3","contracts/t1.1","fixtures/t1.1","qualification/t1.1","tools/t1_1","profiles","include","schemas/templarity.render-request.v1.schema.json","schemas/templarity.render-result.v1.schema.json","schemas/templarity.tokenization-contract.v1.schema.json","schemas/templarity.normalizer-contract.v1.schema.json","schemas/templarity.worker-message.v1.schema.json","schemas/templarity.template-source-admission.v1.schema.json","schemas/templarity.template-source-admission.v2.schema.json","schemas/templarity.repository-tree-evidence.v1.schema.json")
    if subprocess.run(["git","diff","--quiet","e6536de9cbadeaf918c0198e7add6f90418a8437","--",*paths], cwd=ROOT, check=False).returncode != 0:
        raise AssertionError("frozen T0/T1.1 artifact changed")
    return sum(1 for path in paths for _ in ([ROOT / path] if (ROOT / path).is_file() else (ROOT / path).rglob("*")) if _.is_file())


def check_residue() -> int:
    prohibited = list(ROOT.rglob("__pycache__")) + list(ROOT.rglob("*.pyc")) + list(ROOT.rglob("*.whl"))
    if prohibited:
        raise AssertionError("generated Python residue retained")
    if any(path.name.endswith((".safetensors", ".bin", ".pt", ".model")) for path in (ROOT / "fixtures/t1.2").rglob("*")):
        raise AssertionError("model or tokenizer asset retained")
    return 2


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--expected", default="qualification/t1.2/expected-output.json")
    args = parser.parse_args()
    if os.environ.get("LC_ALL") != "C" or os.environ.get("TZ") != "UTC":
        raise SystemExit("LC_ALL=C and TZ=UTC are required")
    scratch = Path(tempfile.mkdtemp(prefix="templarity-t1.2-verify-", dir=Path.home() / "tmp"))
    try:
        checks = {"contracts":check_contracts(),"admissions":check_admissions(),"oracles":check_oracles(),"negative_cases":check_negative(),"bounds":check_bounds(),"reproducibility":check_reproducibility(scratch),"network_rejection":check_network(),"manifests":check_manifests(),"equivalence":check_equivalence(),"frozen_artifacts":check_frozen(),"residue":check_residue()}
        output = {"schema":"templarity.t1.2-qualification-output.v1","checks":checks,"result":"pass"}
        encoded = json.dumps(output, ensure_ascii=False, sort_keys=True, indent=2).encode() + b"\n"
        expected = ROOT / args.expected
        if expected.exists() and encoded != expected.read_bytes():
            raise AssertionError("qualification output mismatch")
        sys.stdout.buffer.write(encoded)
    finally:
        shutil.rmtree(scratch)


if __name__ == "__main__":
    main()
