#!/usr/bin/env python3
"""Complete local qualification for the T4.5.1 compatibility investigation."""

from __future__ import annotations

import argparse
import ast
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
TMP_ROOT = Path.home() / "tmp"
CASES = ROOT / "fixtures/t4.5.1/cases.json"
EXPECTED = ROOT / "qualification/t4.5.1/expected-comparison.json"
EVIDENCE_MANIFEST = ROOT / "qualification/t4.5.1/evidence-manifest.json"


class Failure(Exception):
    pass


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def strict_json(data: bytes) -> Any:
    if data.startswith(b"\xef\xbb\xbf"):
        raise Failure("BOM rejected")
    try:
        text = data.decode("utf-8", "strict")
    except UnicodeDecodeError as error:
        raise Failure("invalid UTF-8") from error
    if any(0xD800 <= ord(character) <= 0xDFFF for character in text):
        raise Failure("surrogate rejected")

    def pairs(items: list[tuple[str, Any]]) -> dict[str, Any]:
        result: dict[str, Any] = {}
        for name, value in items:
            if name in result:
                raise Failure("duplicate JSON member")
            result[name] = value
        return result

    try:
        return json.loads(
            text,
            object_pairs_hook=pairs,
            parse_constant=lambda _token: (_ for _ in ()).throw(Failure("non-finite number")),
        )
    except json.JSONDecodeError as error:
        raise Failure("malformed JSON") from error


def retained_bytes(relative: str, overrides: dict[str, bytes]) -> bytes:
    if relative.startswith("/") or ".." in Path(relative).parts:
        raise Failure("non-canonical retained-input path")
    try:
        if relative in overrides:
            return overrides[relative]
        return (ROOT / relative).read_bytes()
    except OSError as error:
        raise Failure(f"missing retained input: {relative}") from error


def verify_declared_artifacts(
    manifest: dict[str, Any], overrides: dict[str, bytes]
) -> set[str]:
    artifacts = manifest.get("artifacts")
    if not isinstance(artifacts, list) or not artifacts:
        raise Failure("retained manifest has no artifacts")
    seen: set[str] = set()
    for artifact in artifacts:
        if not isinstance(artifact, dict):
            raise Failure("invalid retained-manifest artifact")
        relative = artifact.get("path")
        if not isinstance(relative, str) or relative in seen:
            raise Failure("invalid or duplicate retained-manifest path")
        data = retained_bytes(relative, overrides)
        if len(data) != artifact.get("bytes") or sha256(data) != artifact.get("sha256"):
            raise Failure(f"retained artifact mismatch: {relative}")
        seen.add(relative)
    return seen


def verify_retained_inputs(
    manifest: dict[str, Any], overrides: dict[str, bytes] | None = None
) -> None:
    replacements = {} if overrides is None else overrides
    roots = manifest.get("retained_roots")
    if (
        not isinstance(roots, list)
        or any(not isinstance(item, dict) for item in roots)
        or [item.get("name") for item in roots]
        != ["reference-profile", "t1.2-qualification-evidence"]
    ):
        raise Failure("unexpected retained-input roots")
    root_by_name: dict[str, dict[str, Any]] = {}
    for root in roots:
        if not isinstance(root, dict) or set(root) != {"name", "path", "bytes", "sha256"}:
            raise Failure("invalid retained-input root")
        data = retained_bytes(root["path"], replacements)
        if len(data) != root["bytes"] or sha256(data) != root["sha256"]:
            raise Failure(f"retained root mismatch: {root['name']}")
        root_by_name[root["name"]] = root
    if {
        name: item["path"] for name, item in root_by_name.items()
    } != {
        "reference-profile": (
            "profiles/hf-transformers-b3a36037-cpython314-jinja316-v1/profile.json"
        ),
        "t1.2-qualification-evidence": "qualification/t1.2/evidence-manifest.json",
    }:
        raise Failure("retained-input root path mismatch")

    profile = strict_json(retained_bytes(root_by_name["reference-profile"]["path"], replacements))
    if profile.get("profile_id") != "hf-transformers-b3a36037-cpython314-jinja316-v1":
        raise Failure("retained reference profile mismatch")
    declared_profile_evidence = profile.get("evidence", {}).get(
        "qualification_evidence_manifest"
    )
    expected_profile_manifest = (
        "qualification/hf-transformers-b3a36037-cpython314-jinja316-v1/"
        "evidence-manifest.json"
    )
    if not isinstance(declared_profile_evidence, dict):
        raise Failure("reference profile omitted its evidence manifest")
    if declared_profile_evidence.get("path") != (
        "../../qualification/hf-transformers-b3a36037-cpython314-jinja316-v1/"
        "evidence-manifest.json"
    ):
        raise Failure("reference profile evidence-manifest path mismatch")
    profile_manifest_data = retained_bytes(expected_profile_manifest, replacements)
    if (
        declared_profile_evidence.get("bytes") != len(profile_manifest_data)
        or declared_profile_evidence.get("sha256") != sha256(profile_manifest_data)
    ):
        raise Failure("reference profile/evidence-manifest correlation mismatch")
    profile_manifest = strict_json(profile_manifest_data)
    profile_paths = verify_declared_artifacts(profile_manifest, replacements)
    if profile_paths != {
        "qualification/hf-transformers-b3a36037-cpython314-jinja316-v1/probe.py",
        "qualification/hf-transformers-b3a36037-cpython314-jinja316-v1/expected-output.json",
        "qualification/hf-transformers-b3a36037-cpython314-jinja316-v1/verify_probe.py",
    }:
        raise Failure("reference-profile evidence inventory mismatch")

    t1_evidence_data = retained_bytes(
        root_by_name["t1.2-qualification-evidence"]["path"], replacements
    )
    t1_evidence = strict_json(t1_evidence_data)
    t1_evidence_paths = verify_declared_artifacts(t1_evidence, replacements)
    if not {
        "contracts/t1.2/contract-manifest.json",
        "fixtures/t1.2/fixture-manifest.json",
    } <= t1_evidence_paths:
        raise Failure("T1.2 evidence omitted contract or fixture manifest")

    contract = strict_json(retained_bytes("contracts/t1.2/contract-manifest.json", replacements))
    contract_paths = verify_declared_artifacts(contract, replacements)
    listing = "".join(
        f"{item['path']}\0{item['sha256']}\n" for item in contract["artifacts"]
    ).encode("utf-8")
    if contract.get("contract_identity") != "sha256:" + sha256(listing):
        raise Failure("T1.2 contract identity mismatch")
    if "contracts/t1.2/capture-plan.json" not in contract_paths:
        raise Failure("T1.2 contract omitted the capture plan")

    fixture = strict_json(retained_bytes("fixtures/t1.2/fixture-manifest.json", replacements))
    fixture_paths = verify_declared_artifacts(fixture, replacements)
    if "fixtures/t1.2/oracles/mistral-7b-instruct-v0.1.json" not in fixture_paths:
        raise Failure("T1.2 fixture manifest omitted the retained oracle")


def verify_evidence_manifest() -> dict[str, Any]:
    manifest = strict_json(EVIDENCE_MANIFEST.read_bytes())
    if (
        manifest.get("schema") != "templarity.t4.5.1.evidence-manifest.v1"
        or set(manifest) != {
            "schema", "identity_basis", "evidence_identity", "artifacts", "retained_roots"
        }
    ):
        raise Failure("unexpected T4.5.1 evidence-manifest schema")
    artifacts = manifest.get("artifacts")
    if not isinstance(artifacts, list) or not artifacts:
        raise Failure("empty T4.5.1 evidence manifest")
    lines: list[str] = []
    previous = ""
    for artifact in artifacts:
        if not isinstance(artifact, dict) or set(artifact) != {"path", "bytes", "sha256"}:
            raise Failure("invalid T4.5.1 evidence-manifest artifact")
        relative = artifact["path"]
        if (
            not isinstance(relative, str)
            or relative <= previous
            or relative.startswith("/")
            or ".." in Path(relative).parts
        ):
            raise Failure("non-canonical T4.5.1 evidence path")
        path = ROOT / relative
        data = path.read_bytes()
        digest = sha256(data)
        if len(data) != artifact["bytes"] or digest != artifact["sha256"]:
            raise Failure(f"T4.5.1 evidence mismatch: {relative}")
        lines.append(f"artifact\0{relative}\0{len(data)}\0{digest}\n")
        previous = relative
    for root in manifest["retained_roots"]:
        lines.append(
            f"retained\0{root['name']}\0{root['path']}\0{root['bytes']}\0{root['sha256']}\n"
        )
    identity = "sha256:" + sha256("".join(lines).encode("utf-8"))
    if identity != manifest.get("evidence_identity"):
        raise Failure("T4.5.1 aggregate evidence identity mismatch")
    verify_retained_inputs(manifest)
    return manifest


def environment(seed: str, locale: str, timezone: str, *, pythonpath: Path | None = None) -> dict[str, str]:
    value = {
        "PATH": "/usr/bin:/bin",
        "LC_ALL": locale,
        "TZ": timezone,
        "PYTHONHASHSEED": seed,
        "PYTHONDONTWRITEBYTECODE": "1",
        "PIP_NO_INDEX": "1",
        "PIP_DISABLE_PIP_VERSION_CHECK": "1",
    }
    if pythonpath is not None:
        value["PYTHONPATH"] = str(pythonpath)
    return value


def run(
    command: list[str],
    *,
    env: dict[str, str],
    success: bool = True,
) -> subprocess.CompletedProcess[bytes]:
    completed = subprocess.run(
        command,
        cwd=ROOT,
        env=env,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        timeout=240,
        check=False,
    )
    if success and completed.returncode != 0:
        raise Failure(
            f"command failed ({completed.returncode}): {' '.join(command)}\n"
            + completed.stderr.decode("utf-8", "replace")
        )
    if not success and completed.returncode == 0:
        raise Failure(f"negative command unexpectedly succeeded: {' '.join(command)}")
    return completed


def run_side(
    python: Path,
    side: str,
    *,
    seed: str,
    locale: str = "C",
    timezone: str = "UTC",
) -> bytes:
    return run(
        [
            str(python), "-I", str(ROOT / "tools/t4_5_1/run_side.py"),
            "--side", side, "--cases", str(CASES),
        ],
        env=environment(seed, locale, timezone),
    ).stdout


def compare(reference: bytes, candidate: bytes, work: Path) -> bytes:
    reference_path = work / "reference.json"
    candidate_path = work / "candidate.json"
    reference_path.write_bytes(reference)
    candidate_path.write_bytes(candidate)
    completed = run(
        [
            sys.executable, "-I", str(ROOT / "tools/t4_5_1/compare.py"),
            "--reference", str(reference_path), "--candidate", str(candidate_path),
            "--cases", str(CASES),
        ],
        env=environment("1", "C", "UTC"),
    )
    return completed.stdout


def verify_no_transformers_dependency(candidate_python: Path, work: Path) -> None:
    source = (ROOT / "tools/t4_5_1/candidate.py").read_text(encoding="utf-8")
    tree = ast.parse(source)
    imported = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            imported.update(alias.name.split(".")[0] for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            imported.add(node.module.split(".")[0])
        elif isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == "__import__":
            raise Failure("candidate contains dynamic import")
    if "transformers" in imported:
        raise Failure("candidate directly imports Transformers")

    observed = run(
        [
            str(candidate_python), "-I", "-c",
            "import importlib.metadata as m,importlib.util,json;"
            "print(json.dumps({'distributions':sorted((d.metadata['Name'],d.version) for d in m.distributions()),"
            "'transformers_spec':importlib.util.find_spec('transformers')}))",
        ],
        env=environment("1", "C", "UTC"),
    )
    value = strict_json(observed.stdout)
    if value != {
        "distributions": [["Jinja2", "3.1.6"], ["MarkupSafe", "3.0.3"]],
        "transformers_spec": None,
    }:
        raise Failure("candidate environment is not Jinja2/MarkupSafe-only")

    fake = work / "fake-import"
    (fake / "transformers").mkdir(parents=True)
    (fake / "transformers/__init__.py").write_text("__version__ = 'fake'\n", encoding="utf-8")
    injected = run(
        [
            str(candidate_python), str(ROOT / "tools/t4_5_1/run_side.py"),
            "--side", "candidate", "--cases", str(CASES),
        ],
        env=environment("1", "C", "UTC", pythonpath=fake),
        success=False,
    )
    if b"Transformers is importable" not in injected.stderr:
        raise Failure("candidate did not fail closed on accidental Transformers importability")


def verify_bounds(candidate_python: Path) -> None:
    program = r'''
import json,sys
from pathlib import Path
root=Path(sys.argv[1]); sys.path.insert(0,str(root/'tools/t4_5_1'))
from common import InvestigationError,strict_json_bytes
from candidate import render_case
bounds=json.loads((root/'contracts/t4.5.1/bounds.json').read_text())
base={'id':'bound','category':'bound','execution':'candidate','expected_relation':'candidate_feasible','template':{'kind':'single','source':''}}
base['template']['source']='x'*bounds['template_source_utf8_bytes']; render_case(base,bounds=bounds)
base['template']['source']='x'*(bounds['template_source_utf8_bytes']+1)
try: render_case(base,bounds=bounds)
except InvestigationError: pass
else: raise SystemExit('template one-over accepted')
bundle={'id':'bundle','category':'bound','execution':'candidate','expected_relation':'candidate_feasible','template':{'kind':'bundle','selected':'m0','members':[{'name':f'm{i}','source':''} for i in range(bounds['named_template_members'])]}}
render_case(bundle,bounds=bounds); bundle['template']['members'].append({'name':'over','source':''})
try: render_case(bundle,bounds=bounds)
except InvestigationError: pass
else: raise SystemExit('bundle one-over accepted')
output=dict(base); output['template']={'kind':'single','source':"{{ 'x' * "+str(bounds['rendered_utf8_bytes'])+" }}"}; render_case(output,bounds=bounds)
output['template']['source']="{{ 'x' * "+str(bounds['rendered_utf8_bytes']+1)+" }}"
try: render_case(output,bounds=bounds)
except Exception: pass
else: raise SystemExit('output one-over accepted')
exact=b'0'+b' '*(bounds['case_inventory_json_bytes']-1); strict_json_bytes(exact,maximum_bytes=len(exact))
try: strict_json_bytes(exact+b' ',maximum_bytes=len(exact))
except InvestigationError: pass
else: raise SystemExit('JSON one-over accepted')
print('PASS')
'''
    completed = run(
        [str(candidate_python), "-I", "-c", program, str(ROOT)],
        env=environment("1", "C", "UTC"),
    )
    if completed.stdout != b"PASS\n":
        raise Failure("bound self-check output mismatch")


def mutated(value: Any) -> Any:
    return json.loads(json.dumps(value, ensure_ascii=False))


def verify_negative_comparison(reference: bytes, candidate: bytes, work: Path) -> int:
    reference_value = strict_json(reference)
    candidate_value = strict_json(candidate)
    failures = 0

    def rejected(name: str, reference_input: Any, candidate_input: Any) -> None:
        nonlocal failures
        reference_path = work / f"negative-{name}-reference.json"
        candidate_path = work / f"negative-{name}-candidate.json"
        output = work / f"negative-{name}-output.json"
        reference_path.write_text(json.dumps(reference_input, ensure_ascii=False), encoding="utf-8")
        candidate_path.write_text(json.dumps(candidate_input, ensure_ascii=False), encoding="utf-8")
        completed = run(
            [
                sys.executable, "-I", str(ROOT / "tools/t4_5_1/compare.py"),
                "--reference", str(reference_path), "--candidate", str(candidate_path),
                "--cases", str(CASES), "--output", str(output),
            ],
            env=environment("1", "C", "UTC"),
            success=False,
        )
        if output.exists() or completed.stdout:
            raise Failure(f"negative comparison published partial output: {name}")
        failures += 1

    changed = mutated(reference_value)
    changed["environment_identity"] = "sha256:" + "0" * 64
    rejected("reference-identity", changed, candidate_value)

    changed = mutated(candidate_value)
    success = next(item for item in changed["observations"] if item["outcome"]["kind"] == "success")
    success["outcome"]["observation"]["rendered_utf8"] += "mismatch"
    rejected("output-mismatch", reference_value, changed)

    changed = mutated(candidate_value)
    error = next(item for item in changed["observations"] if item["outcome"]["kind"] == "error")
    error["outcome"]["error"]["message"] += " mismatch"
    rejected("exception-mismatch", reference_value, changed)

    truncated = work / "truncated.json"
    truncated.write_bytes(reference[: max(1, len(reference) // 2)])
    completed = run(
        [
            sys.executable, "-I", str(ROOT / "tools/t4_5_1/compare.py"),
            "--reference", str(truncated), "--candidate", str(work / "negative-output-mismatch-candidate.json"),
            "--cases", str(CASES),
        ],
        env=environment("1", "C", "UTC"),
        success=False,
    )
    if completed.stdout:
        raise Failure("truncated evidence produced output")
    failures += 1

    malformed = work / "malformed.json"
    malformed.write_bytes(b"{not-json}\n")
    run(
        [
            sys.executable, "-I", str(ROOT / "tools/t4_5_1/compare.py"),
            "--reference", str(malformed), "--candidate", str(work / "negative-output-mismatch-candidate.json"),
            "--cases", str(CASES),
        ],
        env=environment("1", "C", "UTC"),
        success=False,
    )
    failures += 1

    malformed_utf8 = work / "malformed-utf8.json"
    malformed_utf8.write_bytes(b'{"schema":"x","value":"\xff"}\n')
    run(
        [
            sys.executable, "-I", str(ROOT / "tools/t4_5_1/compare.py"),
            "--reference", str(malformed_utf8), "--candidate", str(work / "negative-output-mismatch-candidate.json"),
            "--cases", str(CASES),
        ],
        env=environment("1", "C", "UTC"),
        success=False,
    )
    failures += 1
    return failures


def verify_case_evidence(candidate: bytes) -> None:
    value = strict_json(candidate)
    by_id = {item["id"]: item["outcome"] for item in value["observations"]}
    required_errors = (
        "bundle/duplicate-member",
        "bundle/missing-selection",
        "bundle/outside-relative-lookup",
        "bundle/outside-absolute-lookup",
        "bundle/include-cycle",
    )
    if any(by_id[name]["kind"] != "error" for name in required_errors):
        raise Failure("named-bundle failure did not fail closed")
    unicode_generation = by_id["chat/generation-unicode"]["observation"]
    if unicode_generation["generation_character_spans"] == unicode_generation["generation_utf8_byte_spans"]:
        raise Failure("generation span units were not distinguished by non-ASCII evidence")
    structured_expected = {
        "chat/continuation-structured-last-text": ("success", "onetwo  "),
        "chat/continuation-structured-empty-text": ("success", ""),
        "chat/continuation-structured-unicode-whitespace": ("success", "[first][雪😀  "),
        "chat/continuation-structured-repeated-last-text": (
            "success", "one--one;twoCONTINUE_FINAL_MESSAGE_TAG --two"
        ),
    }
    for identifier, (kind, rendered) in structured_expected.items():
        if (
            by_id[identifier]["kind"] != kind
            or by_id[identifier]["observation"]["rendered_utf8"] != rendered
        ):
            raise Failure(f"structured continuation evidence mismatch: {identifier}")
    no_text = by_id["chat/continuation-structured-no-text"]
    if no_text != {
        "kind": "error",
        "error": {
            "exception_type": "builtins.ValueError",
            "message": (
                "continue_final_message is set but we could not find any text to continue "
                "in the final message!"
            ),
        },
    }:
        raise Failure("structured continuation no-text error mismatch")


def verify_environment_delta(reference: bytes, candidate: bytes) -> None:
    value = strict_json((ROOT / "fixtures/t4.5.1/environment-delta.json").read_bytes())
    reference_environment = strict_json(reference)["environment"]
    candidate_environment = strict_json(candidate)["environment"]
    snapshot = dict(value["ordinary_environment_snapshot"])
    snapshot.pop("extensions")
    observed_reference = dict(reference_environment)
    observed_candidate = dict(candidate_environment)
    observed_reference.pop("extensions")
    observed_candidate.pop("extensions")
    if snapshot != observed_reference or snapshot != observed_candidate:
        raise Failure("retained ordinary-environment snapshot mismatch")
    classifications = set(value["classification_vocabulary"])
    surfaces = {item["surface"] for item in value["items"]}
    if any(item["classification"] not in classifications for item in value["items"]):
        raise Failure("unknown environment-delta classification")
    required = {
        "environment class and sandbox", "undefined class and lookup", "autoescape",
        "whitespace", "ordinary loader", "closed named-template loader", "standard globals",
        "raise_exception", "strftime_now", "standard filters", "tojson", "tests", "policies",
        "loop controls", "generation tag", "generation public span unit",
        "callable and attribute exposure", "arbitrary Python objects and callbacks",
        "tool preprocessing", "document preprocessing", "add_generation_prompt",
        "continue_final_message", "template selection", "compilation and caching",
        "syntax, undefined, explicit-template, and runtime exceptions",
        "missing, null, and empty values", "JSON object order and finite numbers",
        "nondeterministic standard helpers", "resource and termination constructs",
    }
    if not required <= surfaces:
        raise Failure("environment-delta inventory is incomplete")


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--mode", required=True, choices=("full", "reproducibility"))
    parser.add_argument("--reference-python", required=True, type=Path)
    parser.add_argument("--candidate-python", required=True, type=Path)
    parser.add_argument("--expected", type=Path, default=EXPECTED)
    arguments = parser.parse_args()
    reference_python = arguments.reference_python
    candidate_python = arguments.candidate_python
    if (
        not reference_python.is_absolute()
        or not candidate_python.is_absolute()
        or not reference_python.is_file()
        or not candidate_python.is_file()
    ):
        raise Failure("qualification interpreters must be existing files")
    TMP_ROOT.mkdir(parents=True, exist_ok=True)
    work = Path(tempfile.mkdtemp(prefix="templarity-t4.5.1-verify-", dir=TMP_ROOT))
    try:
        evidence_manifest = verify_evidence_manifest()
        reference = run_side(reference_python, "reference", seed="1")
        candidate = run_side(candidate_python, "candidate", seed="1")
        report = compare(reference, candidate, work)
        expected = arguments.expected.read_bytes()
        if report != expected:
            raise Failure(
                "comparison report differs from retained evidence: "
                f"expected {sha256(expected)}, observed {sha256(report)}"
            )
        verify_case_evidence(candidate)
        verify_environment_delta(reference, candidate)
        if arguments.mode == "full":
            oracle_relative = "fixtures/t1.2/oracles/mistral-7b-instruct-v0.1.json"
            mutated_oracle = bytearray((ROOT / oracle_relative).read_bytes())
            marker = mutated_oracle.find(b'"template"')
            if marker < 0:
                raise Failure("retained oracle mutation marker is missing")
            mutated_oracle[marker + 1] = ord("T")
            try:
                verify_retained_inputs(
                    evidence_manifest, {oracle_relative: bytes(mutated_oracle)}
                )
            except Failure as error:
                if str(error) != f"retained artifact mismatch: {oracle_relative}":
                    raise
            else:
                raise Failure("mutated retained oracle identity was accepted")
            verify_no_transformers_dependency(candidate_python, work)
            verify_bounds(candidate_python)
            reference_seed = run_side(reference_python, "reference", seed="987654")
            candidate_seed = run_side(candidate_python, "candidate", seed="987654")
            if reference_seed != reference or candidate_seed != candidate:
                raise Failure("hash-seed repetition changed an observation")
            candidate_locale = run_side(
                candidate_python, "candidate", seed="1",
                locale="C.UTF-8", timezone="Pacific/Honolulu",
            )
            if candidate_locale != candidate:
                raise Failure("candidate depends on locale or timezone")
            negative_count = verify_negative_comparison(reference, candidate, work)
            if negative_count != 6:
                raise Failure("negative comparison inventory count mismatch")
            stale_expected = bytearray(expected)
            stale_expected[-2] = ord(" ")
            stale_path = work / "stale-expected.json"
            stale_path.write_bytes(stale_expected)
            stale = run(
                [
                    str(reference_python), "-I", str(ROOT / "qualification/t4.5.1/verify.py"),
                    "--mode", "reproducibility",
                    "--reference-python", str(reference_python),
                    "--candidate-python", str(candidate_python),
                    "--expected", str(stale_path),
                ],
                env=environment("1", "C", "UTC"),
                success=False,
            )
            if b"comparison report differs from retained evidence" not in stale.stderr:
                raise Failure("stale expected evidence did not fail at exact comparison")
            # The real candidate-environment boundary must reject the reference environment,
            # which contains Transformers and 27 additional distributions.
            run(
                [
                    str(reference_python), "-I", str(ROOT / "tools/t4_5_1/run_side.py"),
                    "--side", "candidate", "--cases", str(CASES),
                ],
                env=environment("1", "C", "UTC"),
                success=False,
            )
        result = strict_json(report)
        print(
            "PASS: T4.5.1 " + arguments.mode + " qualification; "
            f"{result['counts']['retained_t1_2']} retained, "
            f"{result['counts']['added_parity']} added parity, "
            f"{result['counts']['candidate_only']} candidate-only cases"
        )
        return 0
    finally:
        shutil.rmtree(work)


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (Failure, subprocess.TimeoutExpired) as error:
        print(f"FAIL: {error}", file=sys.stderr)
        raise SystemExit(1) from None
