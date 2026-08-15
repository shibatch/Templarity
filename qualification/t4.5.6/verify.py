#!/usr/bin/env python3
"""Execution-backed T4.5.6 fallback support-matrix qualification."""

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
import platform
import shutil
import subprocess
import sys
import tempfile
from typing import Any, Callable


ROOT = Path(__file__).resolve().parents[2]
T451 = "sha256:6c02e3ba74cebff18b8883dac7cb0d20b9fe5a70daf9e398d191f1b65e80f5a2"
T452 = "sha256:552ec163100e5f4ea026035a8388bdb1180ad480ec87efa1d4ad958938c38aca"
T453 = "sha256:22e19d5f5b39a3ff3a4740523f3d1da3962c00ee095f9c6fafdc6cce1658b7a3"
T454 = "sha256:dd3fe2d12311e4b0aa63065ce4e57b0e787a07a498c75d79ebfc3c066d5a84bc"
T455 = "sha256:e846b69b793555be1559571719bd34b67811006ad07ffe107f0de8bf13775907"
T455_REVISION = "fa1ea734d906f4e06a6a9da8074c317e1a0336c4"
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


def canonical(value: Any) -> bytes:
    return (json.dumps(value, ensure_ascii=False, sort_keys=True,
                       separators=(",", ":")) + "\n").encode()


def sha_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load_module(name: str, path: Path) -> Any:
    spec = importlib.util.spec_from_file_location(name, path)
    require(spec is not None and spec.loader is not None, f"cannot load {path}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def authenticate_manifest(relative: str, expected: str | None = None) -> str:
    manifest = strict_json(ROOT / relative)
    identity = bytearray()
    require([item["path"] for item in manifest["artifacts"]] ==
            sorted(item["path"] for item in manifest["artifacts"]),
            f"artifact order drift: {relative}")
    for item in manifest["artifacts"]:
        data = (ROOT / item["path"]).read_bytes()
        require(len(data) == item["bytes"] and hashlib.sha256(data).hexdigest() == item["sha256"],
                f"artifact identity drift: {item['path']}")
        identity.extend(b"artifact\0" + item["path"].encode() + b"\0" +
                        str(item["bytes"]).encode() + b"\0" + item["sha256"].encode() + b"\n")
    for item in manifest.get("retained_roots", []):
        data = (ROOT / item["path"]).read_bytes()
        require(len(data) == item["bytes"] and hashlib.sha256(data).hexdigest() == item["sha256"],
                f"retained root drift: {item['path']}")
        identity.extend(b"retained\0" + item["name"].encode() + b"\0" + item["path"].encode() +
                        b"\0" + str(item["bytes"]).encode() + b"\0" + item["sha256"].encode())
        if "contract_identity" in item:
            identity.extend(b"\0" + item["contract_identity"].encode())
        identity.extend(b"\n")
    result = "sha256:" + hashlib.sha256(identity).hexdigest()
    require(result == manifest["contract_identity"], f"manifest identity drift: {relative}")
    if expected:
        require(result == expected, f"unexpected identity: {relative}")
    return result


def authenticate_git_predecessor() -> str:
    path = "contracts/t4.5.5/implementation-manifest.json"
    data = subprocess.check_output(["git", "show", f"{T455_REVISION}:{path}"], cwd=ROOT)
    manifest = json.loads(data, object_pairs_hook=strict_pairs)
    identity = bytearray()
    for item in manifest["artifacts"]:
        artifact = subprocess.check_output(
            ["git", "show", f"{T455_REVISION}:{item['path']}"], cwd=ROOT)
        require(len(artifact) == item["bytes"] and
                hashlib.sha256(artifact).hexdigest() == item["sha256"],
                f"historical artifact drift: {item['path']}")
        identity.extend(b"artifact\0" + item["path"].encode() + b"\0" +
                        str(item["bytes"]).encode() + b"\0" + item["sha256"].encode() + b"\n")
    for item in manifest["retained_roots"]:
        artifact = subprocess.check_output(
            ["git", "show", f"{T455_REVISION}:{item['path']}"], cwd=ROOT)
        require(len(artifact) == item["bytes"] and
                hashlib.sha256(artifact).hexdigest() == item["sha256"],
                f"historical retained drift: {item['path']}")
        identity.extend(b"retained\0" + item["name"].encode() + b"\0" + item["path"].encode() +
                        b"\0" + str(item["bytes"]).encode() + b"\0" + item["sha256"].encode() +
                        b"\0" + item["contract_identity"].encode() + b"\n")
    result = "sha256:" + hashlib.sha256(identity).hexdigest()
    require(result == manifest["contract_identity"] == T455, "T4.5.5 predecessor drift")
    return result


def authenticate_git_manifest(relative: str, revision: str, expected: str) -> str:
    data = subprocess.check_output(["git", "show", f"{revision}:{relative}"], cwd=ROOT)
    manifest = json.loads(data, object_pairs_hook=strict_pairs)
    identity = bytearray()
    for item in manifest["artifacts"]:
        artifact = subprocess.check_output(
            ["git", "show", f"{revision}:{item['path']}"], cwd=ROOT)
        require(len(artifact) == item["bytes"] and
                hashlib.sha256(artifact).hexdigest() == item["sha256"],
                f"historical artifact drift: {item['path']}")
        identity.extend(b"artifact\0" + item["path"].encode() + b"\0" +
                        str(item["bytes"]).encode() + b"\0" + item["sha256"].encode() + b"\n")
    for item in manifest.get("retained_roots", []):
        artifact = subprocess.check_output(
            ["git", "show", f"{revision}:{item['path']}"], cwd=ROOT)
        require(len(artifact) == item["bytes"] and
                hashlib.sha256(artifact).hexdigest() == item["sha256"],
                f"historical retained drift: {item['path']}")
        identity.extend(b"retained\0" + item["name"].encode() + b"\0" + item["path"].encode() +
                        b"\0" + str(item["bytes"]).encode() + b"\0" + item["sha256"].encode())
        if "contract_identity" in item:
            identity.extend(b"\0" + item["contract_identity"].encode())
        identity.extend(b"\n")
    result = "sha256:" + hashlib.sha256(identity).hexdigest()
    require(result == manifest["contract_identity"] == expected,
            f"historical manifest drift: {relative}")
    return result


def authenticate_t451() -> str:
    manifest = strict_json(ROOT / "qualification/t4.5.1/evidence-manifest.json")
    identity = bytearray()
    for item in manifest["artifacts"]:
        data = (ROOT / item["path"]).read_bytes()
        require(len(data) == item["bytes"] and hashlib.sha256(data).hexdigest() == item["sha256"],
                f"T4.5.1 artifact drift: {item['path']}")
        identity.extend(b"artifact\0" + item["path"].encode() + b"\0" +
                        str(item["bytes"]).encode() + b"\0" + item["sha256"].encode() + b"\n")
    for item in manifest["retained_roots"]:
        data = (ROOT / item["path"]).read_bytes()
        require(len(data) == item["bytes"] and hashlib.sha256(data).hexdigest() == item["sha256"],
                f"T4.5.1 retained root drift: {item['path']}")
        identity.extend(b"retained\0" + item["name"].encode() + b"\0" + item["path"].encode() +
                        b"\0" + str(item["bytes"]).encode() + b"\0" + item["sha256"].encode() + b"\n")
    result = "sha256:" + hashlib.sha256(identity).hexdigest()
    require(result == manifest["evidence_identity"] == T451, "T4.5.1 evidence identity drift")
    return result


def exported_symbols(library: Path) -> set[str]:
    output = subprocess.check_output(["nm", "-D", "--defined-only", str(library)], text=True)
    return {line.split()[-1].split("@@", 1)[0] for line in output.splitlines()
            if line.split() and line.split()[-1].startswith("templarity")}


def run(command: list[str | Path], *, expected: int = 0, cwd: Path = ROOT,
        env: dict[str, str] | None = None, timeout: int = 180) -> subprocess.CompletedProcess[str]:
    result = subprocess.run([str(item) for item in command], cwd=cwd, env=env,
                            text=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                            timeout=timeout, check=False)
    require(result.returncode == expected,
            f"command returned {result.returncode}, expected {expected}: {command}\n"
            f"stdout={result.stdout}\nstderr={result.stderr}")
    return result


class Registry:
    def __init__(self, inventory: list[dict[str, Any]], mode: str) -> None:
        self.inventory = inventory
        self.mode = mode
        self.functions: dict[str, Callable[[], None]] = {}

    def add(self, case_id: str, function: Callable[[], None]) -> None:
        require(case_id not in self.functions, f"duplicate registration: {case_id}")
        self.functions[case_id] = function

    def execute(self) -> tuple[list[str], dict[str, int]]:
        declared = [item["id"] for item in self.inventory]
        require(len(declared) == len(set(declared)), "duplicate inventory ID")
        require(set(declared) == set(self.functions), "inventory registration mismatch")
        selected = [item for item in self.inventory
                    if self.mode == "full" or item["reproducible"]]
        counts: Counter[str] = Counter()
        executed: list[str] = []
        for item in selected:
            self.functions[item["id"]]()
            executed.append(item["id"])
            counts[item["group"]] += 1
        return executed, dict(sorted(counts.items()))


def wheel_for(lock: dict[str, Any], minor: int, name: str) -> dict[str, Any]:
    cell = next(item for item in lock["cells"] if item["minor"] == minor)
    return next(item for item in cell["dependencies"] if item["name"] == name)


def authenticate_wheel(path: Path, item: dict[str, Any]) -> None:
    require(path.is_file() and not path.is_symlink(), f"missing wheel: {path.name}")
    require(path.stat().st_size == item["bytes"] and sha_file(path) == item["sha256"],
            f"wheel identity mismatch: {path.name}")


def environment_surface(root: Path) -> None:
    contract = strict_json(ROOT / "contracts/t4.5.2/environment.json")
    source = r'''
import json
from templarity_worker.engine import make_environment
e=make_environment({
"raw_context_json":1048576,"json_depth":64,"json_nodes":100000,"object_members":16384,
"object_members_total":65536,"array_items":65536,"array_items_total":99994,"object_key":1024,
"string_value":262144,"number_token":768,"operation_id":256,"tokenizer_identity":512,
"continuation_field_name":1024,"template_source":524288,"template_member_name":256,
"template_members":64,"template_sources_total":2097152,"template_ast_nodes":200000,
"include_inheritance_depth":32,"loop_iterations":100000,"range_items":100000,
"macro_template_recursion":128,"generation_regions":8192,"rendered_utf8":8388608,
"diagnostic_utf8":4096,"operation_timeout":600000})
print(json.dumps({"globals":sorted(k for k in e.globals if not k.startswith("_templarity")),
"filters":sorted(e.filters),"tests":sorted(e.tests),"extensions":sorted(e.extensions)},separators=(",",":"),sort_keys=True))
'''
    value = json.loads(run([root / "bin/python", "-I", "-c", source], cwd=Path("/")).stdout)
    require(value["globals"] == contract["globals"], "global surface drift")
    require(value["filters"] == contract["filters"], "filter surface drift")
    require(value["tests"] == contract["tests"], "test surface drift")
    require(len(value["extensions"]) == 2 and
            any(name.endswith(".Generation") for name in value["extensions"]) and
            "jinja2.ext.LoopControlExtension" in value["extensions"],
            "extension surface drift")


def semantic_matrix(api_module: Any, library: Path, root: Path) -> int:
    api = api_module.Api(library, root)
    registry = api_module.Registry()
    try:
        api_module.register_render_and_errors(registry, api)
        for function in registry.cases.values():
            function()

        def success(source: str, context: Any, expected: str, **kwargs: Any) -> None:
            request, keep = api.make_request(
                source=source,
                context=json.dumps(context, ensure_ascii=False, separators=(",", ":")).encode(),
                **kwargs)
            operation_id = api_module.raw(request.operation_id)
            result, info = api.success(request, expected)
            require(api_module.raw(info.operation_id) == operation_id,
                    "success operation correlation drift")
            api.lib.templarity_v0_2_result_release(result)

        success("{{ value|upper }}:{{ value is string }}", {"value":"ab"}, "AB:True")
        success("{% for x in range(3) %}{{ loop.index }}={{ x }};{% endfor %}", {},
                "1=0;2=1;3=2;")
        success("{% macro m(x) %}[{{ x }}]{% endmacro %}{{ m('x') }}", {}, "[x]")
        success("{{ value|tojson }}", {"value":{"b":"雪","a":1}}, '{"b": "雪", "a": 1}')
        success("{{ a + b }}|{{ a / b }}|{{ a // b }}|{{ a % b }}",
                {"a":7,"b":2}, "9|3.5|3|1")
        success("{{ missing|default('fallback') }}", {}, "fallback")
        request, keep = api.make_request(source="{{ 1 / 0 }}")
        status, result, failure = api.invoke(request)
        require(status == api_module.INVOKE_LOGICAL and not result and failure,
                "correlated logical failure missing")
        info = api_module.FailureInfo()
        info.struct_size = api_module.C.sizeof(info)
        info.abi_version = 2
        require(api.lib.templarity_v0_2_logical_failure_get_info(
                    failure, api_module.C.byref(info)) == 0 and
                api_module.raw(info.operation_id) == api_module.raw(request.operation_id) and
                (info.category, info.detail) ==
                    (api_module.CATEGORIES["TemplateEvaluation"],
                     api_module.DETAILS["InvalidOperation"]),
                "failure operation correlation drift")
        api.lib.templarity_v0_2_logical_failure_release(failure)
        return len(registry.cases) + 7
    finally:
        api.release()


def make_pair_root(provision: Any, interpreter: Path, minor: int, jinja: dict[str, Any],
                   markup: dict[str, Any], artifacts: Path, scratch: Path) -> Path:
    root = scratch / f"pair-cpython3{minor}-jinja{jinja['version'].replace('.', '')}"
    run([interpreter, "-I", "-m", "venv", "--without-pip", root], timeout=60)
    site = provision.environment_site_packages(root)
    for item in (jinja, markup):
        path = artifacts / item["filename"]
        authenticate_wheel(path, item)
        provision.install_wheel(path, site)
    provision.install_worker(ROOT / "worker_v0_2/templarity_worker", site)
    dependencies = [{"name":"Jinja2","version":jinja["version"]},
                    {"name":"MarkupSafe","version":"3.0.3"}]
    provision.validate_imports(root, minor, dependencies)
    environment_surface(root)
    return root


def provision_cell(provision: Any, interpreter: Path, minor: int, lock: dict[str, Any],
                   artifacts: Path, validator: Path, scratch: Path) -> None:
    wheelhouse = scratch / f"wheelhouse-{minor}"
    wheelhouse.mkdir()
    for item in next(cell for cell in lock["cells"] if cell["minor"] == minor)["dependencies"]:
        source = artifacts / item["filename"]
        authenticate_wheel(source, item)
        os.link(source, wheelhouse / item["filename"])
    root = scratch / f"provisioned-{minor}"
    arguments = dict(
        context="maintenance", destination_raw=str(root), interpreter=interpreter,
        policy_path=ROOT / "contracts/t4.5.6/support-policy.json",
        lock_path=ROOT / "contracts/t4.5.6/release-lock.json",
        worker_source=ROOT / "worker_v0_2/templarity_worker", validator=validator,
        wheelhouse=wheelhouse, allow_acquisition=False)
    report, status = provision.perform(operation="install", policy="REQUIRED", **arguments)
    require(status == 0 and report["outcome"] == "ready", f"install failed for 3.{minor}")
    if minor == 14:
        legacy = {
            "schema":"templarity.private-managed-fallback.v1", "managed_root":str(root),
            "interpreter":"cpython-3.14",
            "worker_distribution":"templarity-worker-v0-2==0.2.0",
            "worker_artifact_identity":"sha256:59a53f259b7db87690aaa863b1e32c29299880605e512a91f3f3c575bfc061af",
            "dependencies":["Jinja2==3.1.6","MarkupSafe==3.0.3"],
        }
        (root / ".templarity-managed-fallback.json").write_bytes(canonical(legacy))
    status_report, status = provision.perform(
        operation="status", policy=None, **{**arguments, "wheelhouse":None})
    require(status == 0 and status_report["outcome"] == "ready", "status failed")
    rebuild, status = provision.perform(operation="rebuild", policy=None, **arguments)
    require(status == 0 and rebuild["reason"] == "rebuilt", "rebuild failed")
    status_report, status = provision.perform(
        operation="status", policy=None, **{**arguments, "wheelhouse":None})
    require(status == 0 and status_report["outcome"] == "ready", "post-rebuild status failed")
    remove, status = provision.perform(
        operation="remove", policy=None, **{**arguments, "wheelhouse":None})
    require(status == 0 and remove["outcome"] == "removed" and not root.exists(),
            "remove failed")

    cmake_root = scratch / f"cmake-provisioned-{minor}"
    script = scratch / f"provision-{minor}.cmake"
    script.write_text(
        f'include([=[{ROOT / "cmake/TemplarityProvision.cmake"}]=])\n'
        'templarity_private_fallback_provision(\n'
        '  OPERATION install POLICY REQUIRED CONTEXT maintenance\n'
        f'  DESTINATION [=[{cmake_root}]=] INTERPRETER [=[{interpreter}]=]\n'
        f'  WHEELHOUSE [=[{wheelhouse}]=] PROVISIONER [=[{ROOT / "provisioning/provision.py"}]=]\n'
        f'  SUPPORT_POLICY [=[{ROOT / "contracts/t4.5.6/support-policy.json"}]=]\n'
        f'  LOCK [=[{ROOT / "contracts/t4.5.6/release-lock.json"}]=]\n'
        f'  WORKER_SOURCE [=[{ROOT / "worker_v0_2/templarity_worker"}]=]\n'
        f'  VALIDATOR [=[{validator}]=] OUT_RESULT result OUT_MANAGED_ROOT managed)\n'
        'if(NOT result EQUAL 0 OR NOT managed)\n'
        '  message(FATAL_ERROR "explicit interpreter was not provisioned")\n'
        'endif()\n', encoding="utf-8", newline="\n")
    run(["cmake", "-P", script], timeout=240)
    require(cmake_root.is_dir(), "CMake explicit provisioning did not publish root")
    shutil.rmtree(cmake_root)


def expect_policy_rejection(provision: Any, policy: dict[str, Any], scratch: Path) -> None:
    path = scratch / "mutated-policy.json"
    path.write_bytes(canonical(policy))
    try:
        verify_policy_evidence(policy)
    except Failure:
        return
    raise Failure("mutated support policy was accepted")


def verify_policy_evidence(policy: dict[str, Any]) -> None:
    """Bind the published range to executed evidence, not duplicated endpoints."""
    compatibility = strict_json(ROOT / "contracts/t4.5.6/compatibility-artifacts.json")
    environment = strict_json(ROOT / "qualification/t4.5.6/environment.json")
    inventory = strict_json(ROOT / "qualification/t4.5.6/cases.json")["cases"]
    platforms = policy["qualified_platforms"]
    lock = strict_json(ROOT / "contracts/t4.5.6/release-lock.json")
    wheel_floors = []
    for cell in lock["cells"]:
        markup = next(item for item in cell["dependencies"] if item["name"] == "MarkupSafe")
        for tag in markup["platform_tag"].split("."):
            fields = tag.split("_")
            if len(fields) >= 4 and fields[:2] == ["manylinux", "2"] and \
                    fields[2].isdigit():
                wheel_floors.append((2, int(fields[2])))
    require(wheel_floors, "release wheels do not expose a glibc ABI floor")
    wheel_floor = min(wheel_floors)
    require(len(platforms) == 1 and platforms[0]["cell"] == "linux-x86_64" and
            platforms[0]["platform_family"].lower() == environment["platform"]["family"].lower() and
            platforms[0]["architecture"] == environment["platform"]["architecture"] and
            platforms[0]["libc_family"] == "glibc" and
            platforms[0]["libc_minimum_version"] ==
                f"{wheel_floor[0]}.{wheel_floor[1]}",
            "platform policy lacks artifact-derived evidence")
    observed_minors = sorted(item["minor"] for item in environment["interpreters"])
    cpython = platforms[0]["cpython"]
    require(sorted(cpython["supported_minors"]) == observed_minors and
            cpython["threading_abi"] == "gil-enabled-standard-abi-only" and
            cpython["patch_equality"] is False and policy["kernel_release_equality"] is False,
            "interpreter policy lacks executed evidence")
    jinja_releases = [item["version"] for item in compatibility["Jinja2"]]
    markup_releases = [compatibility["MarkupSafe"]["version"]]
    dependencies = policy["dependency_support"]
    require(dependencies["pair_policy"] == "complete_cartesian_product" and
            dependencies["Jinja2"]["included_stable_releases"] == jinja_releases and
            dependencies["MarkupSafe"]["included_stable_releases"] == markup_releases and
            dependencies["Jinja2"]["range"] ==
                f">={jinja_releases[0]},<={jinja_releases[-1]}" and
            dependencies["MarkupSafe"]["range"] == f"=={markup_releases[0]}" and
            all(not item["yanked"] for item in compatibility["Jinja2"]) and
            compatibility["MarkupSafe"]["yanked"] is False,
            "dependency range lacks exact release evidence")
    expected_cells = {
        f"matrix-cpython3{minor}-jinja31{version.rsplit('.', 1)[1]}-markupsafe303"
        for minor in observed_minors for version in jinja_releases
    }
    declared_cells = {item["id"] for item in inventory if item["group"] == "matrix"}
    require(declared_cells == expected_cells, "dependency product lacks declared execution cells")


def make_report(mode: str, build: Path, artifacts: Path,
                interpreters: dict[int, Path], *, bootstrap: bool = False) -> dict[str, Any]:
    policy = strict_json(ROOT / "contracts/t4.5.6/support-policy.json")
    lock = strict_json(ROOT / "contracts/t4.5.6/release-lock.json")
    compatibility = strict_json(ROOT / "contracts/t4.5.6/compatibility-artifacts.json")
    environment = strict_json(ROOT / "qualification/t4.5.6/environment.json")
    inventory = strict_json(ROOT / "qualification/t4.5.6/cases.json")["cases"]
    provision = load_module("templarity_t456_provision", ROOT / "provisioning/provision.py")
    api_module = load_module("templarity_t454_api", ROOT / "qualification/t4.5.4/verify.py")
    library = build / "libtemplarity.so"
    validator = build / "templarity-provision-validate"
    require(library.is_file() and validator.is_file(), "shared build or validator is missing")
    require(set(interpreters) == {11, 12, 13, 14}, "exact interpreter minor set required")
    temp_parent = Path.home() / "tmp"
    temp_parent.mkdir(parents=True, exist_ok=True)
    scratch = Path(tempfile.mkdtemp(prefix=f"templarity-t4.5.6-{mode}-", dir=temp_parent))
    registry = Registry(inventory, mode)
    matrix_observations = 32
    matrix_roots: dict[tuple[int, str], Path] = {}
    try:
        def support_policy_authority() -> None:
            require(provision.verify_support_policy(
                ROOT / "contracts/t4.5.6/support-policy.json") == policy,
                "support policy rejected")
            verify_policy_evidence(policy)
        registry.add("authority-support-policy", support_policy_authority)
        registry.add("authority-compatibility-artifacts", lambda: require(
            [item["version"] for item in compatibility["Jinja2"]] ==
            policy["dependency_support"]["Jinja2"]["included_stable_releases"] and
            all(not item["yanked"] for item in compatibility["Jinja2"]),
            "compatibility artifact coverage drift"))
        registry.add("authority-release-lock", lambda: require(
            provision.verify_lock(ROOT / "contracts/t4.5.6/release-lock.json",
                                  ROOT / "worker_v0_2/templarity_worker", policy) == lock,
            "release lock rejected"))

        def check_environment() -> None:
            for item in environment["interpreters"]:
                executable = interpreters[item["minor"]]
                probe = provision.probe_interpreter(executable)
                require(f"{probe['major']}.{probe['minor']}.{probe['patch']}" == item["patch"],
                        "interpreter patch observation drift")
                require(executable.stat().st_size == item["executable_bytes"] and
                        sha_file(executable) == item["executable_sha256"],
                        "interpreter executable identity drift")
            require(environment["platform"]["family"] == "Linux" and
                    environment["platform"]["architecture"] == "x86_64",
                    "platform observation drift")
            os_release = platform.freedesktop_os_release()
            libc_package = run(
                ["dpkg-query", "-W", "-f", "${Version}", "libc6"]).stdout
            require(os_release["ID"] == environment["platform"]["distribution_id"] and
                    os_release["VERSION_ID"] == environment["platform"]["distribution_version"] and
                    os_release["PRETTY_NAME"] == environment["platform"]["distribution"] and
                    platform.machine() == environment["platform"]["architecture"] and
                    environment["platform"]["libc"] == "glibc " + libc_package and
                    os.uname().release ==
                        environment["platform"]["kernel_release_observed_not_selected"],
                    "exact platform observation drift")
        registry.add("authority-environment", check_environment)
        registry.add("authority-implementation-manifest", lambda: require(
            bootstrap or authenticate_manifest("contracts/t4.5.6/implementation-manifest.json"),
            "implementation manifest drift"))
        registry.add("authority-evidence-manifest", lambda: require(
            bootstrap or authenticate_manifest("qualification/t4.5.6/evidence-manifest.json"),
            "evidence manifest drift"))
        registry.add("authority-t455-predecessor", lambda: require(
            authenticate_git_predecessor() == T455, "T4.5.5 predecessor drift"))
        registry.add("authority-t454-retained", lambda: require(
            authenticate_git_manifest("contracts/t4.5.4/implementation-manifest.json",
                                      "672ea709c1bd38fb2492ea67b2baaf4d40f4b955", T454) == T454,
            "T4.5.4 drift"))
        registry.add("authority-t453-retained", lambda: require(
            authenticate_manifest("contracts/t4.5.3/contract-manifest.json", T453) == T453,
            "T4.5.3 drift"))
        registry.add("authority-t452-retained", lambda: require(
            authenticate_manifest("contracts/t4.5.2/contract-manifest.json", T452) == T452,
            "T4.5.2 drift"))
        registry.add("authority-t451-retained", lambda: require(
            authenticate_t451() == T451,
            "T4.5.1 drift"))
        def section19() -> None:
            plan = (ROOT / "doc/PROJECT_PLAN.md").read_bytes()
            require(hashlib.sha256(plan[plan.index(b"## 19."):]).hexdigest() == SECTION19,
                    "Section 19 drift")
        registry.add("authority-section19", section19)
        registry.add("authority-public-symbols", lambda: require(
            exported_symbols(library) == EXPECTED_SYMBOLS and len(EXPECTED_SYMBOLS) == 25,
            "public symbol drift"))

        for minor in (11, 12, 13, 14):
            registry.add(f"provision-linux-x86_64-cpython3{minor}",
                         lambda minor=minor: provision_cell(
                             provision, interpreters[minor], minor, lock, artifacts,
                             validator, scratch))
            markup = wheel_for(lock, minor, "MarkupSafe")
            for jinja in compatibility["Jinja2"]:
                patch = jinja["version"].split(".")[-1]
                case_id = f"matrix-cpython3{minor}-jinja31{patch}-markupsafe303"

                def matrix(minor: int = minor, jinja: dict[str, Any] = jinja,
                           markup: dict[str, Any] = markup) -> None:
                    root = make_pair_root(provision, interpreters[minor], minor, jinja,
                                          markup, artifacts, scratch)
                    matrix_roots[(minor, jinja["version"])] = root
                    require(semantic_matrix(api_module, library, root) == matrix_observations,
                            "semantic observation count drift")
                registry.add(case_id, matrix)

        def mutated(change: Callable[[dict[str, Any]], None]) -> None:
            value = copy.deepcopy(policy)
            change(value)
            expect_policy_rejection(provision, value, scratch)

        registry.add("negative-unexecuted-platform", lambda: mutated(
            lambda value: value["qualified_platforms"].append(copy.deepcopy(value["qualified_platforms"][0]))))
        registry.add("negative-unexecuted-cpython-minor", lambda: mutated(
            lambda value: value["qualified_platforms"][0]["cpython"]["supported_minors"].append(15)))

        def unsupported_interpreters() -> None:
            variants = (
                ("cpython310", "cpython", 3, 10, 9, "final", False,
                 "cpython-310-x86_64-linux-gnu"),
                ("pypy314", "pypy", 3, 14, 4, "final", False,
                 "pypy314-x86_64-linux-gnu"),
                ("cpython314rc", "cpython", 3, 14, 0, "candidate", False,
                 "cpython-314-x86_64-linux-gnu"),
                ("cpython314t", "cpython", 3, 14, 4, "final", True,
                 "cpython-314t-x86_64-linux-gnu"),
            )
            for name, implementation, major, minor, patch, releaselevel, gil_disabled, soabi in variants:
                fake = scratch / name
                fake.write_text(
                    "#!/bin/sh\n"
                    "printf '%s\\n' '" + json.dumps({
                        "implementation":implementation, "major":major, "minor":minor,
                        "patch":patch, "releaselevel":releaselevel, "platform":"linux",
                        "architecture":"x86_64", "libc":"glibc", "libc_version":"2.43",
                        "gil_disabled":gil_disabled, "soabi":soabi,
                    }, sort_keys=True, separators=(",", ":")) + "'\n",
                    encoding="utf-8", newline="\n")
                fake.chmod(0o700)
                destination = scratch / f"unsupported-{name}"
                phases: list[str] = []
                report, status = provision.perform(
                    operation="install", policy="REQUIRED", context="maintenance",
                    destination_raw=str(destination), interpreter=fake,
                    policy_path=ROOT / "contracts/t4.5.6/support-policy.json",
                    lock_path=ROOT / "contracts/t4.5.6/release-lock.json",
                    worker_source=ROOT / "worker_v0_2/templarity_worker",
                    validator=validator, wheelhouse=artifacts, allow_acquisition=False,
                    fault=phases.append)
                require(status == 1 and report["reason"] == "unqualified_interpreter" and
                        phases == ["destination_validation"] and not destination.exists(),
                        f"unsupported interpreter reached staging: {name}")
                auto_destination = scratch / f"unsupported-auto-{name}"
                report, status = provision.perform(
                    operation="install", policy="AUTO", context="parent_install",
                    destination_raw=str(auto_destination), interpreter=fake,
                    policy_path=ROOT / "contracts/t4.5.6/support-policy.json",
                    lock_path=ROOT / "contracts/t4.5.6/release-lock.json",
                    worker_source=ROOT / "worker_v0_2/templarity_worker",
                    validator=validator, wheelhouse=artifacts, allow_acquisition=False)
                require(status == 0 and report["outcome"] == "native_only" and
                        report["reason"] == "unqualified_interpreter" and
                        not auto_destination.exists(),
                        f"AUTO did not preserve native-only use: {name}")
        registry.add("negative-unsupported-interpreters", unsupported_interpreters)

        def glibc_floor() -> None:
            def fake(version: str) -> Path:
                path = scratch / f"glibc-{version.replace('.', '-')}"
                path.write_text(
                    "#!/bin/sh\n"
                    "printf '%s\\n' '" + json.dumps({
                        "implementation":"cpython", "major":3, "minor":14,
                        "patch":4, "releaselevel":"final", "platform":"linux",
                        "architecture":"x86_64", "libc":"glibc", "libc_version":version,
                        "gil_disabled":False, "soabi":"cpython-314-x86_64-linux-gnu",
                    }, sort_keys=True, separators=(",", ":")) + "'\n",
                    encoding="utf-8", newline="\n")
                path.chmod(0o700)
                return path
            try:
                provision.probe_interpreter(fake("2.16"))
            except provision.ProvisionError:
                pass
            else:
                raise Failure("glibc 2.16 was accepted")
            require(provision.probe_interpreter(fake("2.17"))["libc_version"] == "2.17",
                    "glibc 2.17 was rejected")
            mutated_policy = copy.deepcopy(policy)
            mutated_policy["qualified_platforms"][0]["libc_minimum_version"] = "2.16"
            expect_policy_rejection(provision, mutated_policy, scratch)
            lock_rejected(lambda value: value["platform"].__setitem__(
                "minimum_libc_version", "2.16"))
        registry.add("negative-glibc-floor", glibc_floor)

        registry.add("negative-cpython-patch-equality", lambda: mutated(
            lambda value: value["qualified_platforms"][0]["cpython"].__setitem__("patch_equality", True)))
        registry.add("negative-kernel-patch-equality", lambda: mutated(
            lambda value: value.__setitem__("kernel_release_equality", True)))
        registry.add("negative-jinja-range-widening", lambda: mutated(
            lambda value: value["dependency_support"]["Jinja2"].__setitem__("range", ">=3.1.0,<=3.1.7")))
        registry.add("negative-markupsafe-range-widening", lambda: mutated(
            lambda value: value["dependency_support"]["MarkupSafe"].__setitem__("range", ">=3.0.2,<=3.0.3")))
        registry.add("negative-interior-release-removed", lambda: mutated(
            lambda value: value["dependency_support"]["Jinja2"]["included_stable_releases"].remove("3.1.3")))
        registry.add("negative-unqualified-pair", lambda: mutated(
            lambda value: value["dependency_support"]["MarkupSafe"]["included_stable_releases"].append("3.0.2")))

        def lock_rejected(change: Callable[[dict[str, Any]], None]) -> None:
            value = copy.deepcopy(lock)
            change(value)
            path = scratch / "mutated-lock.json"
            path.write_bytes(canonical(value))
            try:
                provision.verify_lock(path, ROOT / "worker_v0_2/templarity_worker", policy)
            except provision.ProvisionError:
                return
            raise Failure("mutated release lock was accepted")
        registry.add("negative-wrong-wheel-tag", lambda: lock_rejected(
            lambda value: value["cells"][0]["dependencies"][1].__setitem__("python_tag", "cp312")))
        registry.add("negative-wheel-filename", lambda: lock_rejected(
            lambda value: value["cells"][0]["dependencies"][1].__setitem__("filename", "wrong.whl")))

        def wheel_mismatch(field: str, value: Any) -> None:
            item = copy.deepcopy(wheel_for(lock, 14, "MarkupSafe"))
            item[field] = value
            try:
                authenticate_wheel(artifacts / wheel_for(lock, 14, "MarkupSafe")["filename"], item)
            except Failure:
                return
            raise Failure(f"wheel {field} mismatch accepted")
        registry.add("negative-wheel-hash", lambda: wheel_mismatch("sha256", "0" * 64))
        registry.add("negative-wheel-byte-count", lambda: wheel_mismatch("bytes", 1))
        registry.add("negative-wheel-url", lambda: lock_rejected(
            lambda value: value["cells"][0]["dependencies"][0].__setitem__(
                "acquisition_url", "https://pypi.org/simple/Jinja2/latest")))
        registry.add("negative-wheel-distribution", lambda: lock_rejected(
            lambda value: value["cells"][0]["dependencies"][0].__setitem__("name", "Other")))
        source = (ROOT / "provisioning/provision.py").read_text()
        registry.add("negative-latest-index-resolver", lambda: require(
            all(token not in source for token in ("pip install", "ensurepip", "packaging.version",
                                                   "pypi.org/simple", "latest compatible")),
            "resolver or package index entered provisioning"))
        def forbidden_distributions() -> None:
            root = matrix_roots[(14, "3.1.6")]
            site = provision.environment_site_packages(root)
            dependencies = [{"name":"Jinja2", "version":"3.1.6"},
                            {"name":"MarkupSafe", "version":"3.0.3"}]
            for name in ("pip", "setuptools", "Transformers", "tokenizers"):
                normalized = name.lower().replace("-", "_")
                module = site / f"{normalized}.py"
                distribution = site / f"{normalized}-0.dist-info"
                module.write_text("\n", encoding="utf-8")
                distribution.mkdir()
                (distribution / "METADATA").write_text(
                    f"Metadata-Version: 2.4\nName: {name}\nVersion: 0\n",
                    encoding="utf-8", newline="\n")
                try:
                    provision.validate_imports(root, 14, dependencies)
                except provision.ProvisionError:
                    pass
                else:
                    raise Failure(f"forbidden environment content accepted: {name}")
                finally:
                    module.unlink()
                    shutil.rmtree(distribution)
        registry.add("negative-forbidden-distributions", forbidden_distributions)

        def user_global_site() -> None:
            root = matrix_roots[(14, "3.1.6")]
            dependencies = [{"name":"Jinja2", "version":"3.1.6"},
                            {"name":"MarkupSafe", "version":"3.0.3"}]
            original = provision.run_checked
            def mutate(*args: Any, **kwargs: Any) -> Any:
                result = original(*args, **kwargs)
                value = json.loads(result.stdout)
                value["user_site"] = True
                value["external_site_paths"] = ["/outside/global/site-packages"]
                return subprocess.CompletedProcess(result.args, result.returncode,
                                                   canonical(value), result.stderr)
            provision.run_checked = mutate
            try:
                provision.validate_imports(root, 14, dependencies)
            except provision.ProvisionError:
                return
            finally:
                provision.run_checked = original
            raise Failure("user or global site contamination was accepted")
        registry.add("negative-user-global-site", user_global_site)

        def off_native_only() -> None:
            parent = scratch / "off-parent"
            parent.mkdir()
            report, status = provision.perform(
                operation="install", policy="OFF", context="parent_install",
                destination_raw=str(parent / "root"), interpreter=None, policy_path=None,
                lock_path=None, worker_source=None, validator=None, wheelhouse=None,
                allow_acquisition=False)
            require(status == 0 and report["outcome"] == "native_only" and
                    not (parent / "root").exists(), "unsupported Python affected OFF")
        registry.add("negative-native-only-unsupported-python", off_native_only)
        def discovery_preference() -> None:
            bin_dir = scratch / "discovery-bin"
            bin_dir.mkdir()
            bad = bin_dir / "python3.14"
            bad.write_text(
                "#!/bin/sh\n"
                "if [ \"$1\" = \"-I\" ] && [ \"$2\" = \"-c\" ]; then exit 1; fi\n"
                f'exec "{interpreters[14]}" "$@"\n',
                encoding="utf-8", newline="\n")
            bad.chmod(0o700)
            (bin_dir / "python3.13").symlink_to(interpreters[13])
            wheelhouse = scratch / "discovery-wheelhouse"
            wheelhouse.mkdir()
            for item in next(cell for cell in lock["cells"] if cell["minor"] == 13)["dependencies"]:
                os.link(artifacts / item["filename"], wheelhouse / item["filename"])
            environment_path = dict(os.environ)
            environment_path["PATH"] = str(bin_dir) + os.pathsep + environment_path["PATH"]

            def script(path: Path, destination: Path, explicit: bool) -> None:
                interpreter_line = f"  INTERPRETER [=[{bad}]=]\n" if explicit else ""
                policy_line = ('  OPERATION install POLICY REQUIRED CONTEXT maintenance\n'
                               if explicit else
                               '  OPERATION install POLICY AUTO CONTEXT parent_install\n')
                path.write_text(
                    f'include([=[{ROOT / "cmake/TemplarityProvision.cmake"}]=])\n'
                    'templarity_private_fallback_provision(\n'
                    + policy_line +
                    f'  DESTINATION [=[{destination}]=]\n' + interpreter_line +
                    f'  WHEELHOUSE [=[{wheelhouse}]=] PROVISIONER [=[{ROOT / "provisioning/provision.py"}]=]\n'
                    f'  SUPPORT_POLICY [=[{ROOT / "contracts/t4.5.6/support-policy.json"}]=]\n'
                    f'  LOCK [=[{ROOT / "contracts/t4.5.6/release-lock.json"}]=]\n'
                    f'  WORKER_SOURCE [=[{ROOT / "worker_v0_2/templarity_worker"}]=]\n'
                    f'  VALIDATOR [=[{validator}]=] OUT_RESULT result OUT_MANAGED_ROOT managed)\n'
                    + ('if(result EQUAL 0 OR EXISTS [=[{0}]=])\n'
                       '  message(FATAL_ERROR "explicit interpreter fell back")\n'
                       'endif()\n'.format(destination) if explicit else
                       'if(NOT result EQUAL 0 OR NOT EXISTS [=[{0}]=])\n'
                       '  message(FATAL_ERROR "qualified lower minor was not selected")\n'
                       'endif()\n'.format(destination)),
                    encoding="utf-8", newline="\n")

            discovered = scratch / "discovered-root"
            discovered_script = scratch / "discover.cmake"
            script(discovered_script, discovered, False)
            run(["cmake", "-P", discovered_script], env=environment_path, timeout=240)
            marker = strict_json(discovered / ".templarity-managed-fallback.json")
            require(marker["interpreter"] == "cpython-3.13",
                    "discovery did not skip unqualified CPython 3.14")
            shutil.rmtree(discovered)

            explicit = scratch / "explicit-unqualified-root"
            explicit_script = scratch / "explicit.cmake"
            script(explicit_script, explicit, True)
            run(["cmake", "-P", explicit_script], env=environment_path, timeout=60)
            require(not explicit.exists(), "explicit unqualified interpreter mutated destination")
        registry.add("negative-discovery-preference", discovery_preference)

        def marker_negative() -> None:
            root = scratch / "marker-root"
            root.mkdir()
            (root / ".templarity-managed-fallback.json").write_bytes(canonical({
                "schema":"templarity.private-managed-fallback.v2", "managed_root":str(root),
                "platform_cell":"linux-x86_64", "interpreter":"cpython-3.14",
                "interpreter_patch_observed":4,
                "worker_distribution":"templarity-worker-v0-2==0.2.0",
                "worker_artifact_identity":"sha256:59a53f259b7db87690aaa863b1e32c29299880605e512a91f3f3c575bfc061af",
                "support_policy_sha256":"sha256:" + "0" * 64,
                "release_lock_sha256":"sha256:" + sha_file(ROOT / "contracts/t4.5.6/release-lock.json"),
                "dependencies":["Jinja2==3.1.6","MarkupSafe==3.0.3"]}))
            instance = provision.Provisioner(
                destination=root, interpreter=interpreters[14],
                policy_path=ROOT / "contracts/t4.5.6/support-policy.json",
                lock_path=ROOT / "contracts/t4.5.6/release-lock.json",
                worker_source=ROOT / "worker_v0_2/templarity_worker", validator=validator,
                wheelhouse=None, allow_acquisition=False)
            try:
                instance.marker_selection(root)
            except provision.ProvisionError:
                return
            raise Failure("marker authority drift accepted")
        registry.add("negative-marker-authority", marker_negative)
        registry.add("negative-public-symbols", lambda: require(
            exported_symbols(library) == EXPECTED_SYMBOLS, "symbol mutation accepted"))
        registry.add("negative-predecessor-identity", lambda: require(
            authenticate_git_predecessor() == T455 and T455_REVISION.startswith("fa1ea73"),
            "predecessor mutation accepted"))

        def patch_branch() -> None:
            selected = []
            for patch in (0, 4, 999):
                selected.append(provision.select_cell({"minor":14, "patch":patch}, lock)["id"])
            require(selected == ["linux-x86_64-cpython314"] * 3,
                    "patch selected a compatibility branch")
        registry.add("negative-patch-does-not-branch", patch_branch)

        executed, counts = registry.execute()
        semantic = {
            "mode": mode,
            "case_count": len(executed),
            "category_counts": counts,
            "executed_case_identity": "sha256:" + hashlib.sha256(canonical(executed)).hexdigest(),
            "qualified_platform_cells": ["linux-x86_64"],
            "supported_cpython_minors": [11, 12, 13, 14],
            "qualified_dependency_pairs": 7,
            "executed_matrix_cells": 28,
            "semantic_observations_per_matrix_cell": matrix_observations,
            "jinja2_range": ">=3.1.0,<=3.1.6",
            "markupsafe_range": "==3.0.3",
            "public_symbol_count": 25,
            "retained_t4_5_5_identity": T455,
            "retained_t4_5_4_identity": T454,
            "retained_t4_5_3_identity": T453,
            "retained_t4_5_2_identity": T452,
            "retained_t4_5_1_identity": T451,
        }
        return {"schema":"templarity.t4.5.6-qualification-report.v1", "result":"pass",
                **semantic,
                "observation_identity":"sha256:" + hashlib.sha256(canonical(semantic)).hexdigest()}
    finally:
        shutil.rmtree(scratch)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--mode", choices=("full", "reproducibility"), default="full")
    parser.add_argument("--build-dir", type=Path, required=True)
    parser.add_argument("--artifact-dir", type=Path, required=True)
    for minor in (11, 12, 13, 14):
        parser.add_argument(f"--python3{minor}", type=Path, required=True)
    parser.add_argument("--output", type=Path)
    arguments = parser.parse_args()
    interpreters = {minor: getattr(arguments, f"python3{minor}").resolve()
                    for minor in (11, 12, 13, 14)}
    report = make_report(arguments.mode, arguments.build_dir.resolve(),
                         arguments.artifact_dir.resolve(), interpreters)
    expected = strict_json(ROOT / "qualification/t4.5.6/expected-report.json")["reports"][arguments.mode]
    require(report == expected, f"qualification report drift: {arguments.mode}")
    encoded = canonical(report)
    if arguments.output:
        arguments.output.write_bytes(encoded)
    sys.stdout.buffer.write(encoded)
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (Failure, OSError, ValueError, subprocess.SubprocessError,
            json.JSONDecodeError) as error:
        print(f"T4.5.6 qualification failed: {error}", file=sys.stderr)
        raise SystemExit(1)
