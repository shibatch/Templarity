#!/usr/bin/env python3
"""Offline T1.1 qualification for the reference runner and admission gate."""

from __future__ import annotations

import argparse
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
from typing import Any, Callable


ROOT = Path(__file__).resolve().parents[2]
TOOL_ROOT = ROOT / "tools/t1_1"
sys.path.insert(0, str(TOOL_ROOT))

from common import (  # noqa: E402
    ContractError,
    canonical_json_bytes,
    read_bounded_file,
    require_scratch_root,
    sha256_bytes,
    strict_json_bytes,
)
from admit_source import (  # noqa: E402
    check_model_card_metadata_shape,
    parse_model_card,
    publish_record,
    require_record_version,
    validate_record,
)


BASE_COMMIT = "2cd67ab91cd1e783a9ae1ee64d9250c07fb42c0a"
# SHA-256 of the per-file SHA-256 listing sorted by repository-relative UTF-8
# path bytes. This definition is independent of the invoking locale.
FROZEN_AGGREGATE = "ae5bb201fa8bc91cb3f72b8f076d57a06457e1b558713ba67996fd61b3a63f18"
HISTORICAL_V1_MANIFEST_BYTES = 904
HISTORICAL_V1_MANIFEST_SHA256 = "c385eef64608218b2b0bc36b4095fbc4e4bb2304ab62ce6ff50d54c01831fcef"
HISTORICAL_V1_CONTRACT_IDENTITY = "sha256:a3b0f37f05d8df41cd36833c4c790247bd29e1a8a85d9ef5f3b97f3b14cb3f6c"
CHECK_NAMES = (
    "contracts", "admission_positive", "runner_positive", "negative_cases",
    "reproducibility", "environment_link", "manifests", "frozen_baseline",
    "documentation",
)
FROZEN_PATHS = (
    "profiles/hf-transformers-b3a36037-cpython314-jinja316-v1",
    "qualification/hf-transformers-b3a36037-cpython314-jinja316-v1",
    "doc/REFERENCE_PROFILE_QUALIFICATION.md",
    "doc/REQUEST_RESULT_CONTRACT.md",
    "contracts/t0.2",
    "fixtures/t0.2",
    "schemas/templarity.render-request.v1.schema.json",
    "schemas/templarity.render-result.v1.schema.json",
    "schemas/templarity.tokenization-contract.v1.schema.json",
    "schemas/templarity.normalizer-contract.v1.schema.json",
    "contracts/t0.3",
    "fixtures/t0.3",
    "doc/ERROR_ABI_WORKER_CONTRACT.md",
    "include/templarity/templarity.h",
    "schemas/templarity.worker-message.v1.schema.json",
    "qualification/t0.3",
)


def load(relative: str) -> Any:
    return strict_json_bytes((ROOT / relative).read_bytes())


def file_identity(relative: str) -> tuple[int, str]:
    data = (ROOT / relative).read_bytes()
    return len(data), hashlib.sha256(data).hexdigest()


def check_contracts(_state: dict[str, Any]) -> int:
    bounds = load("contracts/t1.1/development-bounds-v2.json")
    policy = load("contracts/t1.1/admission-policy-v2.json")
    parser = load("contracts/t1.1/model-card-parser-v2.json")
    redistribution = load("contracts/t1.1/apache-2.0-redistribution-v2.json")
    schema = load("schemas/templarity.template-source-admission.v2.schema.json")
    tree_schema = load("schemas/templarity.repository-tree-evidence.v1.schema.json")
    if bounds["schema"] != "templarity.t1.1-development-bounds.v2":
        raise AssertionError("development bounds identity mismatch")
    if policy["allowed_spdx_licenses"] != ["Apache-2.0"]:
        raise AssertionError("initial license allowlist mismatch")
    if policy.get("notice_candidate_rules") != {
        "repository_root_standard_notice_v1":["NOTICE", "NOTICE.txt", "NOTICE.md"]
    }:
        raise AssertionError("notice candidate policy mismatch")
    if schema.get("$schema") != "https://json-schema.org/draft/2020-12/schema" or schema.get("additionalProperties") is not False:
        raise AssertionError("admission schema is not closed Draft 2020-12")
    if set(schema["required"]) != set(schema["properties"]):
        raise AssertionError("admission schema top-level fields are not fully required")
    if parser["library"] != {
        "distribution":"huggingface_hub", "version":"1.26.0",
        "entry_point":"huggingface_hub.ModelCard(content, ignore_metadata_errors=False)",
    }:
        raise AssertionError("model-card parser identity mismatch")
    if redistribution["spdx_identifier"] != "Apache-2.0":
        raise AssertionError("redistribution evidence mismatch")
    if (
        tree_schema.get("additionalProperties") is not False
        or tree_schema["properties"]["schema"].get("const") != "templarity.repository-tree-evidence.v1"
        or tree_schema["properties"]["inventory_scope"].get("const") != "complete_recursive_tree"
        or tree_schema["properties"]["paths"].get("minItems") != 1
    ):
        raise AssertionError("repository tree evidence schema mismatch")
    return 6


def positive_records() -> list[tuple[str, str]]:
    return [
        ("fixtures/t1.1/valid/notice-present-admission.json", "fixtures/t1.1/synthetic-repositories/notice-present"),
        ("fixtures/t1.1/valid/notice-absent-admission.json", "fixtures/t1.1/synthetic-repositories/notice-absent"),
        ("fixtures/t1.1/valid/model-card-license-admission.json", "fixtures/t1.1/synthetic-repositories/model-card-license"),
    ]


def check_admission_positive(state: dict[str, Any]) -> int:
    scratch: Path = state["scratch"]
    for index, (record_path, evidence_root) in enumerate(positive_records()):
        raw = (ROOT / record_path).read_bytes()
        record = strict_json_bytes(raw)
        canonical = validate_record(record, ROOT / evidence_root)
        output = scratch / f"published-{index}.json"
        published = publish_record(record, ROOT / evidence_root, output)
        if output.read_bytes() != canonical or published != canonical:
            raise AssertionError("published admission bytes are not canonical")
    return len(positive_records())


def runner_environment(seed: str) -> dict[str, str]:
    return {
        "LC_ALL":"C", "TZ":"UTC", "PYTHONHASHSEED":seed,
        "PYTHONDONTWRITEBYTECODE":"1",
    }


def execute_runner(input_path: Path, source_root: Path, seed: str) -> subprocess.CompletedProcess[bytes]:
    return subprocess.run(
        [sys.executable, str(ROOT / "tools/t1_1/reference_runner.py"), "--input", str(input_path), "--source-root", str(source_root)],
        cwd=ROOT,
        env=runner_environment(seed),
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        timeout=40,
        check=False,
    )


def require_runner_failure(result: subprocess.CompletedProcess[bytes], expected: str) -> None:
    if result.returncode == 0 or expected.encode("utf-8") not in result.stderr:
        raise AssertionError(f"runner did not reject expected case: {expected}")


def check_runner_positive(state: dict[str, Any]) -> int:
    input_path = ROOT / "fixtures/t1.1/synthetic-repositories/notice-present/runner-input.json"
    source_root = input_path.parent
    outputs: list[bytes] = []
    for seed in ("1", "987654", "1"):
        result = execute_runner(input_path, source_root, seed)
        if result.returncode != 0:
            raise AssertionError("synthetic reference runner failed: " + result.stderr.decode("utf-8", "replace"))
        outputs.append(result.stdout)
    expected = (ROOT / "qualification/t1.1/expected-runner-output.json").read_bytes()
    if any(output != expected for output in outputs):
        raise AssertionError("reference runner normalized output mismatch")

    bounds = load("contracts/t1.1/development-bounds-v2.json")["runner"]
    exact_root = state["scratch"] / "exact-output"
    (exact_root / "templates").mkdir(parents=True)
    (exact_root / "templates/exact.jinja").write_text("{% for i in range(count) %}x{% endfor %}", encoding="utf-8")
    exact_request = {
        "schema":"templarity.reference-runner-input.v1", "compatibility_profile":"hf-transformers-b3a36037-cpython314-jinja316-v1",
        "template_path":"templates/exact.jinja", "conversations":[[{"role":"user","content":"x"}]],
        "template_kwargs":{"count":bounds["rendered_utf8_bytes"]},
    }
    exact_input = exact_root / "input.json"
    exact_input.write_bytes(canonical_json_bytes(exact_request, newline=True))
    exact_result = execute_runner(exact_input, exact_root, "1")
    if exact_result.returncode != 0:
        raise AssertionError("exact-fit runner output was rejected")
    exact_observation = strict_json_bytes(exact_result.stdout)
    if exact_observation["rendered_utf8_bytes"] != [bounds["rendered_utf8_bytes"]]:
        raise AssertionError("exact-fit rendered bound mismatch")
    state["runner_outputs"] = outputs
    return 4


def admission_mutation(
    identifier: str,
    present: dict[str, Any],
    absent: dict[str, Any],
    model_card: dict[str, Any],
) -> tuple[dict[str, Any], Path]:
    absent_cases = {
        "inconsistent-notice-absence", "container-byte-count-mismatch",
        "container-digest-mismatch", "container-duplicate-member",
        "container-member-missing", "container-member-wrong-type",
        "container-member-nul", "tree-empty-inventory", "tree-incomplete-inventory",
        "tree-source-path-omitted", "tree-license-path-omitted",
        "notice-candidate-rule-mismatch",
    }
    model_card_cases = {
        "mutable-model-card-reference", "readme-another-repository",
        "readme-another-revision", "readme-another-tree", "missing-readme",
        "readme-byte-count-mismatch", "readme-digest-mismatch",
        "community-mirror-authority", "unknown-authority",
        "copied-official-metadata", "missing-coverage-decision",
        "missing-conflicting-terms-review", "custom-use-restriction",
        "per-file-contrary-notice", "root-license-present-ignored",
        "root-license-contradicts-metadata", "model-card-spdx-mismatch",
        "model-card-network-operation", "old-version-as-revised",
        "revised-version-as-old",
    }
    record = deepcopy(
        model_card if identifier in model_card_cases else
        absent if identifier in absent_cases else present
    )
    root = ROOT / (
        "fixtures/t1.1/synthetic-repositories/model-card-license"
        if identifier in model_card_cases else
        "fixtures/t1.1/synthetic-repositories/notice-absent"
        if identifier in absent_cases else
        "fixtures/t1.1/synthetic-repositories/notice-present"
    )
    if identifier == "missing-license-evidence": record["license"]["evidence_path"] = "MISSING.fixture"
    elif identifier == "mutable-revision": record["official_repository"]["revision"] = "main"
    elif identifier == "malformed-revision": record["official_repository"]["revision"] = "1" * 39 + "z"
    elif identifier == "absolute-source-path": record["official_repository"]["source_path"] = "/templates/admitted.jinja"
    elif identifier == "source-path-traversal": record["official_repository"]["source_path"] = "../admitted.jinja"
    elif identifier == "noncanonical-source-path": record["official_repository"]["source_path"] = "templates//admitted.jinja"
    elif identifier == "source-byte-count-mismatch": record["source"]["decoded_utf8_bytes"] += 1
    elif identifier == "source-digest-mismatch": record["source"]["sha256"] = "sha256:" + "0" * 64
    elif identifier == "container-byte-count-mismatch": record["source"]["container_bytes"] += 1
    elif identifier == "container-digest-mismatch": record["source"]["container_sha256"] = "sha256:" + "0" * 64
    elif identifier in {"container-duplicate-member", "container-member-missing", "container-member-wrong-type", "container-member-nul"}:
        details = {
            "container-duplicate-member": ("invalid-source/duplicate-member.json", 51, "sha256:f6d0ddff8dbe958b4545f87527a4b0a0e3fbd0efa48fa35b8b3726d10724495b"),
            "container-member-missing": ("invalid-source/missing-member.json", 60, "sha256:dea52b653cf878eff9a7eb0428bbdaf39fd9404604871807ec434c97549bac55"),
            "container-member-wrong-type": ("invalid-source/wrong-member-type.json", 24, "sha256:c11480a566f5db0a5be273ea30d6221b53dc4e3354e9f9cac30dbfcabce98fbb"),
            "container-member-nul": ("invalid-source/nul-member.json", 33, "sha256:a8b9f64b71791f01f411a1d0b031c63bb70b064db2cd17818424706de5b7fdd4"),
        }
        path, count, identity = details[identifier]
        record["official_repository"]["source_path"] = path
        record["source"]["container_bytes"] = count
        record["source"]["container_sha256"] = identity
    elif identifier == "license-digest-mismatch": record["license"]["evidence_sha256"] = "sha256:" + "0" * 64
    elif identifier == "notice-evidence-mismatch": record["notice"]["sha256"] = "sha256:" + "0" * 64
    elif identifier == "license-outside-allowlist": record["license"]["spdx_identifier"] = "MIT"
    elif identifier == "gated-access": record["access"] = {"classification":"gated", "public":False, "gated":True}
    elif identifier == "custom-license": record["license"]["spdx_identifier"] = "LicenseRef-Custom"
    elif identifier == "ambiguous-license": record["license"]["spdx_identifier"] = "Apache-2.0 OR LicenseRef-Unknown"
    elif identifier == "missing-coverage-basis": record["license"]["coverage_basis"] = ""
    elif identifier == "missing-attribution-decision": del record["copyright_and_attribution"]["attribution_decision"]
    elif identifier == "missing-notice-decision": del record["notice"]
    elif identifier == "inconsistent-notice-absence": record["notice"]["checked_notice_paths"] = ["tokenizer_config.json"]
    elif identifier in {"tree-empty-inventory", "tree-incomplete-inventory", "tree-source-path-omitted", "tree-license-path-omitted"}:
        details = {
            "tree-empty-inventory": ("invalid-tree/empty-inventory.json", 314, "sha256:7041d729314fd172da0d2173183aa72ba2363b9c84473437df4a9da6ec9fd41f"),
            "tree-incomplete-inventory": ("invalid-tree/incomplete-scope.json", 344, "sha256:384a74bfbe20ccdfa7cd3bf38af4142ee289d780cd6f675f352aee89d7c0c168"),
            "tree-source-path-omitted": ("invalid-tree/source-path-omitted.json", 331, "sha256:a8037ce3ae603cd93bedcc0f0ccb37fed800c15a9e0f38d4df804025592f3813"),
            "tree-license-path-omitted": ("invalid-tree/license-path-omitted.json", 337, "sha256:88d3c480324de0997593798cc5fc939c22b6e4dce23e7fcdf742200d1fcbea68"),
        }
        path, count, identity = details[identifier]
        record["repository_tree"]["evidence_path"] = path
        record["repository_tree"]["evidence_bytes"] = count
        record["repository_tree"]["evidence_sha256"] = identity
    elif identifier == "notice-candidate-rule-mismatch":
        record["notice"]["notice_candidate_rule"] = "unrelated_notice_names_v1"
    elif identifier == "unknown-record-field": record["unknown"] = True
    elif identifier == "semantic-version-boolean": record["semantic_version"] = True
    elif identifier == "access-numeric-booleans": record["access"] = {"classification":"public_ungated", "public":1, "gated":0}
    elif identifier == "serialization-numeric-boolean": record["serialization"]["final_newline"] = 1
    elif identifier == "admission-contract-identity-mismatch": record["admission_contract_identity"] = "sha256:" + "0" * 64
    elif identifier == "policy-excluded-neutral-repository": record["official_repository"]["url"] = "https://fixtures.templarity.dev/policy-excluded-family-a"
    elif identifier == "mutable-model-card-reference": record["license"]["revision"] = "main"
    elif identifier == "readme-another-repository": record["license"]["repository_url"] = "https://fixtures.templarity.dev/another-repository"
    elif identifier == "readme-another-revision": record["license"]["revision"] = "4" * 40
    elif identifier == "readme-another-tree": record["license"]["tree_identity"] = "d" * 40
    elif identifier == "missing-readme": record["license"]["model_card_path"] = "MISSING.md"
    elif identifier == "readme-byte-count-mismatch": record["license"]["model_card_bytes"] += 1
    elif identifier == "readme-digest-mismatch": record["license"]["model_card_sha256"] = "sha256:" + "0" * 64
    elif identifier == "community-mirror-authority": record["repository_authority"]["classification"] = "community_mirror_fork_repack"
    elif identifier == "unknown-authority": record["repository_authority"]["classification"] = "unknown_authority"
    elif identifier == "copied-official-metadata":
        record["official_repository"]["url"] = "https://fixtures.templarity.dev/copied-repository"
        record["repository_authority"]["repository_url"] = record["official_repository"]["url"]
    elif identifier == "missing-coverage-decision": record["license_review"]["exact_file_coverage_decision"] = "not_approved"
    elif identifier in {"missing-conflicting-terms-review", "custom-use-restriction"}: record["license_review"]["conflicting_terms_decision"] = "not_reviewed" if identifier.startswith("missing") else "conflict_found"
    elif identifier == "per-file-contrary-notice": record["license_review"]["per_file_terms_decision"] = "conflict_found"
    elif identifier in {"root-license-present-ignored", "root-license-contradicts-metadata"}: pass
    elif identifier == "model-card-spdx-mismatch": record["license"]["spdx_identifier"] = "MIT"
    elif identifier == "old-version-as-revised":
        for field in (
            "repository_authority", "repository_tree", "license_review",
            "redistribution_obligations_identity",
        ):
            del record[field]
        del record["license"]["evidence_kind"]
    elif identifier in {"revised-version-as-old", "model-card-network-operation"}: pass
    else: raise AssertionError(f"unimplemented admission mutation: {identifier}")
    return record, root


def refresh_tree_record(record: dict[str, Any], root: Path, paths: list[str]) -> None:
    repository = record["official_repository"]
    tree = {
        "schema":"templarity.repository-tree-evidence.v1",
        "repository_url":repository["url"],
        "revision":repository["revision"],
        "tree_identity":repository["tree_identity"],
        "inventory_scope":"complete_recursive_tree",
        "paths":paths,
    }
    data = canonical_json_bytes(tree, newline=True)
    (root / "tree-evidence.json").write_bytes(data)
    record["repository_tree"] = {
        "evidence_path":"tree-evidence.json",
        "evidence_bytes":len(data),
        "evidence_sha256":sha256_bytes(data),
    }


def refresh_model_card_identity(record: dict[str, Any], root: Path) -> None:
    data = (root / "README.md").read_bytes()
    record["license"]["model_card_bytes"] = len(data)
    record["license"]["model_card_sha256"] = sha256_bytes(data)


def refresh_provenance_identity(record: dict[str, Any]) -> None:
    payload = {key: value for key, value in record.items() if key != "provenance_record_identity"}
    record["provenance_record_identity"] = sha256_bytes(canonical_json_bytes(payload, newline=False))


def check_model_card_cases(
    state: dict[str, Any],
    model_card: dict[str, Any],
    by_id: dict[str, dict[str, str]],
) -> set[str]:
    executed: set[str] = set()
    source = ROOT / "fixtures/t1.1/synthetic-repositories/model-card-license"
    file_cases = {
        "malformed-model-card-metadata":"malformed.md",
        "missing-model-card-license":"missing-license.md",
        "non-string-model-card-license":"non-string-license.md",
        "other-model-card-license":"other-license.md",
        "non-allowlisted-model-card-license":"non-allowlisted-license.md",
        "conflicting-license-name":"conflicting-license-name.md",
        "conflicting-license-link":"conflicting-license-link.md",
        "duplicate-model-card-license":"duplicate-license.md",
    }
    for identifier, fixture_name in file_cases.items():
        root = state["scratch"] / identifier
        shutil.copytree(source, root)
        (root / "README.md").write_bytes(
            (ROOT / "fixtures/t1.1/invalid-model-cards" / fixture_name).read_bytes()
        )
        record = deepcopy(model_card)
        refresh_model_card_identity(record, root)
        try:
            validate_record(record, root)
        except ContractError as error:
            if str(error) != by_id[identifier]["expected"]:
                raise AssertionError(f"wrong model-card rejection for {identifier}: {error}") from error
        else:
            raise AssertionError(f"model-card mutation passed: {identifier}")
        executed.add(identifier)

    recursive = b"---\nlicense: apache-2.0\nvalue: " + b"[" * 2000 + b"0" + b"]" * 2000 + b"\n---\n"
    try:
        parse_model_card(recursive, load("contracts/t1.1/development-bounds-v2.json")["admission"])
    except ContractError as error:
        if str(error) != by_id["recursive-model-card-metadata"]["expected"]:
            raise AssertionError(f"wrong recursive metadata rejection: {error}") from error
    else:
        raise AssertionError("recursive model-card metadata passed")
    executed.add("recursive-model-card-metadata")

    missing_root = state["scratch"] / "missing-readme"
    shutil.copytree(source, missing_root)
    (missing_root / "README.md").unlink()
    record = deepcopy(model_card)
    try:
        validate_record(record, missing_root)
    except ContractError as error:
        if str(error) != by_id["missing-readme"]["expected"]:
            raise AssertionError(f"wrong missing README rejection: {error}") from error
    else:
        raise AssertionError("missing README passed")
    executed.add("missing-readme")

    for identifier in ("root-license-present-ignored", "root-license-contradicts-metadata"):
        root = state["scratch"] / identifier
        shutil.copytree(source, root)
        license_bytes = (
            b"Apache License 2.0 synthetic root evidence\n" if identifier.endswith("ignored")
            else b"Contradictory synthetic proprietary terms\n"
        )
        (root / "LICENSE").write_bytes(license_bytes)
        record = deepcopy(model_card)
        refresh_tree_record(record, root, ["LICENSE", "README.md", "tokenizer_config.json", "tree-evidence.json"])
        try:
            validate_record(record, root)
        except ContractError as error:
            if str(error) != by_id[identifier]["expected"]:
                raise AssertionError(f"wrong root-license rejection for {identifier}: {error}") from error
        else:
            raise AssertionError(f"root-license mutation passed: {identifier}")
        executed.add(identifier)

    bounds = load("contracts/t1.1/development-bounds-v2.json")["admission"]
    exact_nesting: Any = None
    for _ in range(bounds["model_card_metadata_nesting"] - 1):
        exact_nesting = [exact_nesting]
    check_model_card_metadata_shape(exact_nesting, bounds)
    over_nesting = [exact_nesting]
    try:
        check_model_card_metadata_shape(over_nesting, bounds)
    except ContractError as error:
        if str(error) != by_id["model-card-metadata-nesting-one-over"]["expected"]:
            raise AssertionError(f"wrong metadata nesting rejection: {error}") from error
    else:
        raise AssertionError("model-card metadata nesting one-over passed")
    executed.add("model-card-metadata-nesting-one-over")

    exact_nodes = [None] * (bounds["model_card_metadata_nodes"] - 1)
    check_model_card_metadata_shape(exact_nodes, bounds)
    try:
        check_model_card_metadata_shape(exact_nodes + [None], bounds)
    except ContractError as error:
        if str(error) != by_id["model-card-metadata-nodes-one-over"]["expected"]:
            raise AssertionError(f"wrong metadata node rejection: {error}") from error
    else:
        raise AssertionError("model-card metadata node one-over passed")
    executed.add("model-card-metadata-nodes-one-over")

    prefix = b"---\nlicense: apache-2.0\n---\n"
    exact_root = state["scratch"] / "model-card-exact-fit"
    shutil.copytree(source, exact_root)
    exact_readme = prefix + b"x" * (bounds["model_card_utf8_bytes"] - len(prefix))
    (exact_root / "README.md").write_bytes(exact_readme)
    exact_record = deepcopy(model_card)
    refresh_model_card_identity(exact_record, exact_root)
    refresh_provenance_identity(exact_record)
    validate_record(exact_record, exact_root)

    over_root = state["scratch"] / "model-card-one-over"
    shutil.copytree(source, over_root)
    (over_root / "README.md").write_bytes(exact_readme + b"x")
    over_record = deepcopy(model_card)
    refresh_model_card_identity(over_record, over_root)
    try:
        validate_record(over_record, over_root)
    except ContractError as error:
        if str(error) != by_id["model-card-one-over"]["expected"]:
            raise AssertionError(f"wrong model-card one-over rejection: {error}") from error
    else:
        raise AssertionError("model-card one-over bound passed")
    executed.add("model-card-one-over")
    return executed


def check_negative_cases(state: dict[str, Any]) -> int:
    inventory = load("fixtures/t1.1/negative-cases.json")["cases"]
    identifiers = [case["id"] for case in inventory]
    if len(identifiers) != len(set(identifiers)):
        raise AssertionError("duplicate negative case identifier")
    present = load("fixtures/t1.1/valid/notice-present-admission.json")
    absent = load("fixtures/t1.1/valid/notice-absent-admission.json")
    model_card = load("fixtures/t1.1/valid/model-card-license-admission.json")
    admission_ids = {
        "missing-license-evidence", "mutable-revision", "malformed-revision", "absolute-source-path",
        "source-path-traversal", "noncanonical-source-path", "source-byte-count-mismatch", "source-digest-mismatch",
        "container-byte-count-mismatch", "container-digest-mismatch", "container-duplicate-member",
        "container-member-missing", "container-member-wrong-type",
        "container-member-nul", "tree-empty-inventory", "tree-incomplete-inventory",
        "tree-source-path-omitted", "tree-license-path-omitted",
        "notice-candidate-rule-mismatch",
        "license-digest-mismatch", "license-outside-allowlist", "gated-access", "custom-license",
        "notice-evidence-mismatch",
        "ambiguous-license", "missing-coverage-basis", "missing-attribution-decision",
        "missing-notice-decision", "inconsistent-notice-absence", "unknown-record-field",
        "semantic-version-boolean", "access-numeric-booleans", "serialization-numeric-boolean",
        "admission-contract-identity-mismatch",
        "policy-excluded-neutral-repository",
        "mutable-model-card-reference", "readme-another-repository",
        "readme-another-revision", "readme-another-tree",
        "readme-byte-count-mismatch", "readme-digest-mismatch",
        "community-mirror-authority", "unknown-authority",
        "copied-official-metadata", "missing-coverage-decision",
        "missing-conflicting-terms-review", "custom-use-restriction",
        "per-file-contrary-notice", "model-card-spdx-mismatch",
        "old-version-as-revised",
    }
    executed: set[str] = set()
    by_id = {case["id"]: case for case in inventory}
    for identifier in admission_ids:
        record, root = admission_mutation(identifier, present, absent, model_card)
        try:
            validate_record(record, root)
        except ContractError as error:
            if str(error) != by_id[identifier]["expected"]:
                raise AssertionError(f"wrong admission rejection for {identifier}: {error}") from error
        else:
            raise AssertionError(f"admission mutation passed: {identifier}")
        executed.add(identifier)

    executed.update(check_model_card_cases(state, model_card, by_id))

    try:
        require_record_version(model_card, 1)
    except ContractError as error:
        if str(error) != by_id["revised-version-as-old"]["expected"]:
            raise AssertionError(f"wrong old-contract rejection: {error}") from error
    else:
        raise AssertionError("revised record passed the old contract version gate")
    executed.add("revised-version-as-old")

    cli_cases = {
        "invalid-repository-url-cli": (deepcopy(present), ROOT / "fixtures/t1.1/synthetic-repositories/notice-present"),
        "nul-source-path-cli": (deepcopy(present), ROOT / "fixtures/t1.1/synthetic-repositories/notice-present"),
        "missing-evidence-root-cli": (deepcopy(present), state["scratch"] / "missing-evidence-root"),
    }
    cli_cases["invalid-repository-url-cli"][0]["official_repository"]["url"] = "https://[invalid"
    cli_cases["nul-source-path-cli"][0]["official_repository"]["source_path"] = "templates/invalid\x00.jinja"
    for identifier, (record, root) in cli_cases.items():
        record_path = state["scratch"] / f"{identifier}.json"
        record_path.write_bytes(canonical_json_bytes(record, newline=True))
        result = subprocess.run(
            [sys.executable, str(ROOT / "tools/t1_1/admit_source.py"), "--record", str(record_path), "--evidence-root", str(root)],
            cwd=ROOT, env=runner_environment("1"), stdout=subprocess.PIPE,
            stderr=subprocess.PIPE, timeout=10, check=False,
        )
        expected_stderr = f"ERROR: {by_id[identifier]['expected']}\n".encode()
        if (
            result.returncode != 2
            or result.stdout
            or result.stderr != expected_stderr
            or b"Traceback" in result.stderr
            or str(ROOT).encode() in result.stderr
            or str(Path.home()).encode() in result.stderr
        ):
            raise AssertionError(f"admission CLI leaked or returned unstable failure: {identifier}")
        executed.add(identifier)

    raw_cases = {
        "duplicate-json-key": ROOT / "fixtures/t1.1/invalid-json/duplicate-key.json",
        "invalid-utf8": ROOT / "fixtures/t0.2/invalid-json/malformed-utf8.json.bin",
    }
    for identifier, path in raw_cases.items():
        try:
            strict_json_bytes(path.read_bytes())
        except ContractError as error:
            if str(error) != by_id[identifier]["expected"]:
                raise AssertionError(f"wrong strict JSON rejection for {identifier}: {error}") from error
        else:
            raise AssertionError(f"strict JSON case passed: {identifier}")
        executed.add(identifier)

    bounds = load("contracts/t1.1/development-bounds-v2.json")["admission"]
    deep_json = ("[" * 10000 + "0" + "]" * 10000).encode()
    try:
        strict_json_bytes(
            deep_json,
            maximum_depth=bounds["json_nesting"],
            maximum_nodes=bounds["json_nodes"],
        )
    except ContractError as error:
        if str(error) != by_id["admission-json-too-deep"]["expected"]:
            raise AssertionError(f"wrong deep JSON rejection: {error}") from error
    else:
        raise AssertionError("deep admission JSON passed")
    executed.add("admission-json-too-deep")

    runner_source = ROOT / "fixtures/t1.1/synthetic-repositories/notice-present"
    base_input = strict_json_bytes((runner_source / "runner-input.json").read_bytes())
    unsupported = deepcopy(base_input)
    unsupported["compatibility_profile"] = "synthetic-unsupported-profile-v1"
    unsupported_path = state["scratch"] / "unsupported-profile.json"
    unsupported_path.write_bytes(canonical_json_bytes(unsupported, newline=True))
    result = execute_runner(unsupported_path, runner_source, "1")
    require_runner_failure(result, by_id["unsupported-profile-identity"]["expected"])
    executed.add("unsupported-profile-identity")

    reserved = deepcopy(base_input)
    reserved["template_kwargs"] = {"chat_template":"untrusted override"}
    reserved_path = state["scratch"] / "reserved-template-kwarg.json"
    reserved_path.write_bytes(canonical_json_bytes(reserved, newline=True))
    result = execute_runner(reserved_path, runner_source, "1")
    require_runner_failure(result, by_id["reserved-template-kwarg"]["expected"])
    executed.add("reserved-template-kwarg")

    integer_range = deepcopy(base_input)
    integer_range["template_kwargs"] = {"number":2**63}
    integer_path = state["scratch"] / "integer-out-of-range.json"
    integer_path.write_bytes(canonical_json_bytes(integer_range, newline=True))
    result = execute_runner(integer_path, runner_source, "1")
    require_runner_failure(result, by_id["integer-out-of-range"]["expected"])
    executed.add("integer-out-of-range")

    bounds = load("contracts/t1.1/development-bounds-v2.json")["runner"]
    oversized_input = state["scratch"] / "input-one-over.json"
    oversized_input.write_bytes(b" " * (bounds["input_json_bytes"] + 1))
    result = execute_runner(oversized_input, runner_source, "1")
    require_runner_failure(result, by_id["runner-input-one-over"]["expected"])
    executed.add("runner-input-one-over")

    output_root = state["scratch"] / "output-one-over"
    (output_root / "templates").mkdir(parents=True)
    (output_root / "templates/output.jinja").write_text("{% for i in range(count) %}x{% endfor %}", encoding="utf-8")
    output_request = {
        "schema":"templarity.reference-runner-input.v1", "compatibility_profile":"hf-transformers-b3a36037-cpython314-jinja316-v1",
        "template_path":"templates/output.jinja", "conversations":[[{"role":"user","content":"x"}]],
        "template_kwargs":{"count":bounds["rendered_utf8_bytes"] + 1},
    }
    output_input = output_root / "input.json"
    output_input.write_bytes(canonical_json_bytes(output_request, newline=True))
    result = execute_runner(output_input, output_root, "1")
    require_runner_failure(result, by_id["runner-output-one-over"]["expected"])
    executed.add("runner-output-one-over")

    network = subprocess.run(
        [sys.executable, str(ROOT / "tools/t1_1/reference_runner.py"), "--self-test-network-guard"],
        cwd=ROOT, env=runner_environment("1"), stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=10, check=False,
    )
    if network.returncode != 0 or b"network operation rejected" not in network.stdout:
        raise AssertionError("runner network operation was not rejected")
    executed.add("runner-network-operation")

    admission_network = subprocess.run(
        [sys.executable, str(ROOT / "tools/t1_1/admit_source.py"), "--self-test-network-guard"],
        cwd=ROOT, env=runner_environment("1"), stdout=subprocess.PIPE,
        stderr=subprocess.PIPE, timeout=10, check=False,
    )
    if admission_network.returncode != 0 or b"network operation rejected" not in admission_network.stdout:
        raise AssertionError("admission network operation was not rejected")
    executed.add("model-card-network-operation")

    publication_prefix = "templarity-t1.1-publication-"
    scratch_parent = Path.home() / "tmp"
    scratch_before = set(scratch_parent.glob(publication_prefix + "*"))
    failed_output = state["scratch"] / "partial-publication.json"
    try:
        publish_record(present, ROOT / "fixtures/t1.1/synthetic-repositories/notice-present", failed_output, qualification_fail_after_bytes=1)
    except ContractError as error:
        if (
            str(error) != by_id["failed-publication-cleanup"]["expected"]
            or failed_output.exists()
            or set(scratch_parent.glob(publication_prefix + "*")) != scratch_before
        ):
            raise AssertionError("failed publication retained partial output") from error
    else:
        raise AssertionError("injected publication failure passed")
    executed.add("failed-publication-cleanup")

    cross_output = state["scratch"] / "cross-filesystem.json"
    try:
        publish_record(
            present,
            ROOT / "fixtures/t1.1/synthetic-repositories/notice-present",
            cross_output,
            qualification_output_device=-1,
        )
    except ContractError as error:
        if (
            str(error) != by_id["cross-filesystem-publication"]["expected"]
            or cross_output.exists()
            or set(scratch_parent.glob(publication_prefix + "*")) != scratch_before
        ):
            raise AssertionError("cross-filesystem publication did not fail cleanly") from error
    else:
        raise AssertionError("cross-filesystem publication passed")
    executed.add("cross-filesystem-publication")

    existing_output = state["scratch"] / "existing-output.json"
    existing_output.write_bytes(b"sentinel\n")
    try:
        publish_record(present, ROOT / "fixtures/t1.1/synthetic-repositories/notice-present", existing_output)
    except ContractError as error:
        if str(error) != by_id["existing-output-preserved"]["expected"] or existing_output.read_bytes() != b"sentinel\n":
            raise AssertionError("existing publication target changed") from error
    else:
        raise AssertionError("existing publication target was overwritten")
    executed.add("existing-output-preserved")

    post_link_output = state["scratch"] / "post-link-failure.json"
    try:
        publish_record(
            present,
            ROOT / "fixtures/t1.1/synthetic-repositories/notice-present",
            post_link_output,
            qualification_fail_after_link=True,
        )
    except ContractError as error:
        if (
            str(error) != by_id["post-link-failure-cleanup"]["expected"]
            or post_link_output.exists()
            or set(scratch_parent.glob(publication_prefix + "*")) != scratch_before
        ):
            raise AssertionError("post-link failure retained output or scratch") from error
    else:
        raise AssertionError("post-link publication failure passed")
    executed.add("post-link-failure-cleanup")

    empty = subprocess.run(
        [sys.executable, str(Path(__file__).resolve()), "--checks", ""], cwd=ROOT,
        env={**runner_environment("1"), "TEMPLARITY_QUALIFICATION_NESTED":"1"},
        stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=10, check=False,
    )
    if empty.returncode == 0 or by_id["empty-qualification-selection"]["expected"].encode() not in empty.stderr:
        raise AssertionError("empty qualification selection did not fail")
    executed.add("empty-qualification-selection")

    if executed != set(identifiers):
        raise AssertionError(f"negative inventory execution mismatch: {executed ^ set(identifiers)}")
    return len(executed)


def check_reproducibility(state: dict[str, Any]) -> int:
    outputs = state.get("runner_outputs")
    if outputs is None:
        check_runner_positive(state)
        outputs = state["runner_outputs"]
    if not (outputs[0] == outputs[1] == outputs[2]):
        raise AssertionError("hash-seed or repeated runner output mismatch")
    if any(part in outputs[0] for part in (str(ROOT).encode(), str(Path.home()).encode(), b"timestamp", b"PYTHONHASHSEED")):
        raise AssertionError("runner output retained environment-local data")
    return 3


def check_environment_link(_state: dict[str, Any]) -> int:
    link = load("qualification/t1.1/environment-link.json")
    entries = (link["profile_manifest"], link["environment_lock"], link["runtime_requirements"])
    for entry in entries:
        if file_identity(entry["path"])[1] != entry["sha256"]:
            raise AssertionError(f"environment linkage mismatch: {entry['path']}")
    if link["direct_and_transitive_dependency_change"] is not False or link["runtime_dependency_authority"] is not False:
        raise AssertionError("T1.1 dependency boundary mismatch")
    return len(entries) + 1


def check_manifests(_state: dict[str, Any]) -> int:
    fixture = load("fixtures/t1.1/fixture-manifest.json")
    evidence = load("qualification/t1.1/evidence-manifest.json")
    historical_path = "contracts/t1.1/contract-manifest-v1.json"
    if file_identity(historical_path) != (
        HISTORICAL_V1_MANIFEST_BYTES,
        HISTORICAL_V1_MANIFEST_SHA256,
    ):
        raise AssertionError("historical T1.1 v1 manifest bytes changed")
    historical = load(historical_path)
    current = load("contracts/t1.1/contract-manifest-v2.json")
    if historical["schema"] != "templarity.t1.1-contract-manifest.v1":
        raise AssertionError("historical T1.1 v1 manifest schema mismatch")
    if current["schema"] != "templarity.t1.1-contract-manifest.v2" or current["semantic_version"] != 2:
        raise AssertionError("current T1.1 v2 manifest version mismatch")

    non_contract_entries = fixture["artifacts"] + evidence["artifacts"]
    for group in (non_contract_entries, historical["artifacts"], current["artifacts"]):
        paths = [entry["path"] for entry in group]
        if len(paths) != len(set(paths)):
            raise AssertionError("duplicate T1.1 manifest artifact")
    entries = non_contract_entries + historical["artifacts"] + current["artifacts"]
    for entry in entries:
        if file_identity(entry["path"]) != (entry["bytes"], entry["sha256"]):
            raise AssertionError(f"T1.1 artifact identity mismatch: {entry['path']}")

    historical_input = b"".join(
        (entry["path"] + "\0" + entry["sha256"] + "\n").encode()
        for entry in historical["artifacts"]
    )
    historical_identity = sha256_bytes(historical_input)
    if (
        historical_identity != HISTORICAL_V1_CONTRACT_IDENTITY
        or historical["contract_identity"] != historical_identity
    ):
        raise AssertionError("historical T1.1 v1 contract identity mismatch")
    current_input = b"".join(
        (entry["path"] + "\0" + entry["sha256"] + "\n").encode()
        for entry in current["artifacts"]
    )
    if current["contract_identity"] != sha256_bytes(current_input):
        raise AssertionError("current T1.1 v2 contract identity mismatch")
    if current["supersedes_contract_identity"] != historical_identity:
        raise AssertionError("T1.1 v2 supersedes identity mismatch")
    return len(entries)


def frozen_files() -> list[Path]:
    result: list[Path] = []
    for relative in FROZEN_PATHS:
        path = ROOT / relative
        if path.is_dir():
            result.extend(item for item in path.rglob("*") if item.is_file())
        else:
            result.append(path)
    return sorted(set(result), key=lambda item: item.relative_to(ROOT).as_posix())


def check_frozen_baseline(_state: dict[str, Any]) -> int:
    changed = subprocess.run(["git", "diff", "--quiet", BASE_COMMIT, "--", *FROZEN_PATHS], cwd=ROOT, check=False).returncode
    if changed != 0:
        raise AssertionError("frozen T0.1-T0.3 artifact changed")
    listing = b"".join(
        hashlib.sha256(path.read_bytes()).hexdigest().encode() + b"  " + path.relative_to(ROOT).as_posix().encode() + b"\n"
        for path in frozen_files()
    )
    if hashlib.sha256(listing).hexdigest() != FROZEN_AGGREGATE:
        raise AssertionError("frozen T0.1-T0.3 aggregate identity mismatch")
    return len(frozen_files())


def check_documentation(_state: dict[str, Any]) -> int:
    for relative in ("README.md", "AGENTS.md", "doc/PROJECT_PLAN.md", "doc/T1_REFERENCE_TOOLING.md", "CODEX_THOUGHTS.md"):
        path = ROOT / relative
        text = path.read_text(encoding="utf-8")
        if not path.read_bytes().endswith(b"\n"):
            raise AssertionError(f"missing EOF newline: {relative}")
        for target in __import__("re").findall(r"\[[^]]*\]\(([^)]+)\)", text):
            if "://" in target or target.startswith("#"):
                continue
            if not (path.parent / target.split("#", 1)[0]).resolve().exists():
                raise AssertionError(f"broken local link: {relative}: {target}")
    stale = ("T1.1 remains the next task", "T1.1: pending")
    tooling_doc = (ROOT / "doc/T1_REFERENCE_TOOLING.md").read_text()
    if any(term in tooling_doc for term in stale) or __import__("re").search(r"(?<!~)/tmp/", tooling_doc):
        raise AssertionError("stale or prohibited T1.1 documentation wording")
    prohibited = list(ROOT.rglob("__pycache__")) + list(ROOT.rglob("*.pyc")) + list(ROOT.rglob("*.whl"))
    if prohibited:
        raise AssertionError("repository contains generated Python artifacts")
    return 5


CHECKS: dict[str, Callable[[dict[str, Any]], int]] = {
    "contracts":check_contracts,
    "admission_positive":check_admission_positive,
    "runner_positive":check_runner_positive,
    "negative_cases":check_negative_cases,
    "reproducibility":check_reproducibility,
    "environment_link":check_environment_link,
    "manifests":check_manifests,
    "frozen_baseline":check_frozen_baseline,
    "documentation":check_documentation,
}


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--checks", default=",".join(CHECK_NAMES))
    parser.add_argument("--expected", default="qualification/t1.1/expected-output.json")
    args = parser.parse_args()
    selected = [item for item in args.checks.split(",") if item]
    if not selected or any(item not in CHECKS for item in selected):
        raise SystemExit("at least one known check is required")
    scratch_parent = Path.home() / "tmp"
    scratch_parent.mkdir(parents=True, exist_ok=True)
    scratch = require_scratch_root(
        Path(tempfile.mkdtemp(dir=scratch_parent, prefix="templarity-t1.1-qualification-"))
    )
    state: dict[str, Any] = {"scratch":scratch}
    try:
        results = {name: CHECKS[name](state) for name in selected}
        output = {"schema":"templarity.t1.1-qualification-output.v1", "checks":results, "selected_count":len(selected), "result":"pass"}
        encoded = json.dumps(output, ensure_ascii=False, sort_keys=True, indent=2).encode("utf-8") + b"\n"
        if selected == list(CHECK_NAMES):
            if encoded != (ROOT / args.expected).read_bytes():
                raise AssertionError("qualification output mismatch")
        sys.stdout.buffer.write(encoded)
    finally:
        if scratch.exists():
            shutil.rmtree(scratch)


if __name__ == "__main__":
    main()
