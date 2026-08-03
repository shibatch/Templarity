"""Build the T1.4 report from exactly four normalized positive observations."""

from __future__ import annotations

import argparse
import hashlib
import os
from pathlib import Path
import shutil
import sys
import tempfile
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools" / "t1_4"))
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools" / "t1_1"))

from common import ContractError, canonical_json_bytes, install_network_guard, sha256_bytes, strict_json_bytes  # type: ignore[import-not-found]
import publish_registry_candidate as publisher  # type: ignore[import-not-found]


ROOT = Path(__file__).resolve().parents[2]
CONFIGURATIONS = (("A", "1"), ("A", "987654"), ("B", "1"), ("B", "987654"))
OBSERVATION_PATHS = {
    ("A", "1"): "qualification/t1.4/observations/environment-a-seed-1.json",
    ("A", "987654"): "qualification/t1.4/observations/environment-a-seed-987654.json",
    ("B", "1"): "qualification/t1.4/observations/environment-b-seed-1.json",
    ("B", "987654"): "qualification/t1.4/observations/environment-b-seed-987654.json",
}


def _identity(value: dict[str, Any], field: str) -> str:
    payload = {key: item for key, item in value.items() if key != field}
    observed = sha256_bytes(canonical_json_bytes(payload, newline=False))
    if value.get(field) != observed:
        raise ContractError("observation identity mismatch")
    return observed


def make_report(inputs: list[tuple[Path, bytes]], bounds: dict[str, Any]) -> dict[str, Any]:
    if len(inputs) != 4:
        raise ContractError("exactly four observations are required")
    observations: dict[tuple[str, str], tuple[dict[str, Any], Path, bytes]] = {}
    common: dict[str, Any] | None = None
    artifact_baseline: list[dict[str, Any]] | None = None
    for path, data in inputs:
        publisher.require_maximum(len(data), bounds["observation_json_bytes"], "observation JSON byte limit exceeded")
        value = strict_json_bytes(data, maximum_depth=bounds["json_depth"], maximum_nodes=bounds["json_nodes"])
        if value.get("schema") != "templarity.t1.4-observation.v1" or value.get("result") != "pass":
            raise ContractError("failed or unknown observation")
        key = (value.get("environment_slot"), value.get("python_hash_seed"))
        if key not in CONFIGURATIONS:
            raise ContractError("unknown observation configuration")
        if key in observations:
            raise ContractError("duplicate observation configuration")
        _identity(value, "observation_identity")
        selected = {
            name: value[name]
            for name in (
                "compatibility_profile", "profile_identity", "environment_lock_identity",
                "t1_4_contract_identity", "publisher_tool_identity", "authenticated_t1_3_inputs",
            )
        }
        if common is None:
            common = selected
            artifact_baseline = value["artifacts"]
        elif selected != common:
            raise ContractError("mixed contract or input identity")
        if value["artifacts"] != artifact_baseline:
            raise ContractError("generated artifact disagreement")
        if value.get("execution") != {
            "offline": True, "network_rejected": True,
            "serialization": "canonical_utf8_sorted_keys_minimal_separators_literal_unicode_one_final_newline",
            "publication": "complete_directory_atomic_no_replace",
        }:
            raise ContractError("observation execution contract mismatch")
        observations[key] = (value, path, data)
    if tuple(sorted(observations, key=CONFIGURATIONS.index)) != CONFIGURATIONS:
        raise ContractError("required observation configuration missing")
    assert common is not None and artifact_baseline is not None
    references = []
    for key in CONFIGURATIONS:
        value, _path, data = observations[key]
        references.append({
            "environment_slot": key[0], "python_hash_seed": key[1], "path": OBSERVATION_PATHS[key],
            "bytes": len(data), "sha256": hashlib.sha256(data).hexdigest(),
            "observation_identity": value["observation_identity"],
        })
    report = {
        "schema": "templarity.t1.4-reproducibility-report.v1", "semantic_version": 1,
        "scope": "offline reproducibility evidence for the development-only T1.4 registry-candidate package",
        **common,
        "required_configurations": [{"environment_slot": slot, "python_hash_seed": seed} for slot, seed in CONFIGURATIONS],
        "observations": references, "artifacts": artifact_baseline, "byte_identical": True,
        "determinism": {
            "serialization": "canonical UTF-8 JSON, sorted keys, minimal separators, literal Unicode, exactly one final newline",
            "publication": "complete directory, atomic no-replace",
            "execution": "offline with Python socket audit rejection",
        },
        "limitation": "This proves reproducible evidence publication only; it does not establish native formatting, native/Python parity, final token-ID parity, runtime lookup safety, support, or dispatch conformance.",
        "report_identity": "sha256:" + "0" * 64,
    }
    report["report_identity"] = sha256_bytes(canonical_json_bytes({key: item for key, item in report.items() if key != "report_identity"}, newline=False))
    publisher.checked_json_shape(report, maximum_depth=bounds["json_depth"], maximum_nodes=bounds["json_nodes"])
    publisher._require_all_strings(report, bounds["string_utf8_bytes"])
    encoded = canonical_json_bytes(report, newline=True)
    publisher.require_maximum(len(encoded), bounds["reproducibility_report_json_bytes"], "reproducibility report JSON byte limit exceeded")
    return report


def publish_report(report: dict[str, Any], output: Path) -> None:
    allowed = (Path.home() / "tmp").resolve()
    destination = output.resolve(strict=False)
    if destination == allowed or not destination.is_relative_to(allowed):
        raise ContractError("report destination must be below ~/tmp")
    if output.exists():
        raise ContractError("reproducibility report already exists")
    output.parent.mkdir(parents=True, exist_ok=True)
    work = Path(tempfile.mkdtemp(prefix="templarity-t1.4-report-", dir=allowed))
    staged = work / "report.json"
    try:
        staged.write_bytes(canonical_json_bytes(report, newline=True))
        staged.chmod(0o644)
        try:
            os.link(staged, output)
        except FileExistsError as error:
            raise ContractError("reproducibility report already exists") from error
        except OSError as error:
            raise ContractError("atomic no-replace report publication failed") from error
    finally:
        shutil.rmtree(work)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--observation", type=Path, action="append", required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    sys.dont_write_bytecode = True
    publisher.require_environment()
    install_network_guard()
    reader = publisher.InvocationReader(ROOT)
    _manifest, artifacts, _identity_value, _tool = publisher.authenticate_contract(ROOT, reader)
    bounds = strict_json_bytes(artifacts["contracts/t1.4/bounds.json"])
    inputs = []
    seen: set[Path] = set()
    for path in args.observation:
        resolved = path.resolve(strict=True)
        if resolved in seen or not resolved.is_file():
            raise ContractError("duplicate or invalid observation path")
        seen.add(resolved)
        inputs.append((path, path.read_bytes()))
    try:
        publish_report(make_report(inputs, bounds), args.output)
        print("PASS: four observations agree byte for byte")
    except ContractError as error:
        print(f"ERROR: {error}", file=sys.stderr)
        raise SystemExit(2) from None


if __name__ == "__main__":
    main()
