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


def update_result_identity(case: dict[str, Any]) -> None:
    result = case["outcome"]["result"]
    case["outcome"]["result_identity"] = sha256_bytes(canonical_json_bytes(result, newline=False))


def update_record_identity(record: dict[str, Any]) -> None:
    payload = {key:value for key,value in record.items() if key != "record_identity"}
    record["record_identity"] = sha256_bytes(canonical_json_bytes(payload, newline=False))


def validate_oracle(value: Any, slug: str, raw: bytes | None = None, *, record_limit: int | None = None) -> None:
    bounds = load("contracts/t1.2/bounds.json")
    exact_keys(value, {"schema","semantic_version","source","capture","cases","record_identity"})
    if value["schema"] != "templarity.t1.2-oracle-record.v2" or value["semantic_version"] != 2:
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
        "development_tokenizer_identity":plan["development_tokenizer_identity"],
    }
    if value["capture"] != expected_capture or len(value["cases"]) != bounds["cases_per_source"]:
        raise ContractError("capture identity or case count mismatch")
    container = strict_json_bytes((source_root / "tokenizer_config.json").read_bytes())
    template = container["chat_template"]
    raw_hash = sha256_bytes(template.encode())
    seen = set()
    for actual, planned in zip(value["cases"], plan["cases"], strict=True):
        exact_keys(actual, {"id","covers","request","request_identity","outer_call","outcome"})
        if actual["id"] != planned["id"] or actual["id"] in seen or actual["covers"] != planned["covers"]:
            raise ContractError("case inventory mismatch")
        seen.add(actual["id"])
        request = actual["request"]
        expected_request = capture_oracles.make_request(planned, template, plan)
        capture_oracles.validate_request(request, content_limit=bounds["message_content_utf8_bytes"])
        if request != expected_request or request["template"]["bundle"]["source"] != template:
            raise ContractError("T0.2 request correlation mismatch")
        if actual["request_identity"] != capture_oracles.request_identity(request):
            raise ContractError("request identity mismatch")
        if actual["outer_call"] != {"compatibility_profile":PROFILE,"fallback_policy":"AllowPython"}:
            raise ContractError("outer call correlation mismatch")
        outcome = actual["outcome"]
        if outcome["kind"] != planned["expected"]:
            raise ContractError("planned outcome mismatch")
        if outcome["kind"] == "success":
            exact_keys(outcome, {"kind","result","result_identity"})
            result = outcome["result"]
            capture_oracles.validate_result(result, request, rendered_limit=bounds["rendered_utf8_bytes"])
            if result["raw_hash"] != raw_hash or outcome["result_identity"] != sha256_bytes(canonical_json_bytes(result, newline=False)):
                raise ContractError("T0.2 result identity mismatch")
        else:
            exact_keys(outcome, {"kind","error"})
            exact_keys(outcome["error"], {"category","exception_type","message"})
            error = outcome["error"]
            if error["category"] != "reference_template_error" or not isinstance(error["exception_type"], str) or not error["exception_type"] or not isinstance(error["message"], str) or not error["message"] or len(error["message"].encode()) > 4096:
                raise ContractError("structured error mismatch")
            if planned.get("expected_error") != {"exception_type":error["exception_type"],"message":error["message"]}:
                raise ContractError("structured error differs from capture plan")
    payload = {key:item for key,item in value.items() if key != "record_identity"}
    if value["record_identity"] != sha256_bytes(canonical_json_bytes(payload, newline=False)):
        raise ContractError("record identity mismatch")
    maximum = bounds["record_json_bytes"] if record_limit is None else record_limit
    canonical = capture_oracles.canonical_oracle_bytes(value, maximum=maximum)
    if raw is not None and canonical != raw:
        raise ContractError("record is not canonical")


def check_contracts() -> int:
    bounds = load("contracts/t1.2/bounds.json")
    plan = load("contracts/t1.2/capture-plan.json")
    schema = load("schemas/templarity.t1.2-oracle-record.v2.schema.json")
    tokenizer_contract_bytes = (ROOT / "contracts/t1.2/development-tokenizer-contract.json").read_bytes()
    tokenizer_contract = strict_json_bytes(tokenizer_contract_bytes)
    expected_tokenizer = "urn:templarity:tokenizer:" + sha256_bytes(tokenizer_contract_bytes)
    if bounds["sources"] != 3 or bounds["cases_per_source"] != 27 or len(plan["cases"]) != 27:
        raise AssertionError("T1.2 bounds or plan mismatch")
    if plan["schema"] != "templarity.t1.2-capture-plan.v2" or plan["development_tokenizer_identity"] != expected_tokenizer:
        raise AssertionError("capture plan or development tokenizer identity mismatch")
    if tokenizer_contract["identity_basis"] != "exact retained UTF-8 file bytes, including indentation and final newline" or "not a complete tokenizer asset" not in tokenizer_contract["scope"]:
        raise AssertionError("development tokenizer identity scope ambiguous")
    for case in plan["cases"]:
        if (case["expected"] == "error") != (set(case.get("expected_error", {})) == {"exception_type","message"}):
            raise AssertionError("capture plan error expectation mismatch")
    if schema.get("$schema") != "https://json-schema.org/draft/2020-12/schema" or schema.get("additionalProperties") is not False or set(schema["required"]) != set(schema["properties"]):
        raise AssertionError("oracle schema is not closed and fully required")
    refs = json.dumps(schema)
    if "templarity.render-request.v1.schema.json" not in refs or "templarity.render-result.v1.schema.json" not in refs:
        raise AssertionError("oracle wrapper does not reference frozen T0.2 schemas")
    return 5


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
        review = record["license_review"]
        if review["reviewed_by"] != "Templarity project owner" or review["exact_file_coverage_decision"] != "approved" or review["conflicting_terms_decision"] != "reviewed_no_conflict" or review["per_file_terms_decision"] != "reviewed_no_conflict":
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
    return len(SOURCES) * load("contracts/t1.2/bounds.json")["cases_per_source"]


def mutate(identifier: str, base: dict[str, Any]) -> tuple[dict[str, Any], bytes | None]:
    value = deepcopy(base)
    raw = None
    case = value["cases"][0]
    result = case["outcome"]["result"]
    if identifier == "unknown-top-level-field": value["extra"] = 1
    elif identifier == "missing-top-level-field": del value["capture"]
    elif identifier == "wrong-schema": value["schema"] = "wrong"
    elif identifier == "wrong-semantic-version": value["semantic_version"] = 1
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
    elif identifier == "capture-tokenizer-mismatch": value["capture"]["development_tokenizer_identity"] = "urn:templarity:tokenizer:sha256:" + "0" * 64
    elif identifier == "case-count-under": value["cases"].pop()
    elif identifier == "duplicate-case-id": value["cases"][1]["id"] = value["cases"][0]["id"]
    elif identifier == "request-unknown-field": case["request"]["extra"] = 1
    elif identifier == "request-schema-mismatch": case["request"]["schema"] = "wrong"
    elif identifier == "request-template-source-mismatch": case["request"]["template"]["bundle"]["source"] += "x"
    elif identifier == "request-identity-mismatch": case["request_identity"] = "sha256:" + "0" * 64
    elif identifier == "request-processor-non-null": case["request"]["processor_identity"] = "urn:templarity:processor:sha256:" + "0" * 64
    elif identifier == "request-normalizer-mismatch": case["request"]["render_input_normalizer_identity"] = "x"
    elif identifier == "request-tokenizer-mismatch": case["request"]["tokenizer_identity"] = "urn:templarity:tokenizer:sha256:" + "0" * 64
    elif identifier == "request-duplicate-special-token": case["request"]["special_tokens"].append(deepcopy(case["request"]["special_tokens"][0]))
    elif identifier == "request-invalid-continuation": case["request"]["options"]["continue_final_message"] = {"enabled":True,"final_field":"wrong"}
    elif identifier == "request-content-one-over": case["request"]["messages"][0]["content"] = "x" * 4097
    elif identifier == "outer-profile-mismatch": case["outer_call"]["compatibility_profile"] = "wrong"
    elif identifier == "outer-policy-mismatch": case["outer_call"]["fallback_policy"] = "NativeOnly"
    elif identifier == "result-schema-mismatch": result["schema"] = "wrong"
    elif identifier == "result-backend-mismatch": result["backend"] = "native"
    elif identifier == "result-raw-hash-mismatch": result["raw_hash"] = "sha256:" + "0" * 64
    elif identifier == "result-profile-mismatch": result["compatibility_profile"] = "wrong"
    elif identifier == "result-normalizer-mismatch": result["render_input_normalizer_identity"] = "x"
    elif identifier == "result-capabilities-mismatch": result["required_capabilities"] = ["System"]
    elif identifier == "result-tokenization-mismatch": result["tokenization_contract"]["tokenizer_identity"] = "urn:templarity:tokenizer:sha256:" + "0" * 64
    elif identifier == "result-identity-mismatch": case["outcome"]["result_identity"] = "sha256:" + "0" * 64
    elif identifier == "result-rendered-one-over": result["rendered_utf8"] = "x" * 65537
    elif identifier == "error-category-mismatch": value["cases"][15]["outcome"]["error"]["category"] = "wrong"
    elif identifier == "error-type-mismatch": value["cases"][15]["outcome"]["error"]["exception_type"] = ""
    elif identifier == "error-message-empty": value["cases"][15]["outcome"]["error"]["message"] = ""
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


def fit_record(record: dict[str, Any], target: int) -> dict[str, Any]:
    value = deepcopy(record)
    for case in value["cases"]:
        if case["outcome"]["kind"] != "success":
            continue
        current = len(canonical_json_bytes(value, newline=True))
        if current >= target:
            break
        result = case["outcome"]["result"]
        room = 65536 - len(result["rendered_utf8"].encode())
        addition = min(room, target - current)
        result["rendered_utf8"] += "x" * addition
        update_result_identity(case)
        update_record_identity(value)
    if len(canonical_json_bytes(value, newline=True)) != target:
        raise AssertionError("could not construct exact-fit oracle record")
    return value


def check_bounds(scratch: Path) -> int:
    bounds = load("contracts/t1.2/bounds.json")
    base = load("fixtures/t1.2/oracles/mistral-7b-instruct-v0.1.json")
    request = deepcopy(base["cases"][0]["request"])
    request["messages"][0]["content"] = "x" * bounds["message_content_utf8_bytes"]
    capture_oracles.validate_request(request, content_limit=bounds["message_content_utf8_bytes"])
    request["messages"][0]["content"] += "x"
    try: capture_oracles.validate_request(request, content_limit=bounds["message_content_utf8_bytes"])
    except ContractError: pass
    else: raise AssertionError("one-over request content accepted")

    result = deepcopy(base["cases"][0]["outcome"]["result"])
    result["rendered_utf8"] = "x" * bounds["rendered_utf8_bytes"]
    capture_oracles.validate_result(result, base["cases"][0]["request"], rendered_limit=bounds["rendered_utf8_bytes"])
    result["rendered_utf8"] += "x"
    try: capture_oracles.validate_result(result, base["cases"][0]["request"], rendered_limit=bounds["rendered_utf8_bytes"])
    except ContractError: pass
    else: raise AssertionError("one-over rendered result accepted")

    exact_record = fit_record(base, bounds["record_json_bytes"])
    validate_oracle(exact_record, "mistral-7b-instruct-v0.1", record_limit=bounds["record_json_bytes"])
    over_record = deepcopy(exact_record)
    success = next(case for case in over_record["cases"] if case["outcome"]["kind"] == "success" and len(case["outcome"]["result"]["rendered_utf8"].encode()) < 65536)
    success["outcome"]["result"]["rendered_utf8"] += "x"
    update_result_identity(success)
    update_record_identity(over_record)
    try: validate_oracle(over_record, "mistral-7b-instruct-v0.1", record_limit=bounds["record_json_bytes"])
    except ContractError: pass
    else: raise AssertionError("one-over serialized record accepted")

    exact_stage = scratch / "directory-exact-stage"
    exact_stage.mkdir()
    (exact_stage / "record.json").write_bytes(b"x" * bounds["capture_directory_bytes"])
    exact_output = scratch / "directory-exact-output"
    capture_oracles.publish_directory(exact_stage, exact_output, maximum_bytes=bounds["capture_directory_bytes"])
    if (exact_output / "record.json").stat().st_size != bounds["capture_directory_bytes"]:
        raise AssertionError("exact-fit directory publication mismatch")
    over_stage = scratch / "directory-over-stage"
    over_stage.mkdir()
    (over_stage / "record.json").write_bytes(b"x" * (bounds["capture_directory_bytes"] + 1))
    try: capture_oracles.publish_directory(over_stage, scratch / "directory-over-output", maximum_bytes=bounds["capture_directory_bytes"])
    except ContractError: pass
    else: raise AssertionError("one-over directory publication accepted")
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
    before = {path.name:path.read_bytes() for path in output.iterdir()}
    try: capture_oracles.capture(output)
    except ContractError: pass
    else: raise AssertionError("capture overwrote existing output")
    if before != {path.name:path.read_bytes() for path in output.iterdir()}:
        raise AssertionError("collision changed existing capture")
    race = scratch / "raced"
    try: capture_oracles.capture(race, qualification_race_destination=True)
    except ContractError: pass
    else: raise AssertionError("raced destination was replaced")
    if not race.is_dir() or any(race.iterdir()):
        raise AssertionError("atomic no-replace race did not preserve destination")
    original = os.environ.pop("PYTHONDONTWRITEBYTECODE")
    try:
        try: capture_oracles.capture(scratch / "bad-environment")
        except ContractError: pass
        else: raise AssertionError("capture accepted incomplete environment")
    finally:
        os.environ["PYTHONDONTWRITEBYTECODE"] = original
    original_make_result = capture_oracles.make_result
    def fail_after_render(*_args: Any, **_kwargs: Any) -> dict[str, Any]:
        raise TypeError("injected post-render failure")
    capture_oracles.make_result = fail_after_render
    try:
        try: capture_oracles.capture(scratch / "post-render-failure")
        except TypeError as error:
            if str(error) != "injected post-render failure":
                raise
        else: raise AssertionError("post-render TypeError was normalized")
    finally:
        capture_oracles.make_result = original_make_result
    return 8


def check_network() -> int:
    if not exercise_network_guard():
        raise AssertionError("network guard did not reject operation")
    for tool in ("tools/t1_1/reference_runner.py", "tools/t1_1/admit_source.py"):
        result = subprocess.run([sys.executable, str(ROOT / tool), "--self-test-network-guard"], cwd=ROOT, env={"LC_ALL":"C","TZ":"UTC","PYTHONDONTWRITEBYTECODE":"1","PYTHONHASHSEED":"1"}, capture_output=True, check=False)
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
    return sum(check_manifest_file(path) for path in ("contracts/t1.2/contract-manifest.json","fixtures/t1.2/fixture-manifest.json","qualification/t1.2/evidence-manifest.json"))


def check_equivalence() -> int:
    report = load("fixtures/t1.2/equivalence-report.json")
    if report["capture_plan_identity"] != sha256_bytes((ROOT / "contracts/t1.2/capture-plan.json").read_bytes()) or report["result"] != "equivalent_within_exercised_scope":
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
    return sum(1 for path in paths for item in ([ROOT / path] if (ROOT / path).is_file() else (ROOT / path).rglob("*")) if item.is_file())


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
    capture_oracles.verify_capture_environment()
    scratch = Path(tempfile.mkdtemp(prefix="templarity-t1.2-verify-", dir=Path.home() / "tmp"))
    try:
        checks = {
            "contracts":check_contracts(), "admissions":check_admissions(),
            "oracles":check_oracles(), "negative_cases":check_negative(),
            "bounds":check_bounds(scratch), "reproducibility":check_reproducibility(scratch),
            "network_rejection":check_network(), "manifests":check_manifests(),
            "equivalence":check_equivalence(), "frozen_artifacts":check_frozen(),
            "residue":check_residue(),
        }
        output = {"schema":"templarity.t1.2-qualification-output.v2","checks":checks,"result":"pass"}
        encoded = json.dumps(output, ensure_ascii=False, sort_keys=True, indent=2).encode() + b"\n"
        expected = ROOT / args.expected
        if expected.exists() and encoded != expected.read_bytes():
            raise AssertionError("qualification output mismatch")
        sys.stdout.buffer.write(encoded)
    finally:
        shutil.rmtree(scratch)


if __name__ == "__main__":
    main()
