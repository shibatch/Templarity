#!/usr/bin/env python3
"""Fail-closed exact-file template-source admission and publication tool."""

from __future__ import annotations

import argparse
import os
from pathlib import Path
import re
import sys
import tempfile
from typing import Any
from urllib.parse import urlsplit

from common import (
    ROOT,
    ContractError,
    canonical_json_bytes,
    checked_json_shape,
    read_bounded_file,
    require_exact_keys,
    require_relative_file,
    require_scratch_root,
    safe_unlink,
    sha256_bytes,
    strict_json_bytes,
    strict_utf8,
)


PROFILE_ID = "hf-transformers-b3a36037-cpython314-jinja316-v1"
ADMISSION_POLICY_SHA256 = "sha256:f636750b6cef873aa463dcafdc351e3c9b0703aa05c7f8f406adb2d829a1fdfb"
DEVELOPMENT_BOUNDS_SHA256 = "sha256:14fa4db61f22142df3fdbd364ae33421c5876aa298c52a025ec516a19b5f2d0f"
ADMISSION_SCHEMA_SHA256 = "sha256:42ac5e7596771575477c8500cef031500639023e49f50b01426e62d1bebdea70"
TREE_EVIDENCE_SCHEMA_SHA256 = "sha256:a96f0a33d6a2e2f7d47dfc8a083a66a435bc7e095975989a770e7f746a63701c"
ADMISSION_CONTRACT_IDENTITY = "sha256:a3b0f37f05d8df41cd36833c4c790247bd29e1a8a85d9ef5f3b97f3b14cb3f6c"
SHA256_PATTERN = re.compile(r"sha256:[0-9a-f]{64}\Z")
GIT_PATTERN = re.compile(r"[0-9a-f]{40}\Z")
SERIALIZATION = {
    "canonicalization":"UTF-8 JSON, lexicographically sorted keys, minimal separators, literal Unicode",
    "identity_payload":"canonical complete record excluding provenance_record_identity, without trailing newline",
    "final_newline":True,
}


def load_policy_and_bounds() -> tuple[dict[str, Any], dict[str, int]]:
    policy_bytes = (ROOT / "contracts/t1.1/admission-policy.json").read_bytes()
    bounds_bytes = (ROOT / "contracts/t1.1/development-bounds.json").read_bytes()
    schema_bytes = (ROOT / "schemas/templarity.template-source-admission.v1.schema.json").read_bytes()
    tree_schema_bytes = (ROOT / "schemas/templarity.repository-tree-evidence.v1.schema.json").read_bytes()
    if (
        sha256_bytes(policy_bytes) != ADMISSION_POLICY_SHA256
        or sha256_bytes(bounds_bytes) != DEVELOPMENT_BOUNDS_SHA256
        or sha256_bytes(schema_bytes) != ADMISSION_SCHEMA_SHA256
        or sha256_bytes(tree_schema_bytes) != TREE_EVIDENCE_SCHEMA_SHA256
    ):
        raise ContractError("T1.1 admission contract artifact mismatch")
    policy = strict_json_bytes(policy_bytes)
    bounds = strict_json_bytes(bounds_bytes)["admission"]
    require_exact_keys(
        policy,
        {"schema", "semantic_version", "scope", "allowed_spdx_licenses", "excluded_repository_patterns", "qualification_only_exclusion", "notice_candidate_rules", "license_label_rule", "decision_rule", "failure_rule"},
    )
    if (
        policy["schema"] != "templarity.template-source-admission-policy.v1"
        or type(policy["semantic_version"]) is not int
        or policy["semantic_version"] != 1
    ):
        raise ContractError("admission policy identity mismatch")
    return policy, bounds


def require_text(value: Any, bounds: dict[str, int]) -> str:
    if not isinstance(value, str) or not value or "\x00" in value or len(value.encode("utf-8")) > bounds["text_field_utf8_bytes"]:
        raise ContractError("required text invalid")
    return value


def require_sha256(value: Any) -> str:
    if not isinstance(value, str) or SHA256_PATTERN.fullmatch(value) is None:
        raise ContractError("SHA-256 identity malformed")
    return value


def verify_file_identity(root: Path, relative: Any, count: Any, identity: Any, maximum: int, *, utf8: bool) -> bytes:
    path = require_relative_file(root, relative)
    data = read_bounded_file(path, maximum)
    if utf8:
        strict_utf8(data)
    if not isinstance(count, int) or isinstance(count, bool) or count != len(data):
        raise ContractError("evidence byte count mismatch")
    if require_sha256(identity) != sha256_bytes(data):
        raise ContractError("evidence digest mismatch")
    return data


def identity_payload(record: dict[str, Any]) -> bytes:
    payload = {key: value for key, value in record.items() if key != "provenance_record_identity"}
    return canonical_json_bytes(payload, newline=False)


def verify_source(
    source: Any,
    evidence_root: Path,
    source_path: str,
    bounds: dict[str, int],
) -> None:
    if not isinstance(source, dict) or "storage_form" not in source:
        raise ContractError("source storage form missing")
    if source["storage_form"] == "standalone_utf8":
        value = require_exact_keys(
            source,
            {"storage_form", "decoding", "decoded_utf8_bytes", "sha256"},
        )
        if value["decoding"] != "strict_utf8_no_bom_no_normalization":
            raise ContractError("source storage or decoding rule unsupported")
        verify_file_identity(
            evidence_root,
            source_path,
            value["decoded_utf8_bytes"],
            value["sha256"],
            bounds["evidence_file_bytes"],
            utf8=True,
        )
        return
    if source["storage_form"] == "json_string_member":
        value = require_exact_keys(
            source,
            {
                "storage_form", "container_decoding", "container_bytes",
                "container_sha256", "member_selector", "decoded_utf8_bytes",
                "sha256",
            },
        )
        if value["container_decoding"] != "strict_utf8_json_no_bom":
            raise ContractError("source storage or decoding rule unsupported")
        container = verify_file_identity(
            evidence_root,
            source_path,
            value["container_bytes"],
            value["container_sha256"],
            bounds["evidence_file_bytes"],
            utf8=True,
        )
        decoded = strict_json_bytes(
            container,
            maximum_depth=bounds["json_nesting"],
            maximum_nodes=bounds["json_nodes"],
            opaque_numbers=True,
        )
        if not isinstance(decoded, dict):
            raise ContractError("source JSON container must be an object")
        selector = require_exact_keys(value["member_selector"], {"kind", "name"})
        if selector["kind"] != "top_level_member":
            raise ContractError("JSON member selection rule unsupported")
        member_name = require_text(selector["name"], bounds)
        if member_name not in decoded:
            raise ContractError("selected JSON member missing")
        template = decoded[member_name]
        if not isinstance(template, str):
            raise ContractError("selected JSON member must be a string")
        if "\x00" in template:
            raise ContractError("selected JSON member contains NUL")
        template_bytes = template.encode("utf-8")
        if (
            not isinstance(value["decoded_utf8_bytes"], int)
            or isinstance(value["decoded_utf8_bytes"], bool)
            or value["decoded_utf8_bytes"] != len(template_bytes)
        ):
            raise ContractError("decoded template byte count mismatch")
        if require_sha256(value["sha256"]) != sha256_bytes(template_bytes):
            raise ContractError("decoded template digest mismatch")
        return
    raise ContractError("source storage or decoding rule unsupported")


def validate_record(record: Any, evidence_root: Path) -> bytes:
    policy, bounds = load_policy_and_bounds()
    required = {
        "schema", "semantic_version", "official_repository", "source", "license",
        "copyright_and_attribution", "notice", "access", "evidence_recording",
        "admission_decision", "reference_profile_identity", "serialization",
        "admission_contract_identity", "provenance_record_identity",
    }
    value = require_exact_keys(record, required)
    checked_json_shape(
        value,
        maximum_depth=bounds["json_nesting"],
        maximum_nodes=bounds["json_nodes"],
    )
    if (
        value["schema"] != "templarity.template-source-admission.v1"
        or type(value["semantic_version"]) is not int
        or value["semantic_version"] != 1
    ):
        raise ContractError("admission record version mismatch")
    repository = require_exact_keys(value["official_repository"], {"url", "revision_kind", "revision", "tree_identity", "source_path"})
    url = require_text(repository["url"], bounds)
    try:
        parsed = urlsplit(url)
    except ValueError as error:
        raise ContractError("official repository identity malformed") from error
    if parsed.scheme != "https" or not parsed.hostname or parsed.username or parsed.password or parsed.query or parsed.fragment or parsed.path in {"", "/"}:
        raise ContractError("official repository identity malformed")
    if any(re.search(pattern, url, flags=re.IGNORECASE) for pattern in policy["excluded_repository_patterns"]):
        raise ContractError("repository is policy-excluded")
    if repository["revision_kind"] != "git_commit" or not isinstance(repository["revision"], str) or GIT_PATTERN.fullmatch(repository["revision"]) is None:
        raise ContractError("immutable revision required")
    if not isinstance(repository["tree_identity"], str) or GIT_PATTERN.fullmatch(repository["tree_identity"]) is None:
        raise ContractError("immutable tree identity required")
    source_path = repository["source_path"]
    require_relative_file(evidence_root, source_path)

    verify_source(value["source"], evidence_root, source_path, bounds)

    license_record = require_exact_keys(value["license"], {"spdx_identifier", "evidence_path", "evidence_bytes", "evidence_sha256", "coverage_basis"})
    license_id = require_text(license_record["spdx_identifier"], bounds)
    if license_id not in policy["allowed_spdx_licenses"]:
        raise ContractError("license is outside the allowlist")
    verify_file_identity(evidence_root, license_record["evidence_path"], license_record["evidence_bytes"], license_record["evidence_sha256"], bounds["evidence_file_bytes"], utf8=True)
    coverage = require_text(license_record["coverage_basis"], bounds)
    if source_path not in coverage:
        raise ContractError("license coverage basis does not name the exact source path")

    attribution = require_exact_keys(value["copyright_and_attribution"], {"copyright_notices", "attribution_text", "attribution_decision"})
    notices = attribution["copyright_notices"]
    if not isinstance(notices, list) or not 1 <= len(notices) <= bounds["copyright_notices"]:
        raise ContractError("copyright notice decision missing")
    for notice_text in notices:
        require_text(notice_text, bounds)
    require_text(attribution["attribution_text"], bounds)
    if attribution["attribution_decision"] not in {"retain", "not_required_with_recorded_basis"}:
        raise ContractError("attribution decision missing")

    notice = value["notice"]
    if not isinstance(notice, dict) or "status" not in notice:
        raise ContractError("notice decision missing")
    if notice["status"] == "present":
        require_exact_keys(notice, {"status", "path", "bytes", "sha256", "handling"})
        verify_file_identity(evidence_root, notice["path"], notice["bytes"], notice["sha256"], bounds["evidence_file_bytes"], utf8=True)
        require_text(notice["handling"], bounds)
    elif notice["status"] == "authenticated_absence":
        require_exact_keys(notice, {"status", "tree_evidence_path", "tree_evidence_bytes", "tree_evidence_sha256", "notice_candidate_rule", "checked_notice_paths", "basis"})
        tree_data = verify_file_identity(evidence_root, notice["tree_evidence_path"], notice["tree_evidence_bytes"], notice["tree_evidence_sha256"], bounds["evidence_file_bytes"], utf8=True)
        tree = require_exact_keys(
            strict_json_bytes(
                tree_data,
                maximum_depth=bounds["json_nesting"],
                maximum_nodes=bounds["json_nodes"],
            ),
            {"schema", "repository_url", "revision", "tree_identity", "inventory_scope", "paths"},
        )
        if (
            tree["schema"] != "templarity.repository-tree-evidence.v1"
            or tree["repository_url"] != repository["url"]
            or tree["revision"] != repository["revision"]
            or tree["tree_identity"] != repository["tree_identity"]
        ):
            raise ContractError("notice absence tree evidence inconsistent")
        if tree["inventory_scope"] != "complete_recursive_tree":
            raise ContractError("notice absence inventory is not complete")
        candidate_rule = notice["notice_candidate_rule"]
        candidate_rules = policy["notice_candidate_rules"]
        if (
            not isinstance(candidate_rule, str)
            or not isinstance(candidate_rules, dict)
            or candidate_rule not in candidate_rules
        ):
            raise ContractError("notice candidate rule mismatch")
        checked = notice["checked_notice_paths"]
        if (
            not isinstance(checked, list)
            or any(not isinstance(item, str) for item in checked)
            or not 1 <= len(checked) <= bounds["checked_notice_paths"]
            or len(set(checked)) != len(checked)
        ):
            raise ContractError("checked notice path set invalid")
        tree_paths = tree["paths"]
        if (
            not isinstance(tree_paths, list)
            or any(not isinstance(item, str) for item in tree_paths)
            or not tree_paths
            or len(tree_paths) > bounds["json_nodes"]
            or len(set(tree_paths)) != len(tree_paths)
        ):
            raise ContractError("tree evidence path inventory invalid")
        for tree_path in tree_paths:
            require_relative_file(evidence_root, tree_path)
        for checked_path in checked:
            require_relative_file(evidence_root, checked_path)
            if checked_path in tree_paths:
                raise ContractError("explicit notice absence contradicts tree evidence")
        if checked != candidate_rules[candidate_rule]:
            raise ContractError("notice candidate rule mismatch")
        if source_path not in tree_paths or license_record["evidence_path"] not in tree_paths:
            raise ContractError("notice absence inventory omits required evidence path")
        require_text(notice["basis"], bounds)
    else:
        raise ContractError("notice decision invalid")

    access = require_exact_keys(value["access"], {"classification", "public", "gated"})
    if (
        access["classification"] != "public_ungated"
        or access["public"] is not True
        or access["gated"] is not False
    ):
        raise ContractError("source is not public and ungated")
    recording = require_exact_keys(value["evidence_recording"], {"recorded_by", "mechanical_scope"})
    if recording != {"recorded_by":"templarity-admission-tool-v1", "mechanical_scope":"local exact-byte, path, access, allowlist, and record-consistency checks only"}:
        raise ContractError("mechanical evidence scope mismatch")
    decision = require_exact_keys(value["admission_decision"], {"decision", "policy_judgment", "legal_judgment_source"})
    if decision["decision"] != "admitted":
        raise ContractError("source is not explicitly admitted")
    require_text(decision["policy_judgment"], bounds)
    if decision["legal_judgment_source"] != "explicit human record; never inferred by tooling from a repository label":
        raise ContractError("legal or policy judgment source missing")
    if value["reference_profile_identity"] != PROFILE_ID:
        raise ContractError("unsupported reference profile identity")
    if value["admission_contract_identity"] != ADMISSION_CONTRACT_IDENTITY:
        raise ContractError("admission contract identity mismatch")
    serialization = require_exact_keys(
        value["serialization"],
        {"canonicalization", "identity_payload", "final_newline"},
    )
    if (
        serialization["canonicalization"] != SERIALIZATION["canonicalization"]
        or serialization["identity_payload"] != SERIALIZATION["identity_payload"]
        or serialization["final_newline"] is not True
    ):
        raise ContractError("serialization contract mismatch")
    expected_identity = sha256_bytes(identity_payload(value))
    if require_sha256(value["provenance_record_identity"]) != expected_identity:
        raise ContractError("provenance record identity mismatch")
    canonical = canonical_json_bytes(value, newline=True)
    if len(canonical) > bounds["record_json_bytes"]:
        raise ContractError("canonical admission record byte limit exceeded")
    return canonical


def publish_record(
    record: Any,
    evidence_root: Path,
    output: Path,
    *,
    qualification_fail_after_bytes: int | None = None,
    qualification_fail_after_link: bool = False,
    qualification_output_device: int | None = None,
) -> bytes:
    canonical = validate_record(record, evidence_root)
    if output.exists():
        raise ContractError("publication target already exists")
    scratch_parent = (Path.home() / "tmp").resolve()
    scratch_parent.mkdir(parents=True, exist_ok=True)
    staging_root = require_scratch_root(
        Path(tempfile.mkdtemp(prefix="templarity-t1.1-publication-", dir=scratch_parent))
    )
    staging = staging_root / "admission-record.json"
    descriptor: int | None = None
    linked = False
    try:
        output_device = output.parent.stat().st_dev
        if qualification_output_device is not None:
            output_device = qualification_output_device
        if staging_root.stat().st_dev != output_device:
            raise ContractError("publication requires scratch and output on the same filesystem")
        descriptor = os.open(staging, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        offset = 0
        while offset < len(canonical):
            if qualification_fail_after_bytes is not None and offset >= qualification_fail_after_bytes:
                raise OSError("injected publication failure")
            limit = len(canonical)
            if qualification_fail_after_bytes is not None:
                limit = min(limit, qualification_fail_after_bytes)
            written = os.write(descriptor, canonical[offset:limit])
            if written <= 0:
                raise OSError("short publication write")
            offset += written
        os.fchmod(descriptor, 0o644)
        os.fsync(descriptor)
        os.close(descriptor)
        descriptor = None
        os.link(staging, output)
        linked = True
        if qualification_fail_after_link:
            raise OSError("injected post-link publication failure")
        directory = os.open(output.parent, os.O_RDONLY | os.O_DIRECTORY)
        try:
            os.fsync(directory)
        finally:
            os.close(directory)
        return canonical
    except ContractError:
        raise
    except OSError as error:
        if descriptor is not None:
            os.close(descriptor)
        if linked:
            safe_unlink(output)
        raise ContractError("admission publication failed atomically") from error
    finally:
        safe_unlink(staging)
        try:
            staging_root.rmdir()
        except FileNotFoundError:
            pass
        except OSError as error:
            raise ContractError("publication scratch cleanup failed") from error


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--record", required=True, type=Path)
    parser.add_argument("--evidence-root", required=True, type=Path)
    parser.add_argument("--publish", type=Path)
    args = parser.parse_args()
    sys.dont_write_bytecode = True
    try:
        bounds = load_policy_and_bounds()[1]
        record = strict_json_bytes(
            read_bounded_file(args.record, bounds["record_json_bytes"]),
            maximum_depth=bounds["json_nesting"],
            maximum_nodes=bounds["json_nodes"],
        )
        if args.publish is None:
            canonical = validate_record(record, args.evidence_root)
        else:
            canonical = publish_record(record, args.evidence_root, args.publish)
        sys.stdout.write(f"PASS: {record['provenance_record_identity']} {len(canonical)} bytes\n")
    except ContractError as error:
        sys.stderr.write(f"ERROR: {error}\n")
        raise SystemExit(2) from None


if __name__ == "__main__":
    main()
