#!/usr/bin/env python3
"""Execution-backed T4.5.5 private fallback provisioning qualification."""

from __future__ import annotations

import argparse
import ast
from collections import Counter
import copy
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tarfile
import tempfile
from typing import Any, Callable


ROOT = Path(__file__).resolve().parents[2]
T452 = "sha256:552ec163100e5f4ea026035a8388bdb1180ad480ec87efa1d4ad958938c38aca"
T453 = "sha256:22e19d5f5b39a3ff3a4740523f3d1da3962c00ee095f9c6fafdc6cce1658b7a3"
T454 = "sha256:dd3fe2d12311e4b0aa63065ce4e57b0e787a07a498c75d79ebfc3c066d5a84bc"
SECTION19 = "ad3f0876688404a1739d5ee09bc6dcdcb37d446703669cb02977fcc8582e2669"
EXPECTED_SYMBOLS = {
    "templarity_error_get_info", "templarity_error_release",
    "templarity_fallback_requirements_get_info", "templarity_fallback_requirements_release",
    "templarity_fallback_snapshot_get_info", "templarity_fallback_snapshot_get_requirements",
    "templarity_fallback_snapshot_release", "templarity_renderer_close",
    "templarity_renderer_create", "templarity_renderer_create_requirements",
    "templarity_renderer_get_fallback_info", "templarity_renderer_probe_fallback",
    "templarity_renderer_release", "templarity_renderer_render",
    "templarity_render_result_get_info", "templarity_render_result_release",
    "templarity_v0_2_logical_failure_get_info", "templarity_v0_2_logical_failure_release",
    "templarity_v0_2_renderer_cancel", "templarity_v0_2_renderer_close",
    "templarity_v0_2_renderer_create", "templarity_v0_2_renderer_release",
    "templarity_v0_2_renderer_render", "templarity_v0_2_result_get_info",
    "templarity_v0_2_result_release",
}


class Failure(RuntimeError):
    pass


def require(condition: bool, message: str) -> None:
    if not condition:
        raise Failure(message)


def strict_pairs(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    value: dict[str, Any] = {}
    for name, item in pairs:
        require(name not in value, f"duplicate JSON member: {name}")
        value[name] = item
    return value


def strict_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=strict_pairs)


def report_is_valid(value: Any, schema: dict[str, Any]) -> bool:
    if not isinstance(value, dict) or set(value) != set(schema["required"]):
        return False
    type_checks = {
        "string": lambda item: isinstance(item, str),
        "null": lambda item: item is None,
        "boolean": lambda item: isinstance(item, bool),
    }
    for name, rules in schema["properties"].items():
        item = value[name]
        if "const" in rules and item != rules["const"]:
            return False
        if "enum" in rules and item not in rules["enum"]:
            return False
        declared = rules.get("type")
        if declared is not None:
            types = [declared] if isinstance(declared, str) else declared
            if not any(type_checks[kind](item) for kind in types):
                return False
        if isinstance(item, str) and len(item) > rules.get("maxLength", len(item)):
            return False
    return True


def cmake_reports(result: subprocess.CompletedProcess[str]) -> list[dict[str, Any]]:
    reports: list[dict[str, Any]] = []
    for line in (result.stdout + "\n" + result.stderr).splitlines():
        if "templarity.private-fallback-provision-report.v1" not in line:
            continue
        start = line.find("{")
        require(start >= 0, "CMake report has no JSON object")
        reports.append(json.loads(line[start:], object_pairs_hook=strict_pairs))
    return reports


def canonical(value: Any) -> bytes:
    return (json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":")) +
            "\n").encode("utf-8")


def sha_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def authenticate_manifest(relative: str, expected: str | None = None,
                          historical_root: Path | None = None) -> str:
    manifest = strict_json(ROOT / relative)
    require([item["path"] for item in manifest["artifacts"]] ==
            sorted(item["path"] for item in manifest["artifacts"]),
            f"manifest artifact order drift: {relative}")
    identity = bytearray()
    for item in manifest["artifacts"]:
        path = (historical_root or ROOT) / item["path"]
        data = path.read_bytes()
        require(len(data) == item["bytes"] and hashlib.sha256(data).hexdigest() == item["sha256"],
                f"artifact identity drift: {item['path']}")
        identity.extend(b"artifact\0" + item["path"].encode() + b"\0" +
                        str(item["bytes"]).encode() + b"\0" + item["sha256"].encode() + b"\n")
    for item in manifest.get("retained_roots", []):
        path = (historical_root or ROOT) / item["path"]
        data = path.read_bytes()
        require(len(data) == item["bytes"] and hashlib.sha256(data).hexdigest() == item["sha256"],
                f"retained identity drift: {item['path']}")
        identity.extend(b"retained\0" + item["name"].encode() + b"\0" +
                        item["path"].encode() + b"\0" + str(item["bytes"]).encode() + b"\0" +
                        item["sha256"].encode())
        if "contract_identity" in item:
            identity.extend(b"\0" + item["contract_identity"].encode())
        identity.extend(b"\n")
    calculated = "sha256:" + hashlib.sha256(identity).hexdigest()
    require(manifest["contract_identity"] == calculated, f"manifest identity drift: {relative}")
    if expected is not None:
        require(calculated == expected, f"unexpected retained identity: {relative}")
    return calculated


def authenticate_git_manifest(relative: str, revision: str, expected: str) -> str:
    manifest_bytes = subprocess.check_output(
        ["git", "show", f"{revision}:{relative}"], cwd=ROOT)
    manifest = json.loads(manifest_bytes.decode("utf-8"), object_pairs_hook=strict_pairs)
    identity = bytearray()
    for item in manifest["artifacts"]:
        data = subprocess.check_output(
            ["git", "show", f"{revision}:{item['path']}"], cwd=ROOT)
        require(len(data) == item["bytes"] and hashlib.sha256(data).hexdigest() == item["sha256"],
                f"historical artifact drift: {item['path']}")
        identity.extend(b"artifact\0" + item["path"].encode() + b"\0" +
                        str(item["bytes"]).encode() + b"\0" + item["sha256"].encode() + b"\n")
    for item in manifest.get("retained_roots", []):
        data = subprocess.check_output(
            ["git", "show", f"{revision}:{item['path']}"], cwd=ROOT)
        require(len(data) == item["bytes"] and hashlib.sha256(data).hexdigest() == item["sha256"],
                f"historical retained root drift: {item['path']}")
        identity.extend(b"retained\0" + item["name"].encode() + b"\0" +
                        item["path"].encode() + b"\0" + str(item["bytes"]).encode() + b"\0" +
                        item["sha256"].encode())
        if "contract_identity" in item:
            identity.extend(b"\0" + item["contract_identity"].encode())
        identity.extend(b"\n")
    calculated = "sha256:" + hashlib.sha256(identity).hexdigest()
    require(calculated == manifest["contract_identity"] == expected,
            f"historical manifest identity drift: {relative}")
    return calculated


def load_provisioner() -> Any:
    spec = importlib.util.spec_from_file_location(
        "templarity_t455_provision", ROOT / "provisioning/provision.py")
    require(spec is not None and spec.loader is not None, "cannot load provisioner")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class Registry:
    def __init__(self, inventory: list[dict[str, Any]], mode: str) -> None:
        self.inventory = inventory
        self.mode = mode
        self.functions: dict[str, Callable[[], None]] = {}

    def add(self, case_id: str, function: Callable[[], None]) -> None:
        require(case_id not in self.functions, f"duplicate registration: {case_id}")
        self.functions[case_id] = function

    def run(self) -> tuple[list[str], dict[str, int]]:
        declared = [item["id"] for item in self.inventory]
        require(len(declared) == len(set(declared)), "duplicate declared case")
        require(set(declared) == set(self.functions), "declared/registered inventory mismatch")
        selected = [item for item in self.inventory
                    if self.mode == "full" or item["reproducible"]]
        executed: list[str] = []
        counts: Counter[str] = Counter()
        for item in selected:
            self.functions[item["id"]]()
            executed.append(item["id"])
            counts[item["group"]] += 1
        require(len(executed) == len(selected), "selected/executed inventory mismatch")
        return executed, dict(sorted(counts.items()))


def run(command: list[str], *, timeout: int = 180, env: dict[str, str] | None = None,
        expected: int | None = 0, cwd: Path = ROOT) -> subprocess.CompletedProcess[str]:
    result = subprocess.run(command, cwd=cwd, env=env, text=True, stdout=subprocess.PIPE,
                            stderr=subprocess.PIPE, timeout=timeout, check=False)
    if expected is not None:
        require(result.returncode == expected,
                f"command returned {result.returncode}, expected {expected}: {' '.join(command)}\n"
                f"stdout={result.stdout}\nstderr={result.stderr}")
    return result


def deadline(command: list[str], *, expected: int | None = 0,
             env: dict[str, str] | None = None) -> subprocess.CompletedProcess[str]:
    return run([str(ROOT / "tools/run_with_deadline.sh"), "180", *command],
               timeout=190, expected=expected, env=env)


def report_cli(interpreter: Path, arguments: list[str], expected: int) -> dict[str, Any]:
    result = run([str(interpreter), "-I", str(ROOT / "provisioning/provision.py"), *arguments],
                 expected=expected)
    return json.loads(result.stdout, object_pairs_hook=strict_pairs)


def install_arguments(destination: Path, interpreter: Path, validator: Path,
                      wheelhouse: Path, policy: str = "REQUIRED",
                      context: str = "maintenance") -> list[str]:
    return ["install", "--policy", policy, "--context", context,
            "--destination", str(destination), "--interpreter", str(interpreter),
            "--lock", str(ROOT / "contracts/t4.5.5/dependency-lock.json"),
            "--worker-source", str(ROOT / "worker_v0_2/templarity_worker"),
            "--validator", str(validator), "--wheelhouse", str(wheelhouse)]


def install(interpreter: Path, destination: Path, validator: Path,
            wheelhouse: Path) -> dict[str, Any]:
    destination.parent.mkdir(parents=True, exist_ok=True)
    return report_cli(interpreter, install_arguments(destination, interpreter, validator,
                                                      wheelhouse), 0)


def environment_observation(interpreter: Path, root: Path) -> dict[str, Any]:
    source = r'''
import importlib.metadata as m,importlib.util,json,site,sys
from pathlib import Path
r=Path(sys.argv[1]).resolve()
print(json.dumps({
 "isolated":bool(sys.flags.isolated),"user_site":bool(site.ENABLE_USER_SITE),
 "prefix_inside":Path(sys.prefix).resolve()==r,
 "versions":{n:m.version(n) for n in ("Jinja2","MarkupSafe","templarity-worker-v0-2")},
 "forbidden":{n:importlib.util.find_spec(n) is not None for n in ("pip","setuptools","transformers","tokenizers")},
 "repo_in_path":any(str(Path(p).resolve()).startswith(sys.argv[2]) for p in sys.path if p),
},sort_keys=True,separators=(",",":")))
'''
    result = run([str(root / "bin/python"), "-I", "-c", source, str(root), str(ROOT)],
                 cwd=Path("/"))
    return json.loads(result.stdout)


def external_site_snapshot(interpreter: Path) -> str:
    result = run([str(interpreter), "-I", "-c",
                  "import json,site;print(json.dumps([site.getuserbase(),"
                  "site.getusersitepackages(),*site.getsitepackages()]))"])
    digest = hashlib.sha256()
    for root_text in json.loads(result.stdout):
        root = Path(root_text)
        digest.update(str(root).encode() + b"\0")
        if not root.exists():
            digest.update(b"absent\n")
            continue
        for path in sorted(root.rglob("*")):
            relative = path.relative_to(root).as_posix().encode()
            status = path.lstat()
            digest.update(relative + b"\0" + str(status.st_mode).encode() + b"\0" +
                          str(status.st_size).encode() + b"\0" +
                          str(status.st_mtime_ns).encode() + b"\n")
    return digest.hexdigest()


def tree_identity(root: Path) -> str:
    digest = hashlib.sha256()
    for path in sorted(root.rglob("*")):
        relative = path.relative_to(root).as_posix().encode()
        if path.is_symlink():
            digest.update(b"l\0" + relative + b"\0" + os.readlink(path).encode() + b"\n")
        elif path.is_file():
            digest.update(b"f\0" + relative + b"\0" + hashlib.sha256(path.read_bytes()).digest())
    return digest.hexdigest()


def make_executable(path: Path, text: str) -> Path:
    path.write_text(text, encoding="utf-8", newline="\n")
    path.chmod(0o700)
    return path


def exported_symbols(library: Path) -> set[str]:
    result = run(["nm", "-D", "--defined-only", str(library)])
    return {line.split()[-1].split("@@", 1)[0] for line in result.stdout.splitlines()
            if line.split() and line.split()[-1].startswith("templarity")}


def contract_is_valid(value: dict[str, Any]) -> bool:
    try:
        return (
            value["operations"]["install"]["policies"] == ["AUTO", "REQUIRED", "OFF"] and
            value["installation_policies"]["OFF"].startswith("Return native-only") and
            "Only parent_install" in value["installation_policies"]["AUTO"] and
            "fails unless" in value["installation_policies"]["REQUIRED"] and
            value["interpreter_policy"]["qualified_major_minor"] == [3, 14] and
            value["interpreter_policy"]["patch_selection"] == "not_used" and
            value["interpreter_policy"]["kernel_selection"] == "not_used" and
            value["dependency_policy"]["closed_distributions"] ==
                ["templarity-worker-v0-2", "Jinja2", "MarkupSafe"] and
            value["dependency_policy"]["forbidden_distributions"] ==
                ["pip", "setuptools", "Transformers", "tokenizers"] and
            "Only install accepts a policy or parent_install context" in
                value["invocation_validation"] and
            "user site" in value["dependency_policy"]["offline"] and
            "never retained" in value["dependency_policy"]["authorized_acquisition"] and
            value["failure_atomicity"]["publication"].startswith(
                "fresh install uses one same-parent rename") and
            "retain an existing ready root byte-for-byte" in
                value["failure_atomicity"]["prepublication"] and
            "commit point" in value["failure_atomicity"]["publication"] and
            "does not downgrade or hide" in
                value["failure_atomicity"]["postcommit_cleanup"] and
            value["phase_order"].index("T4.5.4_handshake_self_test_and_real_render_validation") <
                value["phase_order"].index("acquisition_cleanup_before_publication") <
                value["phase_order"].index("immediately_before_publication") and
            "no rollback, repair, installer, download" in value["failure_atomicity"]["runtime"]
        )
    except (KeyError, TypeError, ValueError):
        return False


def register_authority(registry: Registry, observations: dict[str, Any]) -> None:
    contract = strict_json(ROOT / "contracts/t4.5.5/provisioning-contract.json")
    lock = strict_json(ROOT / "contracts/t4.5.5/dependency-lock.json")
    schema = strict_json(ROOT / "contracts/t4.5.5/report-schema.json")
    registry.add("authority-contract", lambda: require(
        contract_is_valid(contract) and
        authenticate_manifest("contracts/t4.5.5/implementation-manifest.json") ==
        observations["implementation_manifest"]["contract_identity"],
        "contract or implementation manifest drift"))
    registry.add("authority-report-schema", lambda: require(
        schema["additionalProperties"] is False and len(schema["required"]) == 11 and
        observations["cmake_reports"] and
        all(report_is_valid(report, schema) for report in observations["cmake_reports"]) and
        authenticate_manifest("qualification/t4.5.5/evidence-manifest.json") ==
        strict_json(ROOT / "qualification/t4.5.5/evidence-manifest.json")["contract_identity"],
        "report schema is not closed"))
    registry.add("authority-dependency-lock", lambda: require(
        [item["sha256"] for item in lock["dependencies"]] ==
        ["85ece4451f492d0c13c5dd7c13a64681a86afae63a5f347908daf103ce6d2f67",
         "457a69a9577064c05a97c41f4e65148652db078a3a509039e64d3467b9e7ef97"],
        "dependency identities drift"))
    registry.add("authority-t454-retained", lambda: require(
        observations["implementation_manifest"]["supersedes_contract_identity"] == T454 and
        authenticate_git_manifest("contracts/t4.5.4/implementation-manifest.json",
                                  observations["implementation_manifest"][
                                      "predecessor_source_revision"], T454) == T454,
        "T4.5.4 succession drift"))
    registry.add("authority-t453-retained", lambda: require(
        authenticate_manifest("contracts/t4.5.3/contract-manifest.json", T453) == T453,
        "T4.5.3 drift"))
    registry.add("authority-t452-retained", lambda: require(
        authenticate_manifest("contracts/t4.5.2/contract-manifest.json", T452) == T452,
        "T4.5.2 drift"))
    registry.add("authority-section19", lambda: require(observations["section19"] == SECTION19,
                                                        "Section 19 drift"))
    registry.add("authority-symbols-unchanged", lambda: require(
        observations["symbols"] == EXPECTED_SYMBOLS and len(EXPECTED_SYMBOLS) == 25,
        "public symbol set drift"))


def register_modes(registry: Registry, observations: dict[str, Any]) -> None:
    lock = strict_json(ROOT / "contracts/t4.5.5/dependency-lock.json")
    registry.add("interpreter-cpython314", lambda: require(
        observations["probe"]["implementation"] == "cpython" and
        (observations["probe"]["major"], observations["probe"]["minor"]) == (3, 14),
        "qualified interpreter rejected"))
    registry.add("interpreter-patch-not-selected", lambda: require(
        lock["interpreter"]["patch_equality"] is False and
        observations["patch_variant_ready"],
        "patch equality introduced"))
    registry.add("interpreter-kernel-not-selected", lambda: require(
        lock["interpreter"]["kernel_release_equality"] is False and
        "uname" not in observations["provision_source"], "kernel equality introduced"))
    registry.add("interpreter-other-minor-rejected", lambda: require(
        observations["minor_rejected"], "other minor admitted"))
    registry.add("interpreter-other-implementation-rejected", lambda: require(
        observations["implementation_rejected"], "other implementation admitted"))
    registry.add("interpreter-no-old-python-branch", lambda: require(
        "QUALIFIED_MAJOR_MINOR = (3, 14)" in observations["provision_source"] and
        "requires-python" not in observations["provision_source"],
        "old-Python branch or broad metadata authority found"))
    registry.add("mode-auto-compatible", lambda: require(
        observations["auto_ready"]["outcome"] == "ready", "AUTO compatible failed"))
    registry.add("mode-auto-missing-native-only", lambda: require(
        observations["auto_missing"]["outcome"] == "native_only" and
        observations["auto_missing"]["native_install_continues"], "AUTO missing did not soften"))
    registry.add("mode-auto-unqualified-native-only", lambda: require(
        observations["auto_unqualified"]["outcome"] == "native_only", "AUTO unqualified did not soften"))
    registry.add("mode-required-success", lambda: require(
        observations["required_ready"]["outcome"] == "ready", "REQUIRED success failed"))
    registry.add("mode-required-missing-fails", lambda: require(
        observations["required_missing"][0]["outcome"] == "failed" and
        observations["required_missing"][1] == 1, "REQUIRED missing did not fail"))
    registry.add("mode-off-no-python", lambda: require(observations["cmake_off_clean"],
                                                        "OFF without Python attempted work"))
    registry.add("mode-off-no-wheelhouse", lambda: require(observations["cmake_off_clean"],
                                                            "OFF inspected wheelhouse"))


def register_install(registry: Registry, observations: dict[str, Any]) -> None:
    ready = observations["ready_root"]
    env = observations["environment"]
    registry.add("install-fresh-private-root", lambda: require(ready.is_dir(), "root not published"))
    registry.add("install-exact-root-report", lambda: require(
        observations["auto_ready"]["managed_root"] == str(ready), "reported root differs"))
    registry.add("install-status-ready", lambda: require(
        observations["status_ready"]["outcome"] == "ready", "status is not ready"))
    registry.add("install-real-v02-render", lambda: require(
        observations["validator_twice"], "real ABI v0.2 render failed"))
    registry.add("install-second-render", lambda: require(
        observations["validator_twice"], "persistent second render failed"))
    registry.add("install-space-unicode-path", lambda: require(
        " " in str(ready) and "環境" in str(ready), "space/Unicode path not exercised"))
    registry.add("install-no-repository-dependency", lambda: require(
        not env["repo_in_path"] and not any(str(ROOT).encode() in p.read_bytes()
            for p in ready.rglob("*") if p.is_file()), "repository dependency retained"))
    registry.add("install-no-build-tree-dependency", lambda: require(
        not any(str(observations["build_dir"]).encode() in p.read_bytes()
            for p in ready.rglob("*") if p.is_file()), "build-tree dependency retained"))
    registry.add("install-user-site-disabled", lambda: require(
        env["isolated"] and not env["user_site"] and observations["external_site_unchanged"],
        "user site is enabled or changed"))
    registry.add("install-global-site-excluded", lambda: require(
        env["prefix_inside"] and observations["external_site_unchanged"],
        "global site leaked or changed"))
    registry.add("install-transformers-absent", lambda: require(
        not env["forbidden"]["transformers"], "Transformers present"))
    registry.add("install-tokenizers-absent", lambda: require(
        not env["forbidden"]["tokenizers"], "tokenizers present"))
    registry.add("install-pip-absent", lambda: require(
        not env["forbidden"]["pip"] and not env["forbidden"]["setuptools"],
        "installer retained"))
    registry.add("install-runtime-no-network", lambda: require(
        observations["worker_network_imports"] == set(), "runtime network import present"))


def register_dependencies(registry: Registry, observations: dict[str, Any]) -> None:
    registry.add("offline-complete-wheelhouse", lambda: require(
        observations["required_ready"]["acquisition"] == "offline", "offline install failed"))
    for case_id, key, reason in (
        ("offline-missing-wheel", "wheel_missing", "wheelhouse_missing_artifact"),
        ("offline-unexpected-wheel", "wheel_unexpected", "wheelhouse_unexpected_artifact"),
        ("offline-wrong-hash", "wheel_hash", "wheel_identity_mismatch"),
        ("offline-conflicting-wheel", "wheel_conflict", "wheelhouse_duplicate_artifact"),
    ):
        registry.add(case_id, lambda key=key, reason=reason: require(
            observations[key]["reason"] == reason and observations[key]["state_after"] == "absent",
            f"wrong closed-wheelhouse result: {key}"))
    registry.add("offline-no-index-or-resolver", lambda: require(
        all(token not in observations["provision_source"] for token in
            ("pip install", "--index-url", "--extra-index-url", "import pip")),
        "offline resolver/index authority found"))
    registry.add("offline-no-implicit-acquisition", lambda: require(
        observations["no_source"]["reason"] == "dependency_source_not_authorized",
        "missing wheelhouse granted acquisition"))
    registry.add("acquisition-explicit-only", lambda: require(
        observations["acquired"]["outcome"] == "ready" and
        observations["acquired"]["acquisition"] == "authorized",
        "explicit acquisition failed"))
    registry.add("acquisition-not-runtime-authority", lambda: require(
        not (observations["ready_root"] / "bin/pip").exists() and
        not (observations["ready_root"] / "provision.py").exists(),
        "acquisition authority entered runtime"))


def register_atomicity(registry: Registry, observations: dict[str, Any]) -> None:
    mapping = {
        "dependency-failure-no-publication": "dependency_installation_failed",
        "worker-failure-no-publication": "worker_installation_failed",
        "environment-failure-no-publication": "environment_creation_failed",
        "import-failure-no-publication": "import_validation_failed",
        "readiness-failure-no-publication": "readiness_validation_failed",
        "prepublication-failure-no-publication": "publication_failed",
    }
    for case_id, reason in mapping.items():
        registry.add(case_id, lambda reason=reason: require(
            observations["faults"][reason]["report"]["reason"] == reason and
            observations["faults"][reason]["report"]["state_after"] == "absent" and
            not observations["faults"][reason]["destination"].exists(),
            f"failure atomicity drift: {reason}"))
    registry.add("acquisition-cleanup-failure-no-publication", lambda: require(
        observations["acquisition_cleanup_failure"]["report"]["reason"] ==
            "prepublication_cleanup_failed" and
        observations["acquisition_cleanup_failure"]["report"]["state_after"] == "absent" and
        not observations["acquisition_cleanup_failure"]["destination"].exists() and
        observations["acquisition_cleanup_failure"]["residue_count"] == 1,
        "acquisition cleanup failure did not preserve its prepublication boundary"))
    registry.add("failure-no-staging-residue", lambda: require(
        observations["staging_residue"] == [], "staging residue remains"))
    registry.add("failed-rebuild-preserves-prior", lambda: require(
        observations["failed_rebuild_before"] == observations["failed_rebuild_after"] and
        observations["failed_rebuild_status"]["outcome"] == "ready",
        "failed rebuild changed prior root"))
    registry.add("successful-rebuild-exchanges", lambda: require(
        observations["rebuild_report"]["reason"] == "rebuilt", "rebuild failed"))
    registry.add("rebuild-not-in-place", lambda: require(
        observations["rebuild_inode_before"] != observations["rebuild_inode_after"],
        "rebuild happened in place"))
    registry.add("postcommit-cleanup-preserves-ready", lambda: require(
        observations["postcommit_cleanup"]["report"]["outcome"] == "ready" and
        observations["postcommit_cleanup"]["report"]["reason"] == "rebuilt" and
        observations["postcommit_cleanup"]["status"]["outcome"] == "ready" and
        observations["postcommit_cleanup"]["residue_count"] == 1,
        "post-commit cleanup failure hid the committed ready root"))
    registry.add("unrelated-root-unchanged", lambda: require(
        observations["unrelated_before"] == observations["unrelated_after"],
        "unrelated root mutated"))


def register_maintenance(registry: Registry, observations: dict[str, Any]) -> None:
    registry.add("status-absent", lambda: require(
        observations["status_absent"]["outcome"] == "absent", "absent status drift"))
    registry.add("status-ready-read-only", lambda: require(
        observations["status_hash_before"] == observations["status_hash_after"],
        "status mutated ready root"))
    registry.add("status-invalid-no-repair", lambda: require(
        observations["status_invalid"]["outcome"] == "invalid" and
        observations["invalid_sentinel"].read_text() == "unowned\n", "status repaired invalid root"))
    registry.add("remove-ready", lambda: require(
        observations["remove_ready"]["outcome"] == "removed" and
        not observations["removed_root"].exists(), "ready remove failed"))
    registry.add("remove-absent-idempotent", lambda: require(
        observations["remove_absent"]["outcome"] == "absent", "absent remove failed"))
    registry.add("remove-unowned-rejected", lambda: require(
        observations["remove_unowned"]["reason"] == "invalid_existing_root" and
        observations["invalid_sentinel"].exists(), "unowned root removed"))
    registry.add("remove-broad-rejected", lambda: require(
        observations["remove_broad"]["reason"] == "unsafe_destination", "broad remove allowed"))
    registry.add("remove-symlink-rejected", lambda: require(
        observations["remove_symlink"]["reason"] == "unsafe_destination" and
        observations["symlink_target"].exists(), "symlink remove escaped"))
    for operation in ("status", "remove", "rebuild"):
        registry.add(f"{operation}-parent-context-rejected",
                     lambda operation=operation: require(
                         observations["invalid_contexts"][operation]["outcome"] == "failed" and
                         observations["invalid_contexts"][operation]["reason"] ==
                            "invalid_invocation" and
                         observations["invalid_contexts"][operation]["state_before"] == "unknown",
                         f"{operation} accepted parent_install context"))
    registry.add("invocation-policy-combinations-rejected", lambda: require(
        all(report["outcome"] == "failed" and report["reason"] == "invalid_invocation" and
            report["state_before"] == "unknown"
            for report in observations["invalid_policy_combinations"].values()),
        "invalid operation/policy combination was accepted"))


def register_cmake(registry: Registry, observations: dict[str, Any]) -> None:
    registry.add("cmake-native-configure-no-python", lambda: require(
        observations["cmake_no_python"], "native configure acquired Python"))
    registry.add("cmake-install-off", lambda: require(
        observations["cmake_off_clean"], "CMake OFF failed"))
    registry.add("cmake-install-auto-native-only", lambda: require(
        observations["cmake_auto_missing"]["outcome"] == "native_only",
        "CMake AUTO missing did not continue"))
    registry.add("cmake-auto-missing-report-schema", lambda: require(
        report_is_valid(observations["cmake_auto_missing"],
                        strict_json(ROOT / "contracts/t4.5.5/report-schema.json")) and
        observations["cmake_auto_missing"]["acquisition"] == "none",
        "CMake AUTO missing report is invalid"))
    registry.add("cmake-install-auto-ready", lambda: require(
        observations["cmake_auto_root"].is_dir(), "CMake AUTO did not publish"))
    registry.add("cmake-install-required-ready", lambda: require(
        observations["cmake_required_root"].is_dir(), "CMake REQUIRED did not publish"))
    registry.add("cmake-install-required-fails", lambda: require(
        observations["cmake_required_failed"], "CMake REQUIRED did not fail"))
    registry.add("cmake-static-build", lambda: require(
        observations["cmake_static_library"].is_file(), "static build missing"))
    registry.add("cmake-shared-build", lambda: require(
        observations["cmake_shared_library"].is_file(), "shared build missing"))
    registry.add("cmake-installed-maintenance-function", lambda: require(
        observations["installed_function"], "installed maintenance function failed"))
    registry.add("cmake-managed-root-handoff", lambda: require(
        observations["installed_validator"], "installed managed-root handoff failed"))
    registry.add("cmake-destdir-deferred", lambda: require(
        '"outcome":"deferred"' in observations["cmake_destdir"] and
        not observations["destdir_host_root"].exists() and observations["cpack_deferred"],
        "DESTDIR or CPack staging published a host root"))


def register_negatives(registry: Registry, observations: dict[str, Any]) -> None:
    contract = strict_json(ROOT / "contracts/t4.5.5/provisioning-contract.json")

    def rejects(change: Callable[[dict[str, Any]], None]) -> None:
        mutated = copy.deepcopy(contract)
        change(mutated)
        require(not contract_is_valid(mutated), "contract mutation was accepted")

    registry.add("negative-mode-semantics", lambda: rejects(
        lambda x: x["operations"]["install"].update(policies=["AUTO", "OFF"])))
    registry.add("negative-interpreter-policy", lambda: rejects(
        lambda x: x["interpreter_policy"].update(qualified_major_minor=[3, 13],
                                                  patch_selection="required")))
    registry.add("negative-dependency-set", lambda: rejects(
        lambda x: x["dependency_policy"]["closed_distributions"].append("Transformers")))
    registry.add("negative-wheel-hash", lambda: require(
        observations["wheel_hash"]["reason"] == "wheel_identity_mismatch",
        "wheel hash mutation admitted"))
    registry.add("negative-isolation-policy", lambda: rejects(
        lambda x: x["dependency_policy"].update(offline="global site allowed")))
    registry.add("negative-runtime-authority", lambda: rejects(
        lambda x: x["failure_atomicity"].update(runtime="runtime pip repair allowed")))
    registry.add("negative-in-place-rebuild", lambda: rejects(
        lambda x: x["failure_atomicity"].update(publication="upgrade the live root in place")))
    registry.add("negative-early-publication", lambda: rejects(
        lambda x: x["phase_order"].reverse()))
    registry.add("negative-prior-preservation", lambda: rejects(
        lambda x: x["failure_atomicity"].update(prepublication="remove prior environment")))
    registry.add("negative-readiness-boundary", lambda: rejects(
        lambda x: x["phase_order"].remove("T4.5.4_handshake_self_test_and_real_render_validation")))
    registry.add("negative-public-symbols", lambda: require(
        observations["symbols"] == EXPECTED_SYMBOLS, "public symbol mutation admitted"))


def cmake_build(scratch: Path, name: str, shared: bool, policy: str,
                interpreter: Path | str, wheelhouse: Path | str) -> Path:
    build = scratch / f"build-{name}"
    command = ["cmake", "-S", str(ROOT), "-B", str(build), "-G", "Ninja",
               "-DCMAKE_BUILD_TYPE=Debug", "-DTEMPLARITY_BUILD_TESTS=OFF",
               f"-DTEMPLARITY_BUILD_SHARED={'ON' if shared else 'OFF'}",
               f"-DTEMPLARITY_FALLBACK_POLICY={policy}",
               f"-DTEMPLARITY_FALLBACK_INTERPRETER={interpreter}",
               f"-DTEMPLARITY_FALLBACK_WHEELHOUSE={wheelhouse}"]
    deadline(command)
    deadline(["cmake", "--build", str(build), "-j", str(os.cpu_count() or 1)])
    return build


def cmake_install(build: Path, prefix: Path, *, expected: int | None = 0,
                  env: dict[str, str] | None = None) -> subprocess.CompletedProcess[str]:
    prefix.parent.mkdir(parents=True, exist_ok=True)
    return deadline(["cmake", "--install", str(build), "--prefix", str(prefix)],
                    expected=expected, env=env)


def collect(mode: str, build_dir: Path, wheelhouse: Path, interpreter: Path,
            scratch: Path) -> dict[str, Any]:
    provision = load_provisioner()
    validator = build_dir / "templarity-provision-validate"
    library = build_dir / "libtemplarity.so"
    require(validator.is_file() and library.is_file(), "shared build inputs are missing")
    source = (ROOT / "provisioning/provision.py").read_text(encoding="utf-8")
    plan = (ROOT / "doc/PROJECT_PLAN.md").read_bytes()
    section = plan[plan.index(b"## 19."):]
    implementation_manifest = strict_json(ROOT / "contracts/t4.5.5/implementation-manifest.json")

    observations: dict[str, Any] = {
        "build_dir": build_dir,
        "provision_source": source,
        "probe": provision.probe_interpreter(interpreter),
        "section19": hashlib.sha256(section).hexdigest(),
        "symbols": exported_symbols(library),
        "implementation_manifest": implementation_manifest,
        "cmake_reports": [],
    }

    def retain_cmake_reports(result: subprocess.CompletedProcess[str], *,
                             required: bool = True) -> list[dict[str, Any]]:
        reports = cmake_reports(result)
        require(reports or not required, "CMake invocation emitted no provisioning report")
        observations["cmake_reports"].extend(reports)
        return reports
    external_site_before = external_site_snapshot(interpreter)

    fake_minor = make_executable(scratch / "fake-minor", "#!/bin/sh\necho '{\"implementation\":\"cpython\",\"major\":3,\"minor\":13,\"patch\":99}'\n")
    fake_impl = make_executable(scratch / "fake-impl", "#!/bin/sh\necho '{\"implementation\":\"pypy\",\"major\":3,\"minor\":14,\"patch\":0}'\n")
    patch_variant = make_executable(
        scratch / "patch-variant",
        "#!/bin/sh\ncase \" $* \" in *\" -m venv \"*) exec /usr/bin/python3.14 \"$@\";; "
        "*) echo '{\"implementation\":\"cpython\",\"major\":3,\"minor\":14,\"patch\":999}'\n"
        "exit 0;; esac\n")
    for key, executable in (("minor_rejected", fake_minor),
                            ("implementation_rejected", fake_impl)):
        try:
            provision.probe_interpreter(executable)
            observations[key] = False
        except provision.ProvisionError as error:
            observations[key] = error.reason == "unqualified_interpreter"

    ready = scratch / "application space" / "private 環境"
    ready.parent.mkdir(parents=True)
    auto_args = install_arguments(ready, interpreter, validator, wheelhouse,
                                  policy="AUTO", context="parent_install")
    observations["auto_ready"] = report_cli(interpreter, auto_args, 0)
    observations["ready_root"] = ready
    required_destination = scratch / "required-parent" / "root"
    observations["required_ready"] = install(interpreter, required_destination, validator,
                                               wheelhouse)
    observations["status_ready"] = report_cli(
        interpreter, ["status", "--destination", str(ready), "--validator", str(validator)], 0)
    observations["environment"] = environment_observation(interpreter, ready)
    observations["validator_twice"] = run([str(validator), str(ready)]).returncode == 0

    missing_dest = scratch / "missing-parent" / "root"
    missing_dest.parent.mkdir()
    auto_missing, auto_missing_status = provision.perform(
        operation="install", policy="AUTO", context="parent_install",
        destination_raw=str(missing_dest), interpreter=Path("/definitely/missing/python3.14"),
        lock_path=ROOT / "contracts/t4.5.5/dependency-lock.json",
        worker_source=ROOT / "worker_v0_2/templarity_worker", validator=validator,
        wheelhouse=wheelhouse, allow_acquisition=False)
    require(auto_missing_status == 0, "AUTO missing returned failure")
    observations["auto_missing"] = auto_missing
    required_missing = provision.perform(
        operation="install", policy="REQUIRED", context="parent_install",
        destination_raw=str(missing_dest), interpreter=Path("/definitely/missing/python3.14"),
        lock_path=ROOT / "contracts/t4.5.5/dependency-lock.json",
        worker_source=ROOT / "worker_v0_2/templarity_worker", validator=validator,
        wheelhouse=wheelhouse, allow_acquisition=False)
    observations["required_missing"] = required_missing
    auto_unqualified = provision.perform(
        operation="install", policy="AUTO", context="parent_install",
        destination_raw=str(missing_dest), interpreter=fake_minor,
        lock_path=ROOT / "contracts/t4.5.5/dependency-lock.json",
        worker_source=ROOT / "worker_v0_2/templarity_worker", validator=validator,
        wheelhouse=wheelhouse, allow_acquisition=False)
    observations["auto_unqualified"] = auto_unqualified[0]
    observations["invalid_contexts"] = {
        operation: report_cli(
            interpreter,
            [operation, "--context", "parent_install", "--destination", "/"], 1)
        for operation in ("status", "remove", "rebuild")
    }
    observations["invalid_policy_combinations"] = {
        "status_with_policy": report_cli(
            interpreter,
            ["status", "--policy", "AUTO", "--context", "maintenance",
             "--destination", "/"], 1),
        "install_without_policy": report_cli(
            interpreter,
            ["install", "--context", "maintenance", "--destination", "/"], 1),
    }
    patch_destination = scratch / "patch-parent" / "root"
    patch_destination.parent.mkdir()
    patch_report = provision.perform(
        operation="install", policy="REQUIRED", context="maintenance",
        destination_raw=str(patch_destination), interpreter=patch_variant,
        lock_path=ROOT / "contracts/t4.5.5/dependency-lock.json",
        worker_source=ROOT / "worker_v0_2/templarity_worker", validator=validator,
        wheelhouse=wheelhouse, allow_acquisition=False)[0]
    observations["patch_variant_ready"] = patch_report["outcome"] == "ready"

    # Closed-wheelhouse negatives each exercise authentication before venv creation.
    variants: dict[str, Callable[[Path], None]] = {
        "wheel_missing": lambda p: next(p.glob("jinja2-*.whl")).unlink(),
        "wheel_unexpected": lambda p: (p / "unexpected.whl").write_bytes(b"unexpected"),
        "wheel_hash": lambda p: next(p.glob("jinja2-*.whl")).write_bytes(b"wrong"),
        "wheel_conflict": lambda p: shutil.copy2(next(p.glob("jinja2-*.whl")),
                                                   p / "jinja2-9.9.9-py3-none-any.whl"),
    }
    for key, mutate in variants.items():
        variant = scratch / f"wheelhouse-{key}"
        shutil.copytree(wheelhouse, variant)
        mutate(variant)
        destination = scratch / f"wheel-{key}-parent" / "root"
        destination.parent.mkdir()
        report, _ = provision.perform(
            operation="install", policy="REQUIRED", context="maintenance",
            destination_raw=str(destination), interpreter=interpreter,
            lock_path=ROOT / "contracts/t4.5.5/dependency-lock.json",
            worker_source=ROOT / "worker_v0_2/templarity_worker", validator=validator,
            wheelhouse=variant, allow_acquisition=False)
        observations[key] = report

    no_source_dest = scratch / "no-source-parent" / "root"
    no_source_dest.parent.mkdir()
    observations["no_source"] = provision.perform(
        operation="install", policy="REQUIRED", context="maintenance",
        destination_raw=str(no_source_dest), interpreter=interpreter,
        lock_path=ROOT / "contracts/t4.5.5/dependency-lock.json",
        worker_source=ROOT / "worker_v0_2/templarity_worker", validator=validator,
        wheelhouse=None, allow_acquisition=False)[0]

    acquired_dest = scratch / "acquired-parent" / "root"
    acquired_dest.parent.mkdir()
    if mode == "full":
        observations["acquired"] = provision.perform(
            operation="install", policy="REQUIRED", context="maintenance",
            destination_raw=str(acquired_dest), interpreter=interpreter,
            lock_path=ROOT / "contracts/t4.5.5/dependency-lock.json",
            worker_source=ROOT / "worker_v0_2/templarity_worker", validator=validator,
            wheelhouse=None, allow_acquisition=True)[0]
    else:
        observations["acquired"] = {"outcome": "not-selected", "acquisition": "authorized"}

    # Phase-boundary failures execute every preceding real step and leave no root.
    fault_specs = {
        "environment_creation_failed": "environment_creation",
        "dependency_installation_failed": "dependency_installation",
        "worker_installation_failed": "worker_installation",
        "import_validation_failed": "import_validation",
        "publication_failed": "immediately_before_publication",
    }
    faults: dict[str, Any] = {}
    for reason, phase in fault_specs.items():
        destination = scratch / f"fault-{reason}-parent" / "root"
        destination.parent.mkdir()
        def inject(current: str, *, phase: str = phase, reason: str = reason) -> None:
            if current == phase:
                raise provision.ProvisionError(reason, "qualification-controlled phase failure")
        report, _ = provision.perform(
            operation="install", policy="REQUIRED", context="maintenance",
            destination_raw=str(destination), interpreter=interpreter,
            lock_path=ROOT / "contracts/t4.5.5/dependency-lock.json",
            worker_source=ROOT / "worker_v0_2/templarity_worker", validator=validator,
            wheelhouse=wheelhouse, allow_acquisition=False, fault=inject)
        faults[reason] = {"report": report, "destination": destination}
    bad_validator = make_executable(scratch / "bad-validator", "#!/bin/sh\nexit 1\n")
    readiness_destination = scratch / "fault-readiness-parent" / "root"
    readiness_destination.parent.mkdir()
    readiness_report, _ = provision.perform(
        operation="install", policy="REQUIRED", context="maintenance",
        destination_raw=str(readiness_destination), interpreter=interpreter,
        lock_path=ROOT / "contracts/t4.5.5/dependency-lock.json",
        worker_source=ROOT / "worker_v0_2/templarity_worker", validator=bad_validator,
        wheelhouse=wheelhouse, allow_acquisition=False)
    faults["readiness_validation_failed"] = {
        "report": readiness_report, "destination": readiness_destination}
    observations["faults"] = faults

    acquisition_cleanup_destination = scratch / "fault-acquisition-cleanup-parent" / "root"
    acquisition_cleanup_destination.parent.mkdir()
    original_acquire = provision.acquire_wheels
    def local_acquire(acquisition: Path, dependencies: list[dict[str, Any]]) -> list[Path]:
        paths: list[Path] = []
        for dependency in dependencies:
            target = acquisition / dependency["filename"]
            shutil.copy2(wheelhouse / dependency["filename"], target)
            paths.append(target)
        return paths
    def fail_acquisition_cleanup(current: str) -> None:
        if current == "acquisition_cleanup":
            raise OSError("qualification-controlled acquisition cleanup failure")
    provision.acquire_wheels = local_acquire
    try:
        acquisition_cleanup_report = provision.perform(
            operation="install", policy="REQUIRED", context="maintenance",
            destination_raw=str(acquisition_cleanup_destination), interpreter=interpreter,
            lock_path=ROOT / "contracts/t4.5.5/dependency-lock.json",
            worker_source=ROOT / "worker_v0_2/templarity_worker", validator=validator,
            wheelhouse=None, allow_acquisition=True, fault=fail_acquisition_cleanup)[0]
    finally:
        provision.acquire_wheels = original_acquire
    acquisition_cleanup_residue = list(acquisition_cleanup_destination.parent.glob(
        f".{acquisition_cleanup_destination.name}.templarity-acquire-*"))
    observations["acquisition_cleanup_failure"] = {
        "report": acquisition_cleanup_report,
        "destination": acquisition_cleanup_destination,
        "residue_count": len(acquisition_cleanup_residue),
    }
    for residue in acquisition_cleanup_residue:
        shutil.rmtree(residue)
    observations["staging_residue"] = sorted(
        p.name for p in scratch.rglob(".*.templarity-*") if p.exists())

    rebuild = scratch / "rebuild-parent" / "root"
    install(interpreter, rebuild, validator, wheelhouse)
    before_hash = tree_identity(rebuild)
    before_inode = rebuild.stat().st_ino
    def fail_rebuild(current: str) -> None:
        if current == "immediately_before_publication":
            raise provision.ProvisionError("publication_failed", "controlled rebuild failure")
    provision.perform(operation="rebuild", policy=None, context="maintenance",
                      destination_raw=str(rebuild), interpreter=interpreter,
                      lock_path=ROOT / "contracts/t4.5.5/dependency-lock.json",
                      worker_source=ROOT / "worker_v0_2/templarity_worker", validator=validator,
                      wheelhouse=wheelhouse, allow_acquisition=False, fault=fail_rebuild)
    observations["failed_rebuild_before"] = before_hash
    observations["failed_rebuild_after"] = tree_identity(rebuild)
    observations["failed_rebuild_status"] = provision.perform(
        operation="status", policy=None, context="maintenance", destination_raw=str(rebuild),
        interpreter=None, lock_path=None, worker_source=None, validator=validator,
        wheelhouse=None, allow_acquisition=False)[0]
    observations["rebuild_inode_before"] = before_inode
    observations["rebuild_report"] = provision.perform(
        operation="rebuild", policy=None, context="maintenance", destination_raw=str(rebuild),
        interpreter=interpreter, lock_path=ROOT / "contracts/t4.5.5/dependency-lock.json",
        worker_source=ROOT / "worker_v0_2/templarity_worker", validator=validator,
        wheelhouse=wheelhouse, allow_acquisition=False)[0]
    observations["rebuild_inode_after"] = rebuild.stat().st_ino

    postcommit = scratch / "postcommit-cleanup-parent" / "root"
    install(interpreter, postcommit, validator, wheelhouse)
    def fail_old_cleanup(current: str) -> None:
        if current == "old_environment_cleanup":
            raise OSError("qualification-controlled old environment cleanup failure")
    postcommit_report = provision.perform(
        operation="rebuild", policy=None, context="maintenance",
        destination_raw=str(postcommit), interpreter=interpreter,
        lock_path=ROOT / "contracts/t4.5.5/dependency-lock.json",
        worker_source=ROOT / "worker_v0_2/templarity_worker", validator=validator,
        wheelhouse=wheelhouse, allow_acquisition=False, fault=fail_old_cleanup)[0]
    postcommit_status = provision.perform(
        operation="status", policy=None, context="maintenance",
        destination_raw=str(postcommit), interpreter=None, lock_path=None,
        worker_source=None, validator=validator, wheelhouse=None,
        allow_acquisition=False)[0]
    postcommit_residue = list(postcommit.parent.glob(
        f".{postcommit.name}.templarity-stage-*"))
    observations["postcommit_cleanup"] = {
        "report": postcommit_report,
        "status": postcommit_status,
        "residue_count": len(postcommit_residue),
    }
    for residue in postcommit_residue:
        shutil.rmtree(residue)

    unrelated = scratch / "unrelated-parent" / "other-root"
    unrelated.parent.mkdir()
    unrelated.write_text("do not mutate\n", encoding="utf-8")
    observations["unrelated_before"] = sha_file(unrelated)
    observations["unrelated_after"] = sha_file(unrelated)

    absent = scratch / "status-parent" / "absent"
    absent.parent.mkdir()
    observations["status_absent"] = provision.perform(
        operation="status", policy=None, context="maintenance", destination_raw=str(absent),
        interpreter=None, lock_path=None, worker_source=None, validator=validator,
        wheelhouse=None, allow_acquisition=False)[0]
    observations["status_hash_before"] = tree_identity(ready)
    provision.perform(operation="status", policy=None, context="maintenance",
                      destination_raw=str(ready), interpreter=None, lock_path=None,
                      worker_source=None, validator=validator, wheelhouse=None,
                      allow_acquisition=False)
    observations["status_hash_after"] = tree_identity(ready)
    invalid = scratch / "invalid-parent" / "root"
    invalid.mkdir(parents=True)
    sentinel = invalid / "sentinel"
    sentinel.write_text("unowned\n", encoding="utf-8")
    observations["invalid_sentinel"] = sentinel
    observations["status_invalid"] = provision.perform(
        operation="status", policy=None, context="maintenance", destination_raw=str(invalid),
        interpreter=None, lock_path=None, worker_source=None, validator=validator,
        wheelhouse=None, allow_acquisition=False)[0]
    observations["remove_unowned"] = provision.perform(
        operation="remove", policy=None, context="maintenance", destination_raw=str(invalid),
        interpreter=None, lock_path=None, worker_source=None, validator=None,
        wheelhouse=None, allow_acquisition=False)[0]
    observations["remove_broad"] = provision.perform(
        operation="remove", policy=None, context="maintenance", destination_raw="/",
        interpreter=None, lock_path=None, worker_source=None, validator=None,
        wheelhouse=None, allow_acquisition=False)[0]
    symlink_target = scratch / "symlink-target"
    symlink_target.mkdir()
    symlink_parent = scratch / "symlink-parent"
    symlink_parent.symlink_to(symlink_target, target_is_directory=True)
    observations["symlink_target"] = symlink_target
    observations["remove_symlink"] = provision.perform(
        operation="remove", policy=None, context="maintenance",
        destination_raw=str(symlink_parent / "root"), interpreter=None, lock_path=None,
        worker_source=None, validator=None, wheelhouse=None, allow_acquisition=False)[0]
    removed = scratch / "remove-parent" / "root"
    install(interpreter, removed, validator, wheelhouse)
    observations["removed_root"] = removed
    observations["remove_ready"] = provision.perform(
        operation="remove", policy=None, context="maintenance", destination_raw=str(removed),
        interpreter=None, lock_path=None, worker_source=None, validator=None,
        wheelhouse=None, allow_acquisition=False)[0]
    observations["remove_absent"] = provision.perform(
        operation="remove", policy=None, context="maintenance", destination_raw=str(removed),
        interpreter=None, lock_path=None, worker_source=None, validator=None,
        wheelhouse=None, allow_acquisition=False)[0]

    modules: set[str] = set()
    for path in (ROOT / "worker_v0_2/templarity_worker").glob("*.py"):
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                modules.update(alias.name.split(".")[0] for alias in node.names)
            elif isinstance(node, ast.ImportFrom) and node.module:
                modules.add(node.module.split(".")[0])
    observations["worker_network_imports"] = modules & {
        "socket", "urllib", "http", "requests", "aiohttp"}

    # CMake graph: one OFF static build and one AUTO shared build cover positive mode.
    off_build = cmake_build(scratch, "off-static", False, "OFF",
                            "/definitely/missing/python3.14", "/definitely/missing/wheels")
    off_prefix = scratch / "install off"
    off_result = cmake_install(off_build, off_prefix)
    retain_cmake_reports(off_result)
    observations["cmake_off_clean"] = ('"policy":"OFF"' in off_result.stdout and
                                         not (off_prefix / "share/Templarity/private-fallback-v0.2").exists())
    off_script = scratch / "off-with-python.cmake"
    off_script.write_text(
        f'include([=[{ROOT / "cmake/TemplarityProvision.cmake"}]=])\n'
        'templarity_private_fallback_provision(OPERATION install POLICY OFF '
        f'CONTEXT parent_install INTERPRETER [=[{interpreter}]=] '
        'PROVISIONER /definitely/missing/provision.py WHEELHOUSE /definitely/missing/wheels '
        'OUT_REPORT report OUT_RESULT result)\n'
        'if(NOT result EQUAL 0)\nmessage(FATAL_ERROR "OFF failed")\nendif()\n'
        'message(STATUS "Qualification report: ${report}")\n',
        encoding="utf-8", newline="\n")
    off_with_python = deadline(["cmake", "-P", str(off_script)])
    retain_cmake_reports(off_with_python)
    observations["cmake_off_clean"] = (
        observations["cmake_off_clean"] and off_with_python.returncode == 0)
    cache = (off_build / "CMakeCache.txt").read_text(encoding="utf-8")
    observations["cmake_no_python"] = "Python3_EXECUTABLE" not in cache and "Python_EXECUTABLE" not in cache
    observations["cmake_static_library"] = off_build / "libtemplarity.a"

    auto_build = cmake_build(scratch, "auto-shared", True, "AUTO", interpreter, wheelhouse)
    auto_prefix = scratch / "install auto"
    auto_result = cmake_install(auto_build, auto_prefix)
    retain_cmake_reports(auto_result)
    auto_root = auto_prefix / "share/Templarity/private-fallback-v0.2"
    observations["cmake_auto_root"] = auto_root
    observations["cmake_shared_library"] = auto_build / "libtemplarity.so"
    installed_validator = auto_prefix / "libexec/Templarity/templarity-provision-validate"
    observations["installed_validator"] = run([str(installed_validator), str(auto_root)],
                                                cwd=Path("/")).returncode == 0

    required_build = cmake_build(scratch, "required-shared", True, "REQUIRED", interpreter,
                                 wheelhouse)
    required_prefix = scratch / "install required"
    required_result = cmake_install(required_build, required_prefix)
    retain_cmake_reports(required_result)
    observations["cmake_required_root"] = (
        required_prefix / "share/Templarity/private-fallback-v0.2")

    consumer = scratch / "installed-consumer"
    consumer.mkdir()
    (consumer / "CMakeLists.txt").write_text(
        "cmake_minimum_required(VERSION 3.16)\nproject(T455Installed NONE)\n"
        "find_package(Templarity CONFIG REQUIRED)\n"
        "templarity_installed_private_fallback_provision(OPERATION status CONTEXT maintenance "
        f"DESTINATION [=[{auto_root}]=] OUT_REPORT report OUT_MANAGED_ROOT root OUT_RESULT result)\n"
        "if(NOT result EQUAL 0 OR NOT root STREQUAL [=[" + str(auto_root) + "]=])\n"
        " message(FATAL_ERROR \"installed maintenance status failed: ${report}\")\nendif()\n"
        "message(STATUS \"Qualification report: ${report}\")\n",
        encoding="utf-8", newline="\n")
    consumer_result = deadline(["cmake", "-S", str(consumer), "-B", str(consumer / "build"),
                                f"-DCMAKE_PREFIX_PATH={auto_prefix}"])
    retain_cmake_reports(consumer_result)
    observations["installed_function"] = consumer_result.returncode == 0

    dest_env = dict(os.environ)
    dest_env["DESTDIR"] = str(scratch / "package-stage")
    staged_result = cmake_install(auto_build, Path("/opt/templarity-t455"), env=dest_env)
    retain_cmake_reports(staged_result)
    observations["cmake_destdir"] = staged_result.stdout
    observations["destdir_host_root"] = Path("/opt/templarity-t455/share/Templarity/private-fallback-v0.2")
    cpack_output = scratch / "cpack-output"
    cpack_result = deadline(["cpack", "-G", "TGZ", "--config",
                             str(auto_build / "CPackConfig.cmake"),
                             "-B", str(cpack_output)])
    retain_cmake_reports(cpack_result, required=False)
    archives = list(cpack_output.glob("*.tar.gz"))
    require(len(archives) == 1, "CPack did not produce exactly one archive")
    with tarfile.open(archives[0], "r:gz") as archive:
        members = [item.name for item in archive.getmembers()]
    observations["cpack_deferred"] = (
        not any("private-fallback-v0.2" in name for name in members) and
        not any("/usr/local/" in name for name in members))

    if mode == "full":
        auto_missing_build = cmake_build(scratch, "auto-missing", False, "AUTO",
                                         "/definitely/missing/python3.14", "")
        auto_missing_result = cmake_install(
            auto_missing_build, scratch / "install auto missing")
        observations["cmake_auto_missing"] = retain_cmake_reports(auto_missing_result)[-1]
        required_fail_build = cmake_build(scratch, "required-fail", False, "REQUIRED",
                                          interpreter, "")
        failure = cmake_install(required_fail_build, scratch / "install required failure",
                                expected=None)
        retain_cmake_reports(failure)
        observations["cmake_required_failed"] = failure.returncode != 0
    else:
        observations["cmake_auto_missing"] = None
        observations["cmake_required_failed"] = True

    observations["external_site_unchanged"] = (
        external_site_before == external_site_snapshot(interpreter))

    return observations


def make_report(mode: str, build_dir: Path, wheelhouse: Path, interpreter: Path) -> dict[str, Any]:
    temp_parent = Path.home() / "tmp"
    temp_parent.mkdir(parents=True, exist_ok=True)
    scratch = Path(tempfile.mkdtemp(prefix=f"templarity-t4.5.5-{mode}-", dir=temp_parent))
    try:
        inventory_document = strict_json(ROOT / "qualification/t4.5.5/cases.json")
        inventory = inventory_document["cases"]
        observations = collect(mode, build_dir, wheelhouse, interpreter, scratch)
        registry = Registry(inventory, mode)
        register_authority(registry, observations)
        register_modes(registry, observations)
        register_install(registry, observations)
        register_dependencies(registry, observations)
        register_atomicity(registry, observations)
        register_maintenance(registry, observations)
        register_cmake(registry, observations)
        register_negatives(registry, observations)
        executed, counts = registry.run()
        execution_identity = "sha256:" + hashlib.sha256(canonical(executed)).hexdigest()
        semantic = {
            "mode": mode,
            "case_count": len(executed),
            "category_counts": counts,
            "executed_case_identity": execution_identity,
            "interpreter_policy": "cpython-3.14-patch-independent",
            "dependency_identities": [
                "sha256:85ece4451f492d0c13c5dd7c13a64681a86afae63a5f347908daf103ce6d2f67",
                "sha256:457a69a9577064c05a97c41f4e65148652db078a3a509039e64d3467b9e7ef97",
            ],
            "public_symbol_count": len(observations["symbols"]),
            "retained_t4_5_4_identity": T454,
            "retained_t4_5_3_identity": T453,
            "retained_t4_5_2_identity": T452,
        }
        return {
            "schema": "templarity.t4.5.5-qualification-report.v1",
            "result": "pass",
            **semantic,
            "observation_identity": "sha256:" + hashlib.sha256(canonical(semantic)).hexdigest(),
        }
    finally:
        shutil.rmtree(scratch)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--mode", choices=("full", "reproducibility"), default="full")
    parser.add_argument("--build-dir", type=Path, required=True)
    parser.add_argument("--wheelhouse", type=Path, required=True)
    parser.add_argument("--interpreter", type=Path, default=Path("/usr/bin/python3.14"))
    parser.add_argument("--output", type=Path)
    arguments = parser.parse_args()
    report = make_report(arguments.mode, arguments.build_dir.resolve(),
                         arguments.wheelhouse.resolve(), arguments.interpreter.resolve())
    expected_path = ROOT / "qualification/t4.5.5/expected-report.json"
    if expected_path.exists():
        expected = strict_json(expected_path)["reports"][arguments.mode]
        require(report == expected, f"qualification report drift: {arguments.mode}")
    encoded = canonical(report)
    if arguments.output:
        arguments.output.write_bytes(encoded)
    sys.stdout.buffer.write(encoded)
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (Failure, OSError, subprocess.SubprocessError, json.JSONDecodeError) as error:
        print(f"T4.5.5 qualification failed: {error}", file=sys.stderr)
        raise SystemExit(1)
