#!/usr/bin/env python3
"""Compare independent T4.5.1 side observations and publish a bounded report."""

from __future__ import annotations

import argparse
import os
from pathlib import Path
import stat
import sys
import tempfile
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools/t4_5_1"))

from common import (  # noqa: E402
    InvestigationError,
    canonical_json_bytes,
    load_json,
    sha256_bytes,
)


def outcome_identity(value: dict[str, Any]) -> str:
    return sha256_bytes(canonical_json_bytes(value, newline=False))


def expected_ids(inventory: dict[str, Any], side: str) -> list[str]:
    retained = ["retained-t1.2/" + item["id"] for item in load_json(
        ROOT / "contracts/t1.2/capture-plan.json", maximum_bytes=524_288
    )["cases"]]
    additional = [
        item["id"] for item in inventory["cases"]
        if item["execution"] in {"both", side}
    ]
    return retained + additional


def compare(
    reference: dict[str, Any], candidate: dict[str, Any], inventory: dict[str, Any]
) -> dict[str, Any]:
    if reference.get("side") != "reference" or candidate.get("side") != "candidate":
        raise InvestigationError("side observation role mismatch")
    if reference.get("environment_identity") != \
            "sha256:676956624f9b84319598a57c76b47deafde42188c8105bf5c38305ec9d13ef49":
        raise InvestigationError("reference environment identity mismatch")
    expected_candidate = load_json(
        ROOT / "qualification/t4.5.1/candidate-environment.json", maximum_bytes=131_072
    )["environment_identity"]
    if candidate.get("environment_identity") != expected_candidate:
        raise InvestigationError("candidate environment identity mismatch")
    reference_items = reference.get("observations")
    candidate_items = candidate.get("observations")
    if type(reference_items) is not list or type(candidate_items) is not list:
        raise InvestigationError("side observation inventory missing")
    reference_by_id = {item["id"]: item for item in reference_items}
    candidate_by_id = {item["id"]: item for item in candidate_items}
    if len(reference_by_id) != len(reference_items) or len(candidate_by_id) != len(candidate_items):
        raise InvestigationError("duplicate side observation")
    if list(reference_by_id) != expected_ids(inventory, "reference"):
        raise InvestigationError("reference observation order/inventory mismatch")
    if list(candidate_by_id) != expected_ids(inventory, "candidate"):
        raise InvestigationError("candidate observation order/inventory mismatch")

    expected_by_id = {
        "retained-t1.2/" + name: value
        for name, value in reference["retained_t1_2_expected"].items()
    }
    summaries = []
    parity = 0
    candidate_only = 0
    success = 0
    error = 0
    categories: dict[str, int] = {}
    for item in reference_items:
        identifier = item["id"]
        other = candidate_by_id.get(identifier)
        if other is None:
            raise InvestigationError(f"candidate omitted parity case: {identifier}")
        if item["category"] != other["category"] or item["outcome"] != other["outcome"]:
            raise InvestigationError(f"reference/candidate mismatch: {identifier}")
        outcome = item["outcome"]
        if identifier in expected_by_id:
            expected = expected_by_id[identifier]
            if outcome["kind"] != expected["kind"]:
                raise InvestigationError(f"retained outcome kind mismatch: {identifier}")
            if outcome["kind"] == "success":
                if outcome["observation"]["rendered_utf8"] != expected["result"]["rendered_utf8"]:
                    raise InvestigationError(f"retained rendered bytes mismatch: {identifier}")
            elif outcome["error"] != {
                "exception_type": expected["error"]["exception_type"],
                "message": expected["error"]["message"],
            }:
                raise InvestigationError(f"retained exception mismatch: {identifier}")
        identity = outcome_identity(outcome)
        summaries.append({
            "id": identifier,
            "category": item["category"],
            "reference_outcome_identity": identity,
            "candidate_outcome_identity": identity,
            "equal": True,
        })
        parity += 1
        categories[item["category"]] = categories.get(item["category"], 0) + 1
        success += outcome["kind"] == "success"
        error += outcome["kind"] == "error"

    inventory_by_id = {item["id"]: item for item in inventory["cases"]}
    for item in candidate_items:
        identifier = item["id"]
        if identifier in reference_by_id:
            continue
        declared = inventory_by_id[identifier]
        expected_kind = "error" if declared["expected_relation"].endswith("_error") else "success"
        if item["outcome"]["kind"] != expected_kind:
            raise InvestigationError(f"candidate-only outcome mismatch: {identifier}")
        summaries.append({
            "id": identifier,
            "category": item["category"],
            "reference_outcome_identity": None,
            "candidate_outcome_identity": outcome_identity(item["outcome"]),
            "equal": None,
        })
        candidate_only += 1
        categories[item["category"]] = categories.get(item["category"], 0) + 1
        success += item["outcome"]["kind"] == "success"
        error += item["outcome"]["kind"] == "error"

    reference_environment = dict(reference["environment"])
    candidate_environment = dict(candidate["environment"])
    reference_extensions = reference_environment.pop("extensions")
    candidate_extensions = candidate_environment.pop("extensions")
    if reference_environment != candidate_environment:
        raise InvestigationError("unclassified ordinary-environment delta")
    if reference_extensions != ["AssistantTracker", "LoopControlExtension"] or \
            candidate_extensions != ["GenerationTracker", "LoopControlExtension"]:
        raise InvestigationError("generation-extension inventory mismatch")

    unresolved = [
        item["id"] for item in inventory["cases"]
        if item["category"] == "unresolved_public_contract"
    ]
    report: dict[str, Any] = {
        "schema": "templarity.t4.5.1-comparison-report.v1",
        "reference_profile": "hf-transformers-b3a36037-cpython314-jinja316-v1",
        "reference_environment_identity": reference["environment_identity"],
        "candidate_environment_identity": candidate["environment_identity"],
        "transformers_installed_or_importable_in_candidate": False,
        "counts": {
            "retained_t1_2": 27,
            "parity_total": parity,
            "added_parity": parity - 27,
            "candidate_only": candidate_only,
            "success_observations": success,
            "error_observations": error,
            "categories": dict(sorted(categories.items())),
        },
        "ordinary_environment_equal": True,
        "classified_environment_difference": {
            "reference_extension": "AssistantTracker",
            "candidate_extension": "GenerationTracker",
            "semantic_result": "exactly equal in every exercised generation case",
        },
        "case_results_identity": sha256_bytes(
            canonical_json_bytes(summaries, newline=False)
        ),
        "reference_side_observation_identity": sha256_bytes(
            canonical_json_bytes(reference, newline=False)
        ),
        "candidate_side_observation_identity": sha256_bytes(
            canonical_json_bytes(candidate, newline=False)
        ),
        "mismatches": [],
        "unresolved_public_contract_choices": unresolved,
        "conclusion": {
            "required_semantic_gap": False,
            "transformers_required_in_production_fallback": False,
            "thin_templarity_environment_feasible": True,
        },
        "report_identity": "",
    }
    payload = {key: value for key, value in report.items() if key != "report_identity"}
    report["report_identity"] = sha256_bytes(canonical_json_bytes(payload, newline=False))
    return report


def publish(path: Path, data: bytes) -> None:
    scratch_root = (Path.home() / "tmp").resolve()
    path = path.resolve()
    if not path.is_relative_to(scratch_root):
        raise InvestigationError("comparison output must be below ~/tmp")
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        raise InvestigationError("comparison output already exists")
    descriptor, temporary = tempfile.mkstemp(prefix=".templarity-t4.5.1-", dir=path.parent)
    temporary_path = Path(temporary)
    try:
        with os.fdopen(descriptor, "wb") as stream:
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
        temporary_path.chmod(stat.S_IRUSR | stat.S_IWUSR | stat.S_IRGRP | stat.S_IROTH)
        try:
            os.link(temporary_path, path)
        except FileExistsError as error:
            raise InvestigationError("comparison output already exists") from error
    finally:
        temporary_path.unlink(missing_ok=True)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--reference", required=True, type=Path)
    parser.add_argument("--candidate", required=True, type=Path)
    parser.add_argument("--cases", required=True, type=Path)
    parser.add_argument("--output", type=Path)
    arguments = parser.parse_args()
    bounds = load_json(ROOT / "contracts/t4.5.1/bounds.json", maximum_bytes=65_536)
    reference = load_json(arguments.reference, maximum_bytes=bounds["side_observation_json_bytes"])
    candidate = load_json(arguments.candidate, maximum_bytes=bounds["side_observation_json_bytes"])
    inventory = load_json(arguments.cases, maximum_bytes=bounds["case_inventory_json_bytes"])
    report = compare(reference, candidate, inventory)
    output = canonical_json_bytes(report)
    if len(output) > bounds["comparison_report_json_bytes"]:
        raise InvestigationError("comparison-report bound exceeded")
    if arguments.output is None:
        sys.stdout.buffer.write(output)
    else:
        publish(arguments.output, output)
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except InvestigationError as error:
        print(f"FAIL: {error}", file=sys.stderr)
        raise SystemExit(1) from None
