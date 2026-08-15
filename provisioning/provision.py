#!/usr/bin/env python3
"""Private Templarity ABI v0.2 fallback provisioning implementation."""

from __future__ import annotations

import argparse
import base64
import ctypes
import errno
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import shutil
import stat
import subprocess
import sys
import tempfile
from typing import Any, Callable
import urllib.error
import urllib.request
from zipfile import ZipFile


REPORT_SCHEMA = "templarity.private-fallback-provision-report.v1"
MARKER_SCHEMA = "templarity.private-managed-fallback.v1"
LOCK_SCHEMA = "templarity.private-fallback-dependency-lock.v1"
QUALIFIED_IMPLEMENTATION = "cpython"
QUALIFIED_MAJOR_MINOR = (3, 14)
FaultHook = Callable[[str], None]


class ProvisionError(Exception):
    def __init__(self, reason: str, diagnostic: str = "") -> None:
        super().__init__(diagnostic or reason)
        self.reason = reason
        self.diagnostic = diagnostic


def strict_pairs(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    value: dict[str, Any] = {}
    for name, item in pairs:
        if name in value:
            raise ProvisionError("internal_failure", f"duplicate JSON member: {name}")
        value[name] = item
    return value


def read_json(path: Path) -> Any:
    try:
        return json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=strict_pairs)
    except (OSError, UnicodeError, json.JSONDecodeError) as error:
        raise ProvisionError("internal_failure", f"cannot read provisioning input: {path}") from error


def canonical_json(value: Any) -> bytes:
    return (json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":")) +
            "\n").encode("utf-8")


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def inside(path: Path, root: Path) -> bool:
    try:
        path.relative_to(root)
        return True
    except ValueError:
        return False


def normalized_report(report: dict[str, Any]) -> dict[str, Any]:
    value = dict(report)
    if value["managed_root"] is not None:
        value["managed_root"] = "<managed-root>"
    return value


def make_report(*, operation: str, policy: str | None, context: str, outcome: str,
                reason: str, state_before: str, state_after: str,
                acquisition: str | None, managed_root: Path | None,
                native_install_continues: bool) -> dict[str, Any]:
    return {
        "schema": REPORT_SCHEMA,
        "operation": operation,
        "policy": policy,
        "context": context,
        "outcome": outcome,
        "reason": reason,
        "state_before": state_before,
        "state_after": state_after,
        "acquisition": acquisition,
        "managed_root": str(managed_root) if managed_root is not None else None,
        "native_install_continues": native_install_continues,
    }


def validate_invocation(operation: str, policy: str | None, context: str) -> None:
    if operation not in ("install", "rebuild", "status", "remove"):
        raise ValueError("operation is not in the closed set")
    if context not in ("parent_install", "maintenance"):
        raise ValueError("context is not in the closed set")
    if policy not in ("AUTO", "REQUIRED", "OFF", None):
        raise ValueError("policy is not in the closed set")
    if operation == "install":
        if policy is None:
            raise ProvisionError("invalid_invocation", "install requires a policy")
    elif policy is not None or context != "maintenance":
        raise ProvisionError(
            "invalid_invocation",
            "only install accepts a policy or parent_install context")


def validate_destination(raw: str) -> Path:
    if not raw or not raw.strip():
        raise ProvisionError("unsafe_destination", "managed destination is empty")
    destination = Path(raw)
    if not destination.is_absolute():
        raise ProvisionError("unsafe_destination", "managed destination is not absolute")
    destination = Path(os.path.abspath(os.fspath(destination)))
    home = Path.home().resolve()
    unsafe = {
        Path("/"), home, Path("/usr"), Path("/usr/local"), Path("/opt"), Path("/var"),
        Path("/home"), Path(sys.prefix).resolve(), Path(sys.base_prefix).resolve(),
    }
    python_install_roots: set[Path] = set()
    try:
        import site
        python_install_roots.add(Path(site.getuserbase()).resolve())
        python_install_roots.add(Path(site.getusersitepackages()).resolve())
        python_install_roots.update(Path(item).resolve() for item in site.getsitepackages())
    except (AttributeError, OSError):
        pass
    if (destination in unsafe or len(destination.parts) < 4 or
            any(destination == root or inside(destination, root)
                for root in python_install_roots)):
        raise ProvisionError("unsafe_destination", "managed destination is dangerously broad")
    current = Path(destination.anchor)
    for part in destination.parts[1:]:
        current /= part
        try:
            mode = current.lstat().st_mode
        except FileNotFoundError:
            break
        except OSError as error:
            raise ProvisionError("unsafe_destination", "cannot inspect destination path") from error
        if stat.S_ISLNK(mode):
            raise ProvisionError("unsafe_destination", "destination contains a symlink component")
    parent = destination.parent
    if not parent.is_dir() or parent.is_symlink():
        raise ProvisionError("unsafe_destination", "destination parent is not a real directory")
    return destination


def marker_path(root: Path) -> Path:
    return root / ".templarity-managed-fallback.json"


def basic_state(root: Path) -> str:
    if not root.exists():
        return "absent"
    if root.is_symlink() or not root.is_dir():
        return "invalid"
    marker = marker_path(root)
    if not marker.is_file() or marker.is_symlink():
        return "invalid"
    try:
        value = read_json(marker)
    except ProvisionError:
        return "invalid"
    if value != {
        "schema": MARKER_SCHEMA,
        "managed_root": str(root),
        "interpreter": "cpython-3.14",
        "worker_distribution": "templarity-worker-v0-2==0.2.0",
        "worker_artifact_identity":
            "sha256:59a53f259b7db87690aaa863b1e32c29299880605e512a91f3f3c575bfc061af",
        "dependencies": ["Jinja2==3.1.6", "MarkupSafe==3.0.3"],
    }:
        return "invalid"
    return "ready"


def safe_cleanup(path: Path | None, parent: Path, prefix: str) -> None:
    if path is None or not path.exists():
        return
    if path.parent != parent or not path.name.startswith(prefix) or path.is_symlink():
        raise RuntimeError("refusing to clean a non-owned staging path")
    shutil.rmtree(path)


def run_checked(command: list[str], *, reason: str, timeout: float = 30.0,
                cwd: Path | None = None) -> subprocess.CompletedProcess[bytes]:
    environment = {
        "HOME": os.fspath(Path.home()),
        "LANG": "C.UTF-8",
        "LC_ALL": "C.UTF-8",
        "PYTHONDONTWRITEBYTECODE": "1",
        "PYTHONNOUSERSITE": "1",
        "TZ": "UTC",
    }
    try:
        result = subprocess.run(command, cwd=os.fspath(cwd or Path("/")), env=environment,
                                stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                                stderr=subprocess.PIPE, timeout=timeout, check=False)
    except (OSError, subprocess.SubprocessError) as error:
        raise ProvisionError(reason, f"command failed to execute: {command[0]}") from error
    if result.returncode != 0:
        raise ProvisionError(reason, f"command returned {result.returncode}: {command[0]}")
    return result


def probe_interpreter(interpreter: Path) -> dict[str, Any]:
    if not interpreter.is_absolute() or not interpreter.is_file():
        raise ProvisionError("no_compatible_interpreter", "interpreter is not an absolute file")
    source = (
        "import json,sys;"
        "print(json.dumps({'implementation':sys.implementation.name,"
        "'major':sys.version_info.major,'minor':sys.version_info.minor,"
        "'patch':sys.version_info.micro},sort_keys=True,separators=(',',':')))"
    )
    result = run_checked([os.fspath(interpreter), "-I", "-c", source],
                         reason="no_compatible_interpreter", timeout=10)
    try:
        value = json.loads(result.stdout.decode("utf-8"), object_pairs_hook=strict_pairs)
    except (UnicodeError, json.JSONDecodeError, ProvisionError) as error:
        raise ProvisionError("unqualified_interpreter", "interpreter probe was not canonical JSON") from error
    if set(value) != {"implementation", "major", "minor", "patch"}:
        raise ProvisionError("unqualified_interpreter", "interpreter probe shape is invalid")
    if (value["implementation"] != QUALIFIED_IMPLEMENTATION or
            (value["major"], value["minor"]) != QUALIFIED_MAJOR_MINOR):
        raise ProvisionError("unqualified_interpreter", "interpreter implementation or minor is unqualified")
    return value


def verify_lock(lock_path: Path, worker_source: Path) -> dict[str, Any]:
    lock = read_json(lock_path)
    if lock.get("schema") != LOCK_SCHEMA:
        raise ProvisionError("internal_failure", "dependency lock schema mismatch")
    interpreter = lock.get("interpreter", {})
    if interpreter != {"implementation": "cpython", "major": 3, "minor": 14,
                       "patch_equality": False, "kernel_release_equality": False}:
        raise ProvisionError("internal_failure", "interpreter policy drift")
    worker = lock.get("worker_artifact", {})
    identity_input = bytearray()
    expected_names: list[str] = []
    for item in worker.get("files", []):
        name = PurePosixPath(item["path"]).name
        expected_names.append(name)
        path = worker_source / name
        if not path.is_file() or path.is_symlink():
            raise ProvisionError("worker_installation_failed", f"worker source missing: {name}")
        data = path.read_bytes()
        digest = hashlib.sha256(data).hexdigest()
        if len(data) != item["bytes"] or digest != item["sha256"]:
            raise ProvisionError("worker_installation_failed", f"worker source identity mismatch: {name}")
        identity_input.extend(b"artifact\0" + item["path"].encode() + b"\0" +
                              str(item["bytes"]).encode() + b"\0" +
                              item["sha256"].encode() + b"\n")
    identity = "sha256:" + hashlib.sha256(identity_input).hexdigest()
    if expected_names != ["__init__.py", "__main__.py", "engine.py", "main.py"] or identity != worker.get("identity"):
        raise ProvisionError("worker_installation_failed", "worker artifact identity drift")
    dependencies = lock.get("dependencies")
    if not isinstance(dependencies, list) or [item.get("name") for item in dependencies] != ["Jinja2", "MarkupSafe"]:
        raise ProvisionError("internal_failure", "closed dependency set drift")
    if lock.get("forbidden_runtime_distributions") != ["pip", "setuptools", "Transformers", "tokenizers"]:
        raise ProvisionError("internal_failure", "forbidden dependency set drift")
    return lock


def verify_wheel(path: Path, expected: dict[str, Any]) -> None:
    if not path.is_file() or path.is_symlink():
        raise ProvisionError("wheelhouse_missing_artifact", f"wheel is not a regular file: {path.name}")
    try:
        size = path.stat().st_size
        digest = sha256_file(path)
    except OSError as error:
        raise ProvisionError("wheel_identity_mismatch", f"cannot authenticate wheel: {path.name}") from error
    if size != expected["bytes"] or digest != expected["sha256"]:
        raise ProvisionError("wheel_identity_mismatch", f"wheel identity mismatch: {path.name}")


def closed_wheelhouse(wheelhouse: Path, dependencies: list[dict[str, Any]]) -> list[Path]:
    if not wheelhouse.is_dir() or wheelhouse.is_symlink():
        raise ProvisionError("wheelhouse_missing", "offline wheelhouse is unavailable")
    expected = [item["filename"] for item in dependencies]
    actual = sorted(path.name for path in wheelhouse.iterdir())
    for item in dependencies:
        distribution = item["name"].lower().replace("-", "_")
        matching = [name for name in actual
                    if name.lower().replace("-", "_").startswith(distribution + "_") or
                    name.lower().replace("-", "_").startswith(distribution + "-")]
        if len(matching) > 1:
            raise ProvisionError("wheelhouse_duplicate_artifact",
                                 f"conflicting wheels for {item['name']}")
    missing = sorted(set(expected) - set(actual))
    unexpected = sorted(set(actual) - set(expected))
    if missing:
        raise ProvisionError("wheelhouse_missing_artifact", f"missing wheel: {missing[0]}")
    if unexpected:
        raise ProvisionError("wheelhouse_unexpected_artifact", f"unexpected wheel: {unexpected[0]}")
    paths = [wheelhouse / item["filename"] for item in dependencies]
    for path, item in zip(paths, dependencies, strict=True):
        verify_wheel(path, item)
    return paths


def acquire_wheels(acquisition: Path, dependencies: list[dict[str, Any]]) -> list[Path]:
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    result: list[Path] = []
    for item in dependencies:
        url = item["acquisition_url"]
        if not url.startswith("https://files.pythonhosted.org/"):
            raise ProvisionError("internal_failure", "locked acquisition URL is not authorized")
        path = acquisition / item["filename"]
        try:
            request = urllib.request.Request(url, headers={"User-Agent": "Templarity-T4.5.5-provisioner"})
            with opener.open(request, timeout=30) as response, path.open("xb") as output:
                if response.geturl() != url:
                    raise ProvisionError("acquisition_failed", "dependency acquisition redirected")
                remaining = item["bytes"] + 1
                while remaining:
                    chunk = response.read(min(65536, remaining))
                    if not chunk:
                        break
                    output.write(chunk)
                    remaining -= len(chunk)
        except (OSError, urllib.error.URLError) as error:
            raise ProvisionError("acquisition_failed", f"dependency acquisition failed: {item['name']}") from error
        verify_wheel(path, item)
        result.append(path)
    return result


def install_wheel(wheel: Path, site_packages: Path) -> None:
    try:
        with ZipFile(wheel) as archive:
            for member in archive.infolist():
                path = PurePosixPath(member.filename)
                if (path.is_absolute() or not path.parts or any(part in ("", ".", "..") for part in path.parts) or
                        ".data" in path.parts or stat.S_ISLNK(member.external_attr >> 16)):
                    raise ProvisionError("dependency_installation_failed", "wheel contains an unsafe member")
                target = site_packages.joinpath(*path.parts)
                if not inside(target, site_packages):
                    raise ProvisionError("dependency_installation_failed", "wheel member escapes site-packages")
                if member.is_dir():
                    target.mkdir(parents=True, exist_ok=True)
                    continue
                target.parent.mkdir(parents=True, exist_ok=True)
                if target.exists():
                    raise ProvisionError("dependency_installation_failed", "wheel members overlap")
                with archive.open(member) as source, target.open("xb") as output:
                    shutil.copyfileobj(source, output)
    except ProvisionError:
        raise
    except (OSError, ValueError) as error:
        raise ProvisionError("dependency_installation_failed", f"cannot install wheel: {wheel.name}") from error


def record_hash(data: bytes) -> str:
    encoded = base64.urlsafe_b64encode(hashlib.sha256(data).digest()).rstrip(b"=").decode("ascii")
    return "sha256=" + encoded


def install_worker(worker_source: Path, site_packages: Path) -> None:
    package = site_packages / "templarity_worker"
    distribution = site_packages / "templarity_worker_v0_2-0.2.0.dist-info"
    try:
        package.mkdir()
        records: list[tuple[str, str, int]] = []
        for name in ("__init__.py", "__main__.py", "engine.py", "main.py"):
            data = (worker_source / name).read_bytes()
            target = package / name
            target.write_bytes(data)
            records.append((f"templarity_worker/{name}", record_hash(data), len(data)))
        metadata = (
            "Metadata-Version: 2.4\nName: templarity-worker-v0-2\nVersion: 0.2.0\n"
            "Requires-Python: >=3.11\nRequires-Dist: Jinja2==3.1.6\n"
            "Requires-Dist: MarkupSafe==3.0.3\n\n"
        ).encode("utf-8")
        wheel = b"Wheel-Version: 1.0\nGenerator: Templarity-T4.5.5\nRoot-Is-Purelib: true\nTag: py3-none-any\n"
        installer = b"Templarity-T4.5.5\n"
        distribution.mkdir()
        for name, data in (("METADATA", metadata), ("WHEEL", wheel), ("INSTALLER", installer)):
            (distribution / name).write_bytes(data)
            records.append((f"{distribution.name}/{name}", record_hash(data), len(data)))
        record_name = f"{distribution.name}/RECORD"
        record = "".join(f"{name},{digest},{size}\n" for name, digest, size in records)
        record += f"{record_name},,\n"
        (distribution / "RECORD").write_text(record, encoding="utf-8", newline="\n")
    except (OSError, UnicodeError) as error:
        raise ProvisionError("worker_installation_failed", "cannot install worker artifact") from error


def environment_site_packages(root: Path) -> Path:
    python = root / "bin" / "python"
    source = "import sysconfig;print(sysconfig.get_path('purelib'))"
    result = run_checked([os.fspath(python), "-I", "-c", source],
                         reason="environment_creation_failed", timeout=10)
    try:
        site_packages = Path(result.stdout.decode("utf-8").strip())
    except UnicodeError as error:
        raise ProvisionError("environment_creation_failed", "site-packages path is not UTF-8") from error
    if not site_packages.is_absolute() or not inside(site_packages, root):
        raise ProvisionError("environment_creation_failed", "venv site-packages escapes staged root")
    return site_packages


def validate_imports(root: Path) -> None:
    source = r'''
import importlib.metadata as metadata
import importlib.util
import json
from pathlib import Path
import site
import sys
import jinja2
import markupsafe
import templarity_worker
root=Path(sys.argv[1]).resolve()
external=[]
for item in sys.path:
    if "site-packages" in item and not Path(item).resolve().is_relative_to(root): external.append(item)
value={
 "implementation":sys.implementation.name,
 "major":sys.version_info.major,
 "minor":sys.version_info.minor,
 "isolated":bool(sys.flags.isolated),
 "user_site":bool(site.ENABLE_USER_SITE),
 "prefix":str(Path(sys.prefix).resolve()),
 "external_site_paths":external,
 "versions":{
  "Jinja2":metadata.version("Jinja2"),
  "MarkupSafe":metadata.version("MarkupSafe"),
  "templarity-worker-v0-2":metadata.version("templarity-worker-v0-2"),
 },
 "origins":{
  "Jinja2":str(Path(jinja2.__file__).resolve()),
  "MarkupSafe":str(Path(markupsafe.__file__).resolve()),
  "templarity-worker-v0-2":str(Path(templarity_worker.__file__).resolve()),
 },
 "forbidden":{name:importlib.util.find_spec(name) is not None for name in ("pip","setuptools","transformers","tokenizers")},
}
print(json.dumps(value,sort_keys=True,separators=(",",":")))
'''
    result = run_checked([os.fspath(root / "bin" / "python"), "-I", "-c", source, os.fspath(root)],
                         reason="import_validation_failed", timeout=15)
    try:
        value = json.loads(result.stdout.decode("utf-8"), object_pairs_hook=strict_pairs)
    except (UnicodeError, json.JSONDecodeError, ProvisionError) as error:
        raise ProvisionError("import_validation_failed", "validation output is invalid") from error
    origins = value.get("origins", {})
    expected_versions = {"Jinja2": "3.1.6", "MarkupSafe": "3.0.3",
                         "templarity-worker-v0-2": "0.2.0"}
    if (value.get("implementation") != "cpython" or
            (value.get("major"), value.get("minor")) != QUALIFIED_MAJOR_MINOR or
            not value.get("isolated") or value.get("user_site") or
            Path(value.get("prefix", "")) != root.resolve() or
            value.get("external_site_paths") or value.get("versions") != expected_versions or
            set(origins) != set(expected_versions) or
            any(not inside(Path(path), root.resolve()) for path in origins.values()) or
            any(value.get("forbidden", {}).values())):
        raise ProvisionError("import_validation_failed", "staged environment is not closed and isolated")


def validate_runtime(root: Path, validator: Path) -> None:
    if not validator.is_absolute() or not validator.is_file() or validator.is_symlink():
        raise ProvisionError("readiness_validation_failed", "native readiness validator is unavailable")
    run_checked([os.fspath(validator), os.fspath(root)], reason="readiness_validation_failed",
                timeout=20)


def write_marker(root: Path, managed_root: Path) -> None:
    value = {
        "schema": MARKER_SCHEMA,
        "managed_root": str(managed_root),
        "interpreter": "cpython-3.14",
        "worker_distribution": "templarity-worker-v0-2==0.2.0",
        "worker_artifact_identity":
            "sha256:59a53f259b7db87690aaa863b1e32c29299880605e512a91f3f3c575bfc061af",
        "dependencies": ["Jinja2==3.1.6", "MarkupSafe==3.0.3"],
    }
    try:
        marker_path(root).write_bytes(canonical_json(value))
    except OSError as error:
        raise ProvisionError("publication_failed", "cannot write ready marker") from error


def rename_exchange(first: Path, second: Path) -> None:
    if sys.platform != "linux":
        raise ProvisionError("publication_failed", "atomic rebuild exchange is not qualified")
    libc = ctypes.CDLL(None, use_errno=True)
    function = getattr(libc, "renameat2", None)
    if function is None:
        raise ProvisionError("publication_failed", "renameat2 is unavailable")
    function.argtypes = [ctypes.c_int, ctypes.c_char_p, ctypes.c_int, ctypes.c_char_p,
                         ctypes.c_uint]
    function.restype = ctypes.c_int
    result = function(-100, os.fsencode(first), -100, os.fsencode(second), 2)
    if result != 0:
        error = ctypes.get_errno()
        raise ProvisionError("publication_failed", f"atomic rebuild exchange failed: errno {error}")


class Provisioner:
    def __init__(self, *, destination: Path, interpreter: Path, lock_path: Path,
                 worker_source: Path, validator: Path, wheelhouse: Path | None,
                 allow_acquisition: bool, fault: FaultHook | None = None) -> None:
        self.destination = destination
        self.interpreter = interpreter
        self.lock_path = lock_path
        self.worker_source = worker_source
        self.validator = validator
        self.wheelhouse = wheelhouse
        self.allow_acquisition = allow_acquisition
        self.fault = fault or (lambda _phase: None)

    def validate_ready(self, root: Path) -> None:
        validate_imports(root)
        validate_runtime(root, self.validator)

    def prepare(self, operation: str) -> tuple[str, str]:
        before = basic_state(self.destination)
        if operation == "install" and before == "ready":
            self.validate_ready(self.destination)
            return before, "already_ready"
        if operation == "install" and before == "invalid":
            raise ProvisionError("invalid_existing_root", "install target exists without valid ownership")
        if operation == "rebuild":
            if before != "ready":
                raise ProvisionError("rebuild_requires_ready", "rebuild requires an owned ready root")
            self.validate_ready(self.destination)
        return before, "stage"

    def stage_and_publish(self, operation: str) -> tuple[str, str]:
        before, action = self.prepare(operation)
        if action == "already_ready":
            return before, action
        self.fault("destination_validation")
        probe_interpreter(self.interpreter)
        self.fault("interpreter_selection")
        lock = verify_lock(self.lock_path, self.worker_source)
        dependencies = lock["dependencies"]
        parent = self.destination.parent
        staging: Path | None = Path(tempfile.mkdtemp(
            prefix=f".{self.destination.name}.templarity-stage-", dir=parent))
        acquisition: Path | None = None
        try:
            if self.wheelhouse is not None:
                wheels = closed_wheelhouse(self.wheelhouse, dependencies)
            elif self.allow_acquisition:
                acquisition = Path(tempfile.mkdtemp(
                    prefix=f".{self.destination.name}.templarity-acquire-", dir=parent))
                wheels = acquire_wheels(acquisition, dependencies)
            else:
                raise ProvisionError("dependency_source_not_authorized",
                                     "no offline wheelhouse or acquisition authorization")
            self.fault("dependency_source_validation")
            run_checked([os.fspath(self.interpreter), "-I", "-m", "venv", "--without-pip",
                         os.fspath(staging)], reason="environment_creation_failed", timeout=30)
            self.fault("environment_creation")
            site_packages = environment_site_packages(staging)
            for wheel in wheels:
                install_wheel(wheel, site_packages)
            self.fault("dependency_installation")
            install_worker(self.worker_source, site_packages)
            self.fault("worker_installation")
            validate_imports(staging)
            self.fault("import_validation")
            validate_runtime(staging, self.validator)
            self.fault("readiness_validation")
            if acquisition is not None:
                acquisition_to_remove = acquisition
                acquisition = None
                try:
                    self.fault("acquisition_cleanup")
                    safe_cleanup(acquisition_to_remove, parent,
                                 f".{self.destination.name}.templarity-acquire-")
                except OSError as error:
                    raise ProvisionError(
                        "prepublication_cleanup_failed",
                        "cannot remove acquisition data before publication") from error
            write_marker(staging, self.destination)
            self.fault("immediately_before_publication")
            if operation == "install":
                try:
                    os.rename(staging, self.destination)
                except OSError as error:
                    raise ProvisionError("publication_failed", "fresh environment publication failed") from error
                staging = None
                return before, "installed"
            rename_exchange(staging, self.destination)
            old = staging
            staging = None
            try:
                self.fault("old_environment_cleanup")
                safe_cleanup(old, parent, f".{self.destination.name}.templarity-stage-")
            except (OSError, ProvisionError, RuntimeError) as error:
                try:
                    print("Templarity fallback provisioning: ready rebuild committed; "
                          f"old environment cleanup requires installer attention: {error}",
                          file=sys.stderr)
                except OSError:
                    pass
            return before, "rebuilt"
        finally:
            safe_cleanup(acquisition, parent, f".{self.destination.name}.templarity-acquire-")
            safe_cleanup(staging, parent, f".{self.destination.name}.templarity-stage-")


def perform(*, operation: str, policy: str | None, context: str, destination_raw: str,
            interpreter: Path | None, lock_path: Path | None, worker_source: Path | None,
            validator: Path | None, wheelhouse: Path | None, allow_acquisition: bool,
            fault: FaultHook | None = None) -> tuple[dict[str, Any], int]:
    destination: Path | None = None
    state_before = "unknown"
    acquisition = "offline" if wheelhouse is not None else (
        "authorized" if allow_acquisition else "none")
    try:
        validate_invocation(operation, policy, context)
    except ValueError:
        raise
    except ProvisionError as error:
        if error.diagnostic:
            print(f"Templarity fallback provisioning: {error.diagnostic}", file=sys.stderr)
        return make_report(
            operation=operation, policy=policy, context=context,
            outcome="failed", reason=error.reason, state_before="unknown",
            state_after="unknown", acquisition=(acquisition if operation == "install" else None),
            managed_root=None, native_install_continues=False), 1
    if operation == "install" and policy == "OFF":
        return make_report(operation=operation, policy=policy, context=context,
                           outcome="native_only", reason="off", state_before="unknown",
                           state_after="unknown", acquisition="none", managed_root=None,
                           native_install_continues=True), 0
    try:
        destination = validate_destination(destination_raw)
        state_before = basic_state(destination)
        if operation == "status":
            if state_before == "absent":
                return make_report(operation=operation, policy=None, context=context,
                                   outcome="absent", reason="absent", state_before="absent",
                                   state_after="absent", acquisition=None, managed_root=None,
                                   native_install_continues=True), 0
            if state_before != "ready" or validator is None:
                return make_report(operation=operation, policy=None, context=context,
                                   outcome="invalid", reason="invalid_existing_root",
                                   state_before=state_before, state_after="invalid",
                                   acquisition=None, managed_root=None,
                                   native_install_continues=True), 1
            validate_imports(destination)
            validate_runtime(destination, validator)
            return make_report(operation=operation, policy=None, context=context,
                               outcome="ready", reason="ready", state_before="ready",
                               state_after="ready", acquisition=None,
                               managed_root=destination, native_install_continues=True), 0
        if operation == "remove":
            if state_before == "absent":
                return make_report(operation=operation, policy=None, context=context,
                                   outcome="absent", reason="absent", state_before="absent",
                                   state_after="absent", acquisition=None, managed_root=None,
                                   native_install_continues=True), 0
            if state_before != "ready":
                raise ProvisionError("invalid_existing_root", "remove target is not owned")
            shutil.rmtree(destination)
            return make_report(operation=operation, policy=None, context=context,
                               outcome="removed", reason="removed", state_before="ready",
                               state_after="absent", acquisition=None, managed_root=None,
                               native_install_continues=True), 0
        if None in (interpreter, lock_path, worker_source, validator):
            raise ProvisionError("no_compatible_interpreter", "provisioning inputs are incomplete")
        provisioner = Provisioner(destination=destination, interpreter=interpreter,
                                  lock_path=lock_path, worker_source=worker_source,
                                  validator=validator, wheelhouse=wheelhouse,
                                  allow_acquisition=allow_acquisition, fault=fault)
        before, reason = provisioner.stage_and_publish(operation)
        return make_report(operation=operation, policy=policy, context=context,
                           outcome="ready", reason=reason, state_before=before,
                           state_after="ready", acquisition=acquisition,
                           managed_root=destination, native_install_continues=True), 0
    except ProvisionError as error:
        if error.diagnostic:
            print(f"Templarity fallback provisioning: {error.diagnostic}", file=sys.stderr)
        state_after = basic_state(destination) if destination is not None else "unknown"
        if operation == "status":
            status_after = "invalid" if destination is not None else "unknown"
            return make_report(operation=operation, policy=None, context=context,
                               outcome="invalid", reason=error.reason,
                               state_before=state_before, state_after=status_after,
                               acquisition=None, managed_root=None,
                               native_install_continues=True), 1
        parent_auto = operation == "install" and policy == "AUTO" and context == "parent_install"
        if parent_auto:
            return make_report(operation=operation, policy=policy, context=context,
                               outcome="native_only", reason=error.reason,
                               state_before=state_before, state_after=state_after,
                               acquisition=acquisition, managed_root=None,
                               native_install_continues=True), 0
        return make_report(operation=operation, policy=policy, context=context,
                           outcome="failed", reason=error.reason, state_before=state_before,
                           state_after=state_after, acquisition=acquisition,
                           managed_root=None, native_install_continues=False), 1
    except Exception as error:  # Last-resort closed report for installer integration.
        print(f"Templarity fallback provisioning: internal failure: {error}", file=sys.stderr)
        state_after = basic_state(destination) if destination is not None else "unknown"
        parent_auto = operation == "install" and policy == "AUTO" and context == "parent_install"
        outcome = "native_only" if parent_auto else "failed"
        return make_report(operation=operation, policy=policy, context=context,
                           outcome=outcome, reason="internal_failure", state_before=state_before,
                           state_after=state_after, acquisition=acquisition,
                           managed_root=None, native_install_continues=parent_auto), (0 if parent_auto else 1)


def main() -> int:
    parser = argparse.ArgumentParser(description="Private Templarity fallback provisioner")
    parser.add_argument("operation", choices=("install", "rebuild", "status", "remove"))
    parser.add_argument("--policy", choices=("AUTO", "REQUIRED", "OFF"))
    parser.add_argument("--context", choices=("parent_install", "maintenance"),
                        default="maintenance")
    parser.add_argument("--destination", required=True)
    parser.add_argument("--interpreter", type=Path)
    parser.add_argument("--lock", type=Path)
    parser.add_argument("--worker-source", type=Path)
    parser.add_argument("--validator", type=Path)
    parser.add_argument("--wheelhouse", type=Path)
    parser.add_argument("--allow-acquisition", action="store_true")
    arguments = parser.parse_args()
    report, status = perform(
        operation=arguments.operation, policy=arguments.policy, context=arguments.context,
        destination_raw=arguments.destination, interpreter=arguments.interpreter,
        lock_path=arguments.lock, worker_source=arguments.worker_source,
        validator=arguments.validator, wheelhouse=arguments.wheelhouse,
        allow_acquisition=arguments.allow_acquisition)
    sys.stdout.buffer.write(canonical_json(report))
    return status


if __name__ == "__main__":
    raise SystemExit(main())
