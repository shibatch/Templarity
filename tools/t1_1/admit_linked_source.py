#!/usr/bin/env python3
"""Validate the linked Apache-2.0 source-admission successor offline."""

from __future__ import annotations

import argparse
from pathlib import Path
import re
import sys
from urllib.parse import urlsplit

import admit_source as v2
from common import (
    ROOT,
    ContractError,
    canonical_json_bytes,
    checked_json_shape,
    read_bounded_file,
    require_exact_keys,
    require_relative_file,
    sha256_bytes,
    strict_json_bytes,
)


POLICY_PATH = ROOT / "contracts/linked-apache-v3/policy.json"
SCHEMA_PATH = ROOT / "schemas/templarity.template-source-admission.v3.schema.json"
CONTRACT_IDENTITY = "sha256:7a404f57ce4ee6300c5e6f9d456418fc986eacf85a55e405c7b891a165775f14"
EVIDENCE_KIND = "immutable_official_model_card_linked_apache_text"
RECORDING = {
    "recorded_by": "templarity-admission-tool-v3",
    "mechanical_scope": "local exact-byte, path, parser, access, linked-license, allowlist, authority-record, human-decision, and record-consistency checks only",
}


def require(condition, message):
    if not condition:
        raise ContractError(message)


def load_contract():
    policy_bytes = POLICY_PATH.read_bytes()
    require(sha256_bytes(policy_bytes) == CONTRACT_IDENTITY, "linked-license policy identity mismatch")
    policy = strict_json_bytes(policy_bytes)
    require(policy["schema"] == "templarity.linked-apache-admission-policy.v3" and
            policy["predecessor_contract_identity"] == v2.ADMISSION_CONTRACT_IDENTITY,
            "linked-license predecessor binding mismatch")
    schema_bytes = SCHEMA_PATH.read_bytes()
    require(sha256_bytes(schema_bytes) == policy["record_schema_sha256"],
            "linked-license record schema mismatch")
    return policy, strict_json_bytes(schema_bytes)


def validate_repository(record, root, policy, bounds):
    repo = require_exact_keys(record["official_repository"],
                              {"url", "revision_kind", "revision", "tree_identity", "source_path"})
    url = v2.require_text(repo["url"], bounds)
    try:
        parsed = urlsplit(url)
    except ValueError as exc:
        raise ContractError("official repository identity malformed") from exc
    require(parsed.scheme == "https" and parsed.hostname and not parsed.username and
            not parsed.password and not parsed.query and not parsed.fragment and
            parsed.path not in {"", "/"}, "official repository identity malformed")
    require(not any(re.search(pattern, url, flags=re.IGNORECASE)
                    for pattern in policy["excluded_repository_patterns"]),
            "repository is policy-excluded")
    require(repo["revision_kind"] == "git_commit" and
            all(isinstance(repo[key], str) and v2.GIT_PATTERN.fullmatch(repo[key])
                for key in ("revision", "tree_identity")), "immutable revision and tree required")
    require_relative_file(root, repo["source_path"])
    authority = require_exact_keys(record["repository_authority"],
                                   {"classification", "repository_url", "revision", "reviewed_by", "decision_basis"})
    require(authority["classification"] == policy["model_card_required_authority"] and
            (authority["repository_url"], authority["revision"]) == (url, repo["revision"]),
            "linked license requires matching official publisher authority")
    for key in ("reviewed_by", "decision_basis"):
        v2.require_text(authority[key], bounds)
    access = require_exact_keys(record["access"], {"classification", "public", "gated"})
    require(access["classification"] == "public_ungated" and access["public"] is True and
            access["gated"] is False, "source is not public and ungated")
    v2.verify_source(record["source"], root, repo["source_path"], bounds)
    paths = v2.validate_repository_tree(record["repository_tree"], repo, root, bounds)
    return repo, paths


def validate_license(license_record, repo, paths, root, policy, linked_policy, bounds):
    keys = {"evidence_kind", "spdx_identifier", "model_card_path", "model_card_bytes",
            "model_card_sha256", "repository_url", "revision", "tree_identity",
            "declared_license", "coverage_basis", "linked_text"}
    license_record = require_exact_keys(license_record, keys)
    require(license_record["evidence_kind"] == EVIDENCE_KIND and
            license_record["spdx_identifier"] == "Apache-2.0" and
            license_record["declared_license"] == "apache-2.0",
            "linked text must be declared Apache-2.0")
    require(license_record["repository_url"] == repo["url"] and
            all(license_record[name] == repo[name] for name in ("revision", "tree_identity")),
            "model-card repository identity inconsistent")
    card_path = license_record["model_card_path"]
    require(card_path == policy["model_card_path"] and card_path in paths, "model-card path mismatch")
    require(not (set(paths) & set(policy["root_license_candidates"])),
            "root license candidate forbids model-card route")
    require(repo["source_path"] in v2.require_text(license_record["coverage_basis"], bounds),
            "license coverage basis does not name the exact source path")

    card = v2.verify_file_identity(root, card_path, license_record["model_card_bytes"],
                                   license_record["model_card_sha256"], bounds["model_card_utf8_bytes"], utf8=True)
    metadata = v2.parse_model_card(card, bounds)
    require(metadata.get("license") == "apache-2.0" and "license_name" not in metadata,
            "model-card Apache-2.0 declaration missing or conflicting")
    link = require_exact_keys(license_record["linked_text"],
                              {"declared_url", "resolved_url", "snapshot_url", "snapshot_path",
                               "snapshot_bytes", "snapshot_sha256"})
    url = v2.require_text(link["declared_url"], bounds)
    require(metadata.get("license_link") == url, "recorded link differs from immutable model card")
    target = linked_policy["links"].get(url)
    require(target is not None, "license link has no reviewed Apache-2.0 snapshot")
    require(all(link[key] == target[key] for key in
                ("resolved_url", "snapshot_url", "snapshot_bytes", "snapshot_sha256")),
            "license link evidence differs from reviewed snapshot")
    v2.verify_file_identity(root, link["snapshot_path"], link["snapshot_bytes"],
                            link["snapshot_sha256"], 65536, utf8=True)


def validate_review(record, paths, root, policy, bounds):
    review = require_exact_keys(record["license_review"],
                                {"exact_file_coverage_decision", "conflicting_terms_decision",
                                 "per_file_terms_decision", "reviewed_by", "basis"})
    require(review["exact_file_coverage_decision"] == "approved" and
            review["conflicting_terms_decision"] == "reviewed_no_conflict" and
            review["per_file_terms_decision"] == "reviewed_no_conflict",
            "exact-file human license review not complete")
    for key in ("reviewed_by", "basis"):
        v2.require_text(review[key], bounds)
    attribution = require_exact_keys(record["copyright_and_attribution"],
                                     {"copyright_notices", "attribution_text", "attribution_decision"})
    notices = attribution["copyright_notices"]
    require(isinstance(notices, list) and 1 <= len(notices) <= bounds["copyright_notices"] and
            attribution["attribution_decision"] in ("retain", "not_required_with_recorded_basis"),
            "attribution or copyright decision missing")
    for value in [*notices, attribution["attribution_text"]]:
        v2.require_text(value, bounds)

    notice = record["notice"]
    require(isinstance(notice, dict), "notice decision missing")
    if notice.get("status") == "present":
        require_exact_keys(notice, {"status", "path", "bytes", "sha256", "handling"})
        v2.verify_file_identity(root, notice["path"], notice["bytes"], notice["sha256"],
                                bounds["evidence_file_bytes"], utf8=True)
        require(notice["path"] in paths, "repository tree omits NOTICE evidence")
        v2.require_text(notice["handling"], bounds)
    else:
        require_exact_keys(notice, {"status", "notice_candidate_rule", "checked_notice_paths", "basis"})
        rule = notice["notice_candidate_rule"]
        require(isinstance(rule, str) and rule in policy["notice_candidate_rules"] and
                notice["status"] == "authenticated_absence", "notice decision invalid")
        checked = policy["notice_candidate_rules"][rule]
        require(notice["checked_notice_paths"] == checked and not (set(checked) & set(paths)),
                "notice absence does not match complete tree")
        v2.require_text(notice["basis"], bounds)
    decision = require_exact_keys(record["admission_decision"],
                                  {"decision", "policy_judgment", "legal_judgment_source"})
    require(decision["decision"] == "admitted" and
            decision["legal_judgment_source"] == "explicit human record; never inferred mechanically from repository metadata",
            "source is not explicitly admitted")
    v2.require_text(decision["policy_judgment"], bounds)


def validate_record(record, evidence_root):
    v2.ensure_network_guard()
    linked_policy, schema = load_contract()
    policy, bounds = v2.load_policy_and_bounds()
    require_exact_keys(record, set(schema["required"]))
    checked_json_shape(record, maximum_depth=bounds["json_nesting"], maximum_nodes=bounds["json_nodes"])
    v2.require_record_version(record, 3)
    require(record["evidence_recording"] == RECORDING and
            record["reference_profile_identity"] == v2.PROFILE_ID and
            record["admission_contract_identity"] == CONTRACT_IDENTITY and
            record["redistribution_obligations_identity"] == v2.REDISTRIBUTION_SHA256 and
            record["serialization"] == v2.SERIALIZATION, "linked admission contract binding mismatch")
    require(record["provenance_record_identity"] == sha256_bytes(v2.identity_payload(record)),
            "provenance record identity mismatch")
    canonical = canonical_json_bytes(record, newline=True)
    require(len(canonical) <= bounds["record_json_bytes"], "canonical admission record byte limit exceeded")
    repo, paths = validate_repository(record, evidence_root, policy, bounds)
    validate_license(record["license"], repo, paths, evidence_root, policy, linked_policy, bounds)
    validate_review(record, paths, evidence_root, policy, bounds)
    return canonical


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--record", type=Path, required=True)
    parser.add_argument("--evidence-root", type=Path, required=True)
    args = parser.parse_args()
    sys.dont_write_bytecode = True
    try:
        data = read_bounded_file(args.record, 65536)
        record = strict_json_bytes(data)
        canonical = validate_record(record, args.evidence_root)
        require(data == canonical, "linked admission record is not canonical")
        print(f"PASS: {record['provenance_record_identity']} {len(canonical)} bytes")
    except ContractError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        raise SystemExit(2) from None


if __name__ == "__main__":
    main()
