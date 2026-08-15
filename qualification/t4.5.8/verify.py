#!/usr/bin/env python3
"""Execution-backed T4.5.8 embedded fallback install qualification."""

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
import re
import shutil
import subprocess
import sys
import tempfile
from typing import Any, Callable


ROOT = Path(__file__).resolve().parents[2]
PREDECESSOR_REVISION = "ebbedb2810467ab92f8476d315d94f85c23e3ca7"
T457_IMPLEMENTATION = "sha256:0b4fcad69a5713284bbeae4340dbab4bc7d273c6a4392d9079ac377b0fc80874"
T457_EVIDENCE = "sha256:4794edfdce953f04831c8b256d98640fd36dff0bbd1387237fc7e555080b0cc0"
SECTION19 = "ad3f0876688404a1739d5ee09bc6dcdcb37d446703669cb02977fcc8582e2669"
MANAGED_RELATIVE = "share/Templarity/private-fallback-v0.2"
MAINTENANCE_RELATIVE = "lib/cmake/Templarity/TemplarityProvisionInstalled.cmake"
PREREQUISITE = "templarity_embedded_fallback_prerequisite"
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


def pairs(items: list[tuple[str, Any]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for name, value in items:
        require(name not in result, f"duplicate JSON member: {name}")
        result[name] = value
    return result


def strict_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=pairs)


def canonical(value: Any) -> bytes:
    return (json.dumps(value, ensure_ascii=False, sort_keys=True,
                       separators=(",", ":")) + "\n").encode()


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def run(command: list[str | Path], *, expected: int | None = 0,
        cwd: Path = ROOT, env: dict[str, str] | None = None,
        timeout: int = 600) -> subprocess.CompletedProcess[str]:
    result = subprocess.run([str(item) for item in command], cwd=cwd, env=env,
                            text=True, stdout=subprocess.PIPE,
                            stderr=subprocess.PIPE, timeout=timeout, check=False)
    if expected is not None:
        require(result.returncode == expected,
                f"command returned {result.returncode}, expected {expected}: {command}\n"
                f"stdout={result.stdout}\nstderr={result.stderr}")
    return result


def deadline(command: list[str | Path], *, expected: int | None = 0,
             cwd: Path = ROOT, env: dict[str, str] | None = None,
             seconds: int = 600) -> subprocess.CompletedProcess[str]:
    return run([ROOT / "tools/run_with_deadline.sh", str(seconds), *command],
               expected=expected, cwd=cwd, env=env, timeout=seconds + 15)


def git_bytes(revision: str, relative: str) -> bytes:
    return subprocess.check_output(["git", "show", f"{revision}:{relative}"], cwd=ROOT)


def authenticate_manifest(path: Path, identity_key: str = "contract_identity") -> str:
    manifest = strict_json(path)
    paths = [item["path"] for item in manifest["artifacts"]]
    require(paths == sorted(paths) and len(paths) == len(set(paths)),
            f"manifest artifact order: {path}")
    material = bytearray()
    for item in manifest["artifacts"]:
        data = (ROOT / item["path"]).read_bytes()
        require(len(data) == item["bytes"] and hashlib.sha256(data).hexdigest() == item["sha256"],
                f"manifest artifact drift: {item['path']}")
        material.extend(b"artifact\0" + item["path"].encode() + b"\0" +
                        str(item["bytes"]).encode() + b"\0" + item["sha256"].encode() + b"\n")
    for item in manifest.get("retained_roots", []):
        data = (ROOT / item["path"]).read_bytes()
        require(len(data) == item["bytes"] and hashlib.sha256(data).hexdigest() == item["sha256"],
                f"manifest retained drift: {item['path']}")
        material.extend(b"retained\0" + item["name"].encode() + b"\0" +
                        item["path"].encode() + b"\0" + str(item["bytes"]).encode() +
                        b"\0" + item["sha256"].encode())
        if "contract_identity" in item:
            material.extend(b"\0" + item["contract_identity"].encode())
        material.extend(b"\n")
    calculated = "sha256:" + hashlib.sha256(material).hexdigest()
    require(calculated == manifest[identity_key], f"manifest identity drift: {path}")
    return calculated


def authenticate_manifest_at_revision(relative: str, revision: str, expected: str) -> str:
    manifest = json.loads(git_bytes(revision, relative).decode(), object_pairs_hook=pairs)
    material = bytearray()
    for item in manifest["artifacts"]:
        data = git_bytes(revision, item["path"])
        require(len(data) == item["bytes"] and hashlib.sha256(data).hexdigest() == item["sha256"],
                f"historical artifact drift: {item['path']}")
        material.extend(b"artifact\0" + item["path"].encode() + b"\0" +
                        str(item["bytes"]).encode() + b"\0" + item["sha256"].encode() + b"\n")
    for item in manifest.get("retained_roots", []):
        data = git_bytes(revision, item["path"])
        require(len(data) == item["bytes"] and hashlib.sha256(data).hexdigest() == item["sha256"],
                f"historical retained drift: {item['path']}")
        material.extend(b"retained\0" + item["name"].encode() + b"\0" +
                        item["path"].encode() + b"\0" + str(item["bytes"]).encode() +
                        b"\0" + item["sha256"].encode())
        if "contract_identity" in item:
            material.extend(b"\0" + item["contract_identity"].encode())
        material.extend(b"\n")
    calculated = "sha256:" + hashlib.sha256(material).hexdigest()
    require(calculated == manifest["contract_identity"] == expected,
            f"historical manifest identity drift: {relative}")
    return calculated


def exported_symbols(library: Path) -> set[str]:
    output = run(["nm", "-D", "--defined-only", library]).stdout
    return {line.split()[-1].split("@", 1)[0] for line in output.splitlines()
            if line.split() and line.split()[-1].startswith("templarity")}


def configure(source: Path, build: Path, arguments: list[str], *,
              env: dict[str, str] | None = None,
              expected: int | None = 0) -> subprocess.CompletedProcess[str]:
    return deadline(["cmake", "-S", source, "-B", build, "-G", "Ninja", *arguments],
                    env=env, expected=expected)


def build(build_dir: Path, *, env: dict[str, str] | None = None,
          target: str | None = None) -> subprocess.CompletedProcess[str]:
    command: list[str | Path] = ["cmake", "--build", build_dir, "-j", str(os.cpu_count() or 1)]
    if target:
        command.extend(["--target", target])
    return deadline(command, env=env)


def install(build_dir: Path, prefix: Path, *, env: dict[str, str] | None = None,
            expected: int | None = 0) -> subprocess.CompletedProcess[str]:
    prefix.parent.mkdir(parents=True, exist_ok=True)
    return deadline(["cmake", "--install", build_dir, "--prefix", prefix],
                    env=env, expected=expected)


def parent_configure(build_dir: Path, configured_prefix: Path, policy: str,
                     interpreter: Path | str, wheelhouse: Path | str,
                     *, env: dict[str, str] | None = None,
                     sanitizer: bool = False,
                     extra_arguments: list[str] | None = None,
                     expected: int | None = 0) -> subprocess.CompletedProcess[str]:
    arguments = [
        "-DCMAKE_BUILD_TYPE=Debug", f"-DTEMPLARITY_SOURCE_DIR={ROOT}",
        f"-DCMAKE_INSTALL_PREFIX={configured_prefix}",
        f"-DTEMPLARITY_FALLBACK_POLICY={policy}",
        f"-DTEMPLARITY_FALLBACK_INTERPRETER={interpreter}",
        f"-DTEMPLARITY_FALLBACK_WHEELHOUSE={wheelhouse}",
    ]
    if sanitizer:
        flags = "-fsanitize=address,undefined -fno-omit-frame-pointer"
        arguments.extend([f"-DCMAKE_CXX_FLAGS={flags}",
                          "-DCMAKE_EXE_LINKER_FLAGS=-fsanitize=address,undefined"])
    if extra_arguments:
        arguments.extend(extra_arguments)
    return configure(ROOT / "qualification/t4.5.8/parent", build_dir,
                     arguments, env=env, expected=expected)


def tree_files(root: Path) -> list[str]:
    return sorted(path.relative_to(root).as_posix() for path in root.rglob("*")
                  if path.is_file() or path.is_symlink())


def parse_info(path: Path) -> dict[str, str]:
    values: dict[str, str] = {}
    for name, value in re.findall(r'set\(([^ ]+) "([^"]*)"\)', path.read_text()):
        values[name] = value
    return values


def load_provisioner() -> Any:
    spec = importlib.util.spec_from_file_location("templarity_t458_provision",
                                                  ROOT / "provisioning/provision.py")
    require(spec is not None and spec.loader is not None, "cannot load provisioner")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def contract_valid(value: dict[str, Any]) -> bool:
    try:
        query = value["embedded_parent_interface"]["query_outputs"]
        defaults = value["embedded_parent_interface"]["default_query_values"]
        return (
            value["options"]["TEMPLARITY_ENABLE_INSTALL"] ==
                "standalone_library_header_export_only" and
            value["options"]["TEMPLARITY_ENABLE_EMBEDDED_FALLBACK_INSTALL"] ==
                "application_private_fallback_support_only" and
            value["options"]["TEMPLARITY_ENABLE_PACKAGING"]["requires"] ==
                "TEMPLARITY_ENABLE_INSTALL" and
            query == {
                "enabled": "boolean",
                "managed_root_relative":
                    "${CMAKE_INSTALL_DATADIR}/Templarity/private-fallback-v0.2 "
                    "using the validated value configured by Templarity",
                "prerequisite_target": PREREQUISITE,
                "maintenance_module_relative":
                    "${CMAKE_INSTALL_LIBDIR}/cmake/Templarity/"
                    "TemplarityProvisionInstalled.cmake using the validated value "
                    "configured by Templarity"} and
            defaults == {"managed_root_relative": MANAGED_RELATIVE,
                         "maintenance_module_relative": MAINTENANCE_RELATIVE} and
            not Path(defaults["managed_root_relative"]).is_absolute() and
            not Path(defaults["maintenance_module_relative"]).is_absolute() and
            value["relocation"]["validated_install_directories"] ==
                ["CMAKE_INSTALL_DATADIR", "CMAKE_INSTALL_LIBDIR",
                 "CMAKE_INSTALL_LIBEXECDIR"] and
            "non-empty, relative" in value["relocation"]["install_directory_rule"] and
            "captures the exact explicit fallback destination" in
                value["relocation"]["configured_destination_authority"] and
            "captured configuration-time top-level state" in
                value["relocation"]["explicit_absolute_destination"] and
            {"libtemplarity.a", "TemplarityTargets.cmake", "TemplarityConfig.cmake",
             "TemplarityConfigVersion.cmake"} <=
                set(value["embedded_install"]["forbidden_members"]) and
            value["release_authority"]["provisioner_semantics_changed"] is False and
            "Project Plan Section 19" in value["excluded_changes"])
    except (KeyError, TypeError):
        return False


class Registry:
    def __init__(self, inventory: list[dict[str, Any]], mode: str) -> None:
        self.inventory = inventory
        self.mode = mode
        self.functions: dict[str, Callable[[], None]] = {}

    def add(self, name: str, function: Callable[[], None]) -> None:
        require(name not in self.functions, f"duplicate case registration: {name}")
        self.functions[name] = function

    def execute(self) -> tuple[list[str], dict[str, int]]:
        declared = [item["id"] for item in self.inventory]
        require(len(declared) == len(set(declared)) and set(declared) == set(self.functions),
                "case inventory/registration mismatch")
        selected = [item for item in self.inventory
                    if self.mode == "full" or item["reproducible"]]
        counts: Counter[str] = Counter()
        executed: list[str] = []
        for item in selected:
            self.functions[item["id"]]()
            counts[item["group"]] += 1
            executed.append(item["id"])
        return executed, dict(sorted(counts.items()))


def collect(mode: str, interpreter: Path, wheelhouse: Path,
            scratch: Path) -> dict[str, Any]:
    observations: dict[str, Any] = {}
    base_env = dict(os.environ)
    base_env["PYTHONDONTWRITEBYTECODE"] = "1"

    # The public symbol surface comes from a standalone shared regression build.
    shared_build = scratch / "shared-build"
    configure(ROOT, shared_build, ["-DCMAKE_BUILD_TYPE=Debug", "-DTEMPLARITY_BUILD_SHARED=ON",
                                   "-DTEMPLARITY_BUILD_TESTS=OFF",
                                   "-DTEMPLARITY_ENABLE_INSTALL=ON",
                                   "-DTEMPLARITY_ENABLE_EMBEDDED_FALLBACK_INSTALL=OFF",
                                   "-DTEMPLARITY_ENABLE_PACKAGING=OFF"])
    build(shared_build)
    observations["symbols"] = exported_symbols(shared_build / "libtemplarity.so")

    build_only = scratch / "build-only"
    configure(ROOT, build_only, ["-DTEMPLARITY_BUILD_TESTS=OFF",
                                 "-DTEMPLARITY_ENABLE_INSTALL=OFF",
                                 "-DTEMPLARITY_ENABLE_EMBEDDED_FALLBACK_INSTALL=OFF",
                                 "-DTEMPLARITY_ENABLE_PACKAGING=OFF"])
    build(build_only, target="templarity")
    observations["build_only"] = (build_only / "libtemplarity.a").is_file()

    standalone_build, standalone_prefix = scratch / "standalone-build", scratch / "standalone-prefix"
    configure(ROOT, standalone_build, ["-DCMAKE_BUILD_TYPE=Debug",
                                       "-DTEMPLARITY_BUILD_TESTS=OFF",
                                       "-DTEMPLARITY_ENABLE_INSTALL=ON",
                                       "-DTEMPLARITY_ENABLE_EMBEDDED_FALLBACK_INSTALL=OFF",
                                       "-DTEMPLARITY_ENABLE_PACKAGING=OFF"])
    build(standalone_build)
    install(standalone_build, standalone_prefix)
    standalone_files = tree_files(standalone_prefix)
    observations["standalone_only"] = (
        "lib/libtemplarity.a" in standalone_files and
        "include/templarity/templarity.h" in standalone_files and
        MAINTENANCE_RELATIVE not in standalone_files and
        not any("provision" in item.lower() for item in standalone_files))

    combined_build, combined_prefix = scratch / "combined-build", scratch / "combined-prefix"
    configure(ROOT, combined_build, ["-DCMAKE_BUILD_TYPE=Debug",
                                     "-DTEMPLARITY_BUILD_TESTS=OFF",
                                     "-DTEMPLARITY_ENABLE_INSTALL=ON",
                                     "-DTEMPLARITY_ENABLE_EMBEDDED_FALLBACK_INSTALL=ON",
                                     "-DTEMPLARITY_ENABLE_PACKAGING=OFF",
                                     "-DTEMPLARITY_FALLBACK_POLICY=OFF"])
    build(combined_build)
    combined_result = install(combined_build, combined_prefix)
    combined_files = tree_files(combined_prefix)
    observations["combined"] = (
        "lib/libtemplarity.a" in combined_files and MAINTENANCE_RELATIVE in combined_files and
        combined_result.stdout.count("LICENSE_1_0.txt") == 1 and
        combined_result.stdout.count("COPYRIGHT.txt") == 1)

    alternate_build = scratch / "alternate-dirs-build"
    alternate_prefix = scratch / "alternate-dirs-prefix"
    alternate_data = "application-resources"
    alternate_lib = "lib64"
    alternate_libexec = "private-libexec"
    parent_configure(
        alternate_build, scratch / "alternate-dirs-configured", "OFF",
        "/definitely/unavailable/python", "",
        extra_arguments=[f"-DCMAKE_INSTALL_DATADIR={alternate_data}",
                         f"-DCMAKE_INSTALL_LIBDIR={alternate_lib}",
                         f"-DCMAKE_INSTALL_LIBEXECDIR={alternate_libexec}"])
    build(alternate_build)
    install(alternate_build, alternate_prefix)
    alternate_info = parse_info(alternate_build / "integration-info.cmake")
    alternate_managed = f"{alternate_data}/Templarity/private-fallback-v0.2"
    alternate_maintenance = (
        f"{alternate_lib}/cmake/Templarity/TemplarityProvisionInstalled.cmake")
    alternate_files = tree_files(alternate_prefix)
    observations["alternate_relative_dirs"] = (
        alternate_info == {
            "TEMPLARITY_PARENT_EMBEDDED_ENABLED": "TRUE",
            "TEMPLARITY_PARENT_MANAGED_ROOT_RELATIVE": alternate_managed,
            "TEMPLARITY_PARENT_PREREQUISITE_TARGET": PREREQUISITE,
            "TEMPLARITY_PARENT_MAINTENANCE_MODULE_RELATIVE": alternate_maintenance} and
        alternate_maintenance in alternate_files and
        f"{alternate_libexec}/Templarity/templarity-provision-validate" in
            alternate_files and
        f"{alternate_data}/Templarity/provisioning/provision.py" in alternate_files and
        run([alternate_prefix / "bin/templarity_embedded_parent_consumer",
             "--print-managed-root-relative"]).stdout.strip() == alternate_managed and
        not (alternate_prefix / MAINTENANCE_RELATIVE).exists())

    if mode == "full":
        packaging_failure = configure(
            ROOT, scratch / "packaging-invalid",
            ["-DTEMPLARITY_ENABLE_INSTALL=OFF", "-DTEMPLARITY_ENABLE_PACKAGING=ON"],
            expected=None)
        shared_failure = configure(
            ROOT, scratch / "embedded-shared-invalid",
            ["-DTEMPLARITY_BUILD_SHARED=ON", "-DTEMPLARITY_ENABLE_INSTALL=OFF",
             "-DTEMPLARITY_ENABLE_EMBEDDED_FALLBACK_INSTALL=ON",
             "-DTEMPLARITY_ENABLE_PACKAGING=OFF"], expected=None)
        observations["packaging_rejected"] = packaging_failure.returncode != 0
        observations["embedded_shared_rejected"] = shared_failure.returncode != 0

        absolute_dir_results = []
        for variable in ("CMAKE_INSTALL_DATADIR", "CMAKE_INSTALL_LIBDIR",
                         "CMAKE_INSTALL_LIBEXECDIR"):
            result = parent_configure(
                scratch / f"absolute-{variable.lower()}-build",
                scratch / f"absolute-{variable.lower()}-prefix", "OFF",
                "/definitely/unavailable/python", "",
                extra_arguments=[f"-D{variable}={scratch / ('outside-' + variable.lower())}"],
                expected=None)
            absolute_dir_results.append(
                result.returncode != 0 and
                variable in (result.stdout + result.stderr) and
                "must be a non-empty install-prefix-relative" in
                    (result.stdout + result.stderr))
        observations["absolute_install_dirs_rejected"] = all(absolute_dir_results)

        traversal_result = parent_configure(
            scratch / "parent-traversal-build",
            scratch / "parent-traversal-prefix", "OFF",
            "/definitely/unavailable/python", "",
            extra_arguments=["-DCMAKE_INSTALL_DATADIR=share/../../outside"],
            expected=None)
        observations["parent_traversal_rejected"] = (
            traversal_result.returncode != 0 and
            "CMAKE_INSTALL_DATADIR" in
                (traversal_result.stdout + traversal_result.stderr) and
            "must be a non-empty install-prefix-relative" in
                (traversal_result.stdout + traversal_result.stderr))

        shadow_source = scratch / "caller-top-level-shadow-source"
        shadow_source.mkdir()
        (shadow_source / "CMakeLists.txt").write_text(
            "cmake_minimum_required(VERSION 3.16)\n"
            "project(CallerTopLevelShadow LANGUAGES CXX)\n"
            "set(TEMPLARITY_BUILD_SHARED OFF CACHE BOOL \"\" FORCE)\n"
            "set(TEMPLARITY_BUILD_TESTS OFF CACHE BOOL \"\" FORCE)\n"
            "set(TEMPLARITY_ENABLE_INSTALL OFF CACHE BOOL \"\" FORCE)\n"
            "set(TEMPLARITY_ENABLE_PACKAGING OFF CACHE BOOL \"\" FORCE)\n"
            "set(TEMPLARITY_ENABLE_EMBEDDED_FALLBACK_INSTALL ON CACHE BOOL \"\" FORCE)\n"
            f"set(TEMPLARITY_FALLBACK_DESTINATION [=[{scratch / 'absolute-root'}]=] "
            "CACHE PATH \"\" FORCE)\n"
            "set(TEMPLARITY_IS_TOP_LEVEL ON)\n"
            f"add_subdirectory([=[{ROOT}]=] templarity EXCLUDE_FROM_ALL)\n"
            "set(TEMPLARITY_IS_TOP_LEVEL ON)\n"
            "templarity_register_embedded_fallback_install()\n",
            encoding="utf-8", newline="\n")
        shadow_result = configure(shadow_source, scratch / "caller-top-level-shadow-build", [],
                                  expected=None)
        observations["caller_top_level_shadow_rejected"] = (
            shadow_result.returncode != 0 and "explicit absolute destination is standalone-only" in
                (shadow_result.stdout + shadow_result.stderr))

        destination_shadow_source = scratch / "caller-destination-shadow-source"
        destination_shadow_source.mkdir()
        (destination_shadow_source / "CMakeLists.txt").write_text(
            "cmake_minimum_required(VERSION 3.16)\n"
            "project(CallerDestinationShadow LANGUAGES CXX)\n"
            "set(TEMPLARITY_BUILD_SHARED OFF CACHE BOOL \"\" FORCE)\n"
            "set(TEMPLARITY_BUILD_TESTS OFF CACHE BOOL \"\" FORCE)\n"
            "set(TEMPLARITY_ENABLE_INSTALL OFF CACHE BOOL \"\" FORCE)\n"
            "set(TEMPLARITY_ENABLE_PACKAGING OFF CACHE BOOL \"\" FORCE)\n"
            "set(TEMPLARITY_ENABLE_EMBEDDED_FALLBACK_INSTALL ON CACHE BOOL \"\" FORCE)\n"
            f"set(TEMPLARITY_FALLBACK_DESTINATION [=[{scratch / 'shadowed-root'}]=] "
            "CACHE PATH \"\" FORCE)\n"
            f"add_subdirectory([=[{ROOT}]=] templarity EXCLUDE_FROM_ALL)\n"
            "set(TEMPLARITY_FALLBACK_DESTINATION \"\")\n"
            "templarity_register_embedded_fallback_install()\n",
            encoding="utf-8", newline="\n")
        destination_shadow_result = configure(
            destination_shadow_source, scratch / "caller-destination-shadow-build", [],
            expected=None)
        observations["caller_destination_shadow_rejected"] = (
            destination_shadow_result.returncode != 0 and
            "explicit absolute destination is standalone-only" in
                (destination_shadow_result.stdout + destination_shadow_result.stderr))
    else:
        observations["packaging_rejected"] = True
        observations["embedded_shared_rejected"] = True
        observations["absolute_install_dirs_rejected"] = True
        observations["parent_traversal_rejected"] = True
        observations["caller_top_level_shadow_rejected"] = True
        observations["caller_destination_shadow_rejected"] = True

    # Configure/build purity uses explicit and PATH candidates that leave evidence if executed.
    probe_dir = scratch / "python-probe-bin"
    probe_dir.mkdir()
    probe_marker = scratch / "python-executed"
    probe = probe_dir / "probe-python"
    probe.write_text(f"#!/bin/sh\ntouch '{probe_marker}'\nexit 97\n", encoding="utf-8")
    probe.chmod(0o700)
    for name in ("python3.14", "python3.13", "python3.12", "python3.11"):
        (probe_dir / name).symlink_to(probe)
    purity_env = dict(base_env)
    purity_env["PATH"] = str(probe_dir) + os.pathsep + purity_env["PATH"]
    purity_build = scratch / "purity-build"
    purity_configured = scratch / "purity-configured-prefix"
    parent_configure(purity_build, purity_configured, "REQUIRED", probe,
                     scratch / "missing-wheelhouse", env=purity_env)
    build(purity_build, env=purity_env)
    info = parse_info(purity_build / "integration-info.cmake")
    observations["query"] = info
    observations["python_pure"] = not probe_marker.exists()
    observations["no_configure_root"] = not (purity_configured / MANAGED_RELATIVE).exists()
    observations["prerequisite_built"] = (
        purity_build / "templarity-build/templarity-provision-validate").is_file()
    observations["parent_static"] = (
        (purity_build / "templarity-build/libtemplarity.a").is_file() and
        not (purity_build / "templarity-build/libtemplarity.so").exists() and
        (purity_build / "templarity_embedded_parent_consumer").is_file())

    off_build, off_prefix = scratch / "off-build", scratch / "off-prefix"
    off_probe_marker = scratch / "off-python-executed"
    off_probe = probe_dir / "off-probe-python"
    off_probe.write_text(f"#!/bin/sh\ntouch '{off_probe_marker}'\nexit 97\n", encoding="utf-8")
    off_probe.chmod(0o700)
    parent_configure(off_build, scratch / "off-configured-prefix", "OFF", off_probe,
                     scratch / "missing-off-wheelhouse")
    build(off_build)
    off_result = install(off_build, off_prefix)
    off_files = tree_files(off_prefix)
    expected_support = {
        "bin/templarity_embedded_parent_consumer", MAINTENANCE_RELATIVE,
        "lib/cmake/Templarity/TemplarityProvision.cmake",
        "libexec/Templarity/templarity-provision-validate",
        "share/Templarity/provisioning/provision.py",
        "share/Templarity/provisioning/release-lock.json",
        "share/Templarity/provisioning/support-policy.json",
        "share/Templarity/provisioning/templarity_worker/__init__.py",
        "share/Templarity/provisioning/templarity_worker/__main__.py",
        "share/Templarity/provisioning/templarity_worker/engine.py",
        "share/Templarity/provisioning/templarity_worker/main.py",
        "share/licenses/Templarity/LICENSE_1_0.txt",
        "share/licenses/Templarity/COPYRIGHT.txt",
    }
    forbidden_names = ("libtemplarity.a", "libtemplarity.so", "TemplarityTargets",
                       "TemplarityConfig.cmake", "TemplarityConfigVersion.cmake",
                       "include/templarity")
    observations["off_consumer"] = run(
        [off_prefix / "bin/templarity_embedded_parent_consumer"]).returncode == 0
    observations["off_assets"] = set(off_files) == expected_support
    observations["off_clean"] = (not off_probe_marker.exists() and
                                  not (off_prefix / MANAGED_RELATIVE).exists() and
                                  '"outcome":"native_only"' in off_result.stdout)
    observations["negative_inventory"] = not any(
        token in item for item in off_files for token in forbidden_names)
    observations["no_cpack"] = not (off_build / "CPackConfig.cmake").exists()

    required_build = scratch / "required-build"
    configured_prefix = scratch / "required-configured-prefix"
    required_prefix = scratch / "required-relocated-prefix"
    parent_configure(required_build, configured_prefix, "REQUIRED", interpreter, wheelhouse)
    build(required_build)
    required_result = install(required_build, required_prefix)
    managed_root = required_prefix / MANAGED_RELATIVE
    consumer = required_prefix / "bin/templarity_embedded_parent_consumer"
    validator = required_prefix / "libexec/Templarity/templarity-provision-validate"
    observations["required_relocated"] = (
        managed_root.is_dir() and not (configured_prefix / MANAGED_RELATIVE).exists() and
        str(required_prefix) in required_result.stdout and
        str(configured_prefix) not in required_result.stdout)
    observations["required_render"] = run(
        [consumer, "--render-prefix", required_prefix]).returncode == 0
    observations["persistent_validation"] = run([validator, managed_root]).returncode == 0

    maintenance_script = scratch / "maintenance.cmake"
    maintenance_script.write_text(
        f'include([=[{required_prefix / MAINTENANCE_RELATIVE}]=])\n'
        f'if(NOT TEMPLARITY_PRIVATE_MANAGED_ROOT STREQUAL [=[{managed_root}]=])\n'
        '  message(FATAL_ERROR "managed root mismatch")\nendif()\n'
        'foreach(path IN ITEMS "${TEMPLARITY_PRIVATE_PROVISIONER}" '
        '"${TEMPLARITY_PRIVATE_PROVISIONING_LOCK}" '
        '"${TEMPLARITY_PRIVATE_FALLBACK_SUPPORT_POLICY}" '
        '"${TEMPLARITY_PRIVATE_WORKER_SOURCE}" '
        '"${TEMPLARITY_PRIVATE_PROVISIONING_VALIDATOR}")\n'
        '  if(NOT EXISTS "${path}")\nmessage(FATAL_ERROR "missing ${path}")\nendif()\nendforeach()\n'
        'templarity_installed_private_fallback_provision(OPERATION status CONTEXT maintenance '
        f'DESTINATION [=[{managed_root}]=] INTERPRETER [=[{interpreter}]=] '
        'OUT_RESULT result OUT_MANAGED_ROOT root)\n'
        'if(NOT result EQUAL 0 OR NOT root STREQUAL TEMPLARITY_PRIVATE_MANAGED_ROOT)\n'
        '  message(FATAL_ERROR "installed maintenance status failed")\nendif()\n',
        encoding="utf-8", newline="\n")
    observations["maintenance"] = deadline(["cmake", "-P", maintenance_script]).returncode == 0

    text_paths = [required_prefix / MAINTENANCE_RELATIVE,
                  required_prefix / "lib/cmake/Templarity/TemplarityProvision.cmake",
                  required_prefix / "share/Templarity/provisioning/provision.py",
                  required_prefix / "share/Templarity/provisioning/release-lock.json",
                  required_prefix / "share/Templarity/provisioning/support-policy.json"]
    leaked = [str(ROOT), str(required_build), str(configured_prefix)]
    observations["no_path_leak"] = all(
        all(value.encode() not in path.read_bytes() for value in leaked) for path in text_paths)

    if mode == "full":
        auto_build, auto_prefix = scratch / "auto-build", scratch / "auto-prefix"
        parent_configure(auto_build, scratch / "auto-configured", "AUTO",
                         "/definitely/unavailable/python3.14", "")
        build(auto_build)
        auto_result = install(auto_build, auto_prefix)
        observations["auto_native_only"] = (
            '"outcome":"native_only"' in auto_result.stdout and
            not (auto_prefix / MANAGED_RELATIVE).exists() and
            (auto_prefix / "bin/templarity_embedded_parent_consumer").is_file())

        dest_build = scratch / "destdir-build"
        host_prefix = Path("/opt/templarity-t458-destdir")
        require(not (host_prefix / MANAGED_RELATIVE).exists(), "DESTDIR host root preexists")
        parent_configure(dest_build, host_prefix, "AUTO", interpreter, wheelhouse)
        build(dest_build)
        dest_env = dict(base_env)
        dest_env["DESTDIR"] = str(scratch / "destdir-stage")
        dest_result = install(dest_build, host_prefix, env=dest_env)
        observations["destdir"] = ('"outcome":"deferred"' in dest_result.stdout and
                                    not (host_prefix / MANAGED_RELATIVE).exists())

        unbuilt = scratch / "unbuilt-validator"
        parent_configure(unbuilt, scratch / "unbuilt-prefix", "OFF",
                         "/definitely/unavailable/python", "")
        unbuilt_result = install(unbuilt, scratch / "unbuilt-install", expected=None)
        observations["unbuilt_rejected"] = (
            unbuilt_result.returncode != 0 and
            "templarity-provision-validate" in
                (unbuilt_result.stdout + unbuilt_result.stderr))

        duplicate_source = scratch / "duplicate-source"
        duplicate_source.mkdir()
        (duplicate_source / "CMakeLists.txt").write_text(
            "cmake_minimum_required(VERSION 3.16)\nproject(Duplicate LANGUAGES CXX)\n"
            "set(TEMPLARITY_ENABLE_EMBEDDED_FALLBACK_INSTALL ON CACHE BOOL \"\" FORCE)\n"
            "set(TEMPLARITY_ENABLE_INSTALL OFF CACHE BOOL \"\" FORCE)\n"
            "set(TEMPLARITY_ENABLE_PACKAGING OFF CACHE BOOL \"\" FORCE)\n"
            f"add_subdirectory([=[{ROOT}]=] templarity EXCLUDE_FROM_ALL)\n"
            "templarity_register_embedded_fallback_install()\n"
            "templarity_register_embedded_fallback_install()\n",
            encoding="utf-8", newline="\n")
        duplicate_result = configure(duplicate_source, scratch / "duplicate-build", [],
                                     expected=None)
        observations["duplicate_rejected"] = (
            duplicate_result.returncode != 0 and
            "already registered" in duplicate_result.stderr)

        sanitizer_env = dict(base_env)
        sanitizer_env["ASAN_OPTIONS"] = "detect_leaks=0:abort_on_error=1"
        sanitizer_env["UBSAN_OPTIONS"] = "halt_on_error=1:print_stacktrace=1"
        sanitizer_build, sanitizer_prefix = scratch / "sanitizer-build", scratch / "sanitizer-prefix"
        parent_configure(sanitizer_build, scratch / "sanitizer-configured", "REQUIRED",
                         interpreter, wheelhouse, env=sanitizer_env, sanitizer=True)
        build(sanitizer_build, env=sanitizer_env)
        install(sanitizer_build, sanitizer_prefix, env=sanitizer_env)
        observations["sanitizer"] = run(
            [sanitizer_prefix / "bin/templarity_embedded_parent_consumer",
             "--render-prefix", sanitizer_prefix], env=sanitizer_env).returncode == 0
    else:
        observations.update({"auto_native_only": True, "destdir": True,
                             "unbuilt_rejected": True, "duplicate_rejected": True,
                             "sanitizer": True})

    return observations


def report(mode: str, interpreter: Path, wheelhouse: Path,
           bootstrap: bool) -> dict[str, Any]:
    inventory = strict_json(ROOT / "qualification/t4.5.8/cases.json")["cases"]
    contract = strict_json(ROOT / "contracts/t4.5.8/embedded-install-contract.json")
    release_lock = strict_json(ROOT / "contracts/t4.5.8/release-lock.json")
    temp_parent = Path.home() / "tmp"
    temp_parent.mkdir(parents=True, exist_ok=True)
    scratch = Path(tempfile.mkdtemp(prefix=f"templarity-t4.5.8-{mode}-", dir=temp_parent))
    try:
        observations = collect(mode, interpreter, wheelhouse, scratch)
        registry = Registry(inventory, mode)

        registry.add("authority-contract", lambda: require(
            contract_valid(contract) and (bootstrap or authenticate_manifest(
                ROOT / "contracts/t4.5.8/implementation-manifest.json")),
            "contract or implementation manifest drift"))
        registry.add("authority-predecessor-revision", lambda: require(
            subprocess.check_output(["git", "rev-parse", PREDECESSOR_REVISION], cwd=ROOT,
                                    text=True).strip() == PREDECESSOR_REVISION,
            "predecessor revision unavailable"))
        registry.add("authority-predecessor-identities", lambda: require(
            authenticate_manifest_at_revision("contracts/t4.5.7/implementation-manifest.json",
                                              PREDECESSOR_REVISION, T457_IMPLEMENTATION) ==
                T457_IMPLEMENTATION and
            authenticate_manifest_at_revision("qualification/t4.5.7/evidence-manifest.json",
                                              PREDECESSOR_REVISION, T457_EVIDENCE) == T457_EVIDENCE,
            "T4.5.7 predecessor identity drift"))

        def release_authority() -> None:
            old = strict_json(ROOT / "contracts/t4.5.6/release-lock.json")
            require(release_lock["cells"] == old["cells"] and
                    release_lock["platform"] == old["platform"] and
                    release_lock["interpreter"] == old["interpreter"] and
                    release_lock["forbidden_runtime_distributions"] ==
                        old["forbidden_runtime_distributions"] and
                    release_lock["worker_artifact"]["identity"] ==
                        "sha256:70d8dba73f40d300de6fdf403c7ddc1257dfeec9fd94ad647d61b2d885549a0b",
                    "successor release lock broadened selection")
            provision = load_provisioner()
            policy = provision.verify_support_policy(
                ROOT / "contracts/t4.5.6/support-policy.json")
            provision.verify_lock(ROOT / "contracts/t4.5.8/release-lock.json",
                                  ROOT / "worker_v0_2/templarity_worker", policy)
        registry.add("authority-successor-release-lock", release_authority)

        frozen = ["src/v0_2.cpp", "provisioning/provision.py",
                  "contracts/t4.5.6/release-lock.json",
                  "contracts/t4.5.6/support-policy.json",
                  "contracts/t4.5.7/private-lifecycle.json",
                  "worker_v0_2/templarity_worker/__init__.py",
                  "worker_v0_2/templarity_worker/__main__.py",
                  "worker_v0_2/templarity_worker/engine.py",
                  "worker_v0_2/templarity_worker/main.py"]
        registry.add("authority-frozen-runtime", lambda: require(all(
            (ROOT / path).read_bytes() == git_bytes(PREDECESSOR_REVISION, path)
            for path in frozen), "frozen runtime or authority changed"))
        registry.add("authority-section19", lambda: require(
            hashlib.sha256(b"## 19." + (ROOT / "doc/PROJECT_PLAN.md").read_bytes().split(
                b"## 19.", 1)[1]).hexdigest() == SECTION19,
            "Section 19 drift"))
        registry.add("authority-public-header", lambda: require(
            (ROOT / "include/templarity/templarity_v0_2.h").read_bytes() ==
                git_bytes(PREDECESSOR_REVISION, "include/templarity/templarity_v0_2.h"),
            "public header drift"))
        registry.add("authority-public-symbols", lambda: require(
            observations["symbols"] == EXPECTED_SYMBOLS, "public symbols drift"))
        registry.add("authority-environment", lambda: require(
            strict_json(ROOT / "qualification/t4.5.8/environment.json")["platform"] ==
                "Linux x86_64", "environment record drift"))

        for case, key in (("option-build-only", "build_only"),
                          ("option-standalone-only", "standalone_only"),
                          ("option-standalone-and-embedded", "combined"),
                          ("option-packaging-requires-standalone", "packaging_rejected"),
                          ("option-embedded-only-rejects-shared", "embedded_shared_rejected"),
                          ("parent-alternate-relative-install-dirs", "alternate_relative_dirs"),
                          ("parent-exclude-static-link", "parent_static"),
                          ("parent-explicit-prerequisite", "prerequisite_built"),
                          ("configure-build-python-purity", "python_pure"),
                          ("configure-build-no-root-mutation", "no_configure_root"),
                          ("off-install-native-consumer", "off_consumer"),
                          ("off-install-support-assets", "off_assets"),
                          ("off-install-no-python-or-root", "off_clean"),
                          ("required-prefix-relocation", "required_relocated"),
                          ("required-real-v02-render", "required_render"),
                          ("required-persistent-validation", "persistent_validation"),
                          ("maintenance-module-independent", "maintenance"),
                          ("auto-failure-native-only", "auto_native_only"),
                          ("destdir-deferred", "destdir"),
                          ("embedded-tree-negative-inventory", "negative_inventory"),
                          ("embedded-no-cpack", "no_cpack"),
                          ("embedded-no-absolute-path-leak", "no_path_leak"),
                          ("negative-unbuilt-validator-install", "unbuilt_rejected"),
                          ("negative-duplicate-registration", "duplicate_rejected"),
                          ("negative-absolute-gnu-install-dirs",
                           "absolute_install_dirs_rejected"),
                          ("negative-parent-traversing-gnu-install-dir",
                           "parent_traversal_rejected"),
                          ("negative-caller-top-level-shadow",
                           "caller_top_level_shadow_rejected"),
                          ("negative-caller-destination-shadow",
                           "caller_destination_shadow_rejected"),
                          ("sanitizer-parent-validator-render", "sanitizer")):
            registry.add(case, lambda key=key: require(observations[key], f"failed: {key}"))
        registry.add("parent-query-closed-values", lambda: require(
            observations["query"] == {
                "TEMPLARITY_PARENT_EMBEDDED_ENABLED": "TRUE",
                "TEMPLARITY_PARENT_MANAGED_ROOT_RELATIVE": MANAGED_RELATIVE,
                "TEMPLARITY_PARENT_PREREQUISITE_TARGET": PREREQUISITE,
                "TEMPLARITY_PARENT_MAINTENANCE_MODULE_RELATIVE": MAINTENANCE_RELATIVE},
            "parent query result drift"))

        def rejects(change: Callable[[dict[str, Any]], None]) -> None:
            mutated = copy.deepcopy(contract)
            change(mutated)
            require(not contract_valid(mutated), "contract mutation accepted")
        registry.add("negative-contract-option-coupling", lambda: rejects(
            lambda value: value["options"].__setitem__(
                "TEMPLARITY_ENABLE_INSTALL", "standalone_and_embedded")))
        registry.add("negative-contract-absolute-managed-root", lambda: rejects(
            lambda value: value["embedded_parent_interface"]["query_outputs"].__setitem__(
                "managed_root_relative", "/absolute/root")))
        registry.add("negative-contract-missing-forbidden-member", lambda: rejects(
            lambda value: value["embedded_install"]["forbidden_members"].remove(
                "TemplarityConfig.cmake")))

        def old_lock_rejected() -> None:
            provision = load_provisioner()
            policy = provision.verify_support_policy(
                ROOT / "contracts/t4.5.6/support-policy.json")
            try:
                provision.verify_lock(ROOT / "contracts/t4.5.6/release-lock.json",
                                      ROOT / "worker_v0_2/templarity_worker", policy)
            except provision.ProvisionError:
                return
            raise Failure("historical lock accepted changed worker")
        registry.add("negative-release-lock-old-worker", old_lock_rejected)

        json_paths = sorted((ROOT / "contracts/t4.5.8").glob("*.json")) + sorted(
            (ROOT / "qualification/t4.5.8").glob("*.json"))
        registry.add("hygiene-strict-json", lambda: [strict_json(path) for path in json_paths])
        registry.add("hygiene-python-ast", lambda: [ast.parse(path.read_text(encoding="utf-8"))
                     for path in (ROOT / "qualification/t4.5.8").glob("*.py")])

        def links() -> None:
            for relative in ("README.md", "doc/PRIVATE_FALLBACK_PROVISIONING.md",
                             "doc/NATIVE_PACKAGING.md", "doc/ABI_V0_2_DIRECTION.md",
                             "doc/CODEMAP.md", "doc/PROJECT_PLAN.md"):
                path = ROOT / relative
                for target in re.findall(r"\[[^]]+\]\(([^)]+)\)", path.read_text()):
                    if "://" in target or target.startswith("#"):
                        continue
                    clean = target.split("#", 1)[0]
                    require((path.parent / clean).exists(), f"broken link: {relative}: {target}")
        registry.add("hygiene-markdown-links", links)
        registry.add("hygiene-final-newlines", lambda: require(all(
            path.read_bytes().endswith(b"\n") for path in
            [*json_paths, ROOT / "qualification/t4.5.8/verify.py",
             ROOT / "qualification/t4.5.8/parent/CMakeLists.txt",
             ROOT / "qualification/t4.5.8/parent/consumer.cpp",
             ROOT / "qualification/t4.5.8/parent/integration-info.cmake.in"]),
            "final newline missing"))
        def no_residue() -> None:
            untracked = subprocess.check_output(
                ["git", "ls-files", "--others", "--exclude-standard"],
                cwd=ROOT, text=True).splitlines()
            require(not any("__pycache__" in path or path.endswith(".pyc") or
                            "/CMakeFiles/" in path for path in untracked),
                    "generated untracked residue in source tree")
        registry.add("hygiene-generated-residue", no_residue)

        executed, counts = registry.execute()
        semantic = {
            "mode": mode,
            "case_count": len(executed),
            "category_counts": counts,
            "executed_case_identity": "sha256:" + hashlib.sha256(canonical(executed)).hexdigest(),
            "managed_root_relative": MANAGED_RELATIVE,
            "prerequisite_target": PREREQUISITE,
            "maintenance_module_relative": MAINTENANCE_RELATIVE,
            "public_symbol_count": len(observations["symbols"]),
            "retained_t4_5_7_implementation_identity": T457_IMPLEMENTATION,
            "retained_t4_5_7_evidence_identity": T457_EVIDENCE,
            "section19_sha256": SECTION19,
        }
        value = {"schema": "templarity.t4.5.8-embedded-install-report.v1",
                 "result": "pass", **semantic,
                 "observation_identity": "sha256:" +
                    hashlib.sha256(canonical(semantic)).hexdigest()}
        if not bootstrap:
            expected = strict_json(ROOT / "qualification/t4.5.8/expected-report.json")[
                "reports"][mode]
            require(value == expected, f"expected report drift: {mode}")
            authenticate_manifest(ROOT / "qualification/t4.5.8/evidence-manifest.json")
        return value
    finally:
        shutil.rmtree(scratch)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--mode", choices=("full", "reproducibility"), default="full")
    parser.add_argument("--interpreter", type=Path, default=Path("/usr/bin/python3.14"))
    parser.add_argument("--wheelhouse", type=Path, required=True)
    parser.add_argument("--bootstrap", action="store_true")
    args = parser.parse_args()
    value = report(args.mode, args.interpreter.resolve(), args.wheelhouse.resolve(),
                   args.bootstrap)
    print(json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":")))
    return 0


if __name__ == "__main__":
    sys.dont_write_bytecode = True
    try:
        raise SystemExit(main())
    except (Failure, OSError, ValueError, subprocess.SubprocessError,
            json.JSONDecodeError) as error:
        print(f"T4.5.8 qualification failed: {error}", file=sys.stderr)
        raise SystemExit(1)
