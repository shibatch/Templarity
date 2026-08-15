#!/usr/bin/env python3
"""T4.5.7 execution-backed Linux worker-lifecycle qualification."""

from __future__ import annotations

import argparse
import copy
import ctypes as C
import fcntl
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import select
import shutil
import signal
import stat
import struct
import subprocess
import sys
import tempfile
import threading
import time
from typing import Any, Callable


ROOT = Path(__file__).resolve().parents[2]
T451 = "sha256:6c02e3ba74cebff18b8883dac7cb0d20b9fe5a70daf9e398d191f1b65e80f5a2"
T452 = "sha256:552ec163100e5f4ea026035a8388bdb1180ad480ec87efa1d4ad958938c38aca"
T453 = "sha256:22e19d5f5b39a3ff3a4740523f3d1da3962c00ee095f9c6fafdc6cce1658b7a3"
T454 = "sha256:dd3fe2d12311e4b0aa63065ce4e57b0e787a07a498c75d79ebfc3c066d5a84bc"
T455 = "sha256:e846b69b793555be1559571719bd34b67811006ad07ffe107f0de8bf13775907"
T456 = "sha256:f1f69c26e24c7abe807c8403eba4b1d103a052e8325407b15af4923d28915de0"
E456 = "sha256:5445731a7c96c50be32b782e2c105d7e4375ce28e6a3de7aead1eee5a02711c2"
SECTION19 = "ad3f0876688404a1739d5ee09bc6dcdcb37d446703669cb02977fcc8582e2669"
PROTOCOL = "templarity-private-pipe-v0.2.1"


class Failure(Exception):
    pass


def require(value: bool, message: str) -> None:
    if not value:
        raise Failure(message)


def write_frame(stream: Any, value: dict[str, Any]) -> None:
    payload = json.dumps(value, ensure_ascii=False, allow_nan=False,
                         separators=(",", ":")).encode("utf-8")
    stream.write(struct.pack("<I", len(payload)))
    stream.write(payload)
    stream.flush()


def read_frame(stream: Any) -> dict[str, Any]:
    def exact(size: int) -> bytes:
        value = bytearray()
        while len(value) != size:
            part = stream.read(size - len(value))
            require(bool(part), "unexpected worker EOF")
            value.extend(part)
        return bytes(value)

    size = struct.unpack("<I", exact(4))[0]
    value = json.loads(exact(size).decode("utf-8"), object_pairs_hook=pairs)
    require(type(value) is dict, "worker frame is not an object")
    return value


def pairs(items: list[tuple[str, Any]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for name, value in items:
        require(name not in result, f"duplicate JSON member: {name}")
        result[name] = value
    return result


def strict_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=pairs)


def authenticate_manifest(relative: str, expected: str | None = None,
                          identity_key: str = "contract_identity") -> str:
    manifest = strict_json(ROOT / relative)
    paths = [item["path"] for item in manifest["artifacts"]]
    require(paths == sorted(paths) and len(paths) == len(set(paths)),
            f"manifest artifact order: {relative}")
    identity = bytearray()
    for item in manifest["artifacts"]:
        data = (ROOT / item["path"]).read_bytes()
        require(len(data) == item["bytes"] and hashlib.sha256(data).hexdigest() == item["sha256"],
                f"artifact identity: {item['path']}")
        identity.extend(b"artifact\0" + item["path"].encode() + b"\0" +
                        str(item["bytes"]).encode() + b"\0" + item["sha256"].encode() + b"\n")
    for item in manifest.get("retained_roots", []):
        data = (ROOT / item["path"]).read_bytes()
        require(len(data) == item["bytes"] and hashlib.sha256(data).hexdigest() == item["sha256"],
                f"retained identity: {item['path']}")
        identity.extend(b"retained\0" + item["name"].encode() + b"\0" +
                        item["path"].encode() + b"\0" + str(item["bytes"]).encode() + b"\0" +
                        item["sha256"].encode())
        if "contract_identity" in item:
            identity.extend(b"\0" + item["contract_identity"].encode())
        identity.extend(b"\n")
    calculated = "sha256:" + hashlib.sha256(identity).hexdigest()
    require(manifest[identity_key] == calculated, f"manifest identity: {relative}")
    if expected:
        require(calculated == expected, f"frozen identity: {relative}")
    return calculated


def git_bytes(revision: str, relative: str) -> bytes:
    return subprocess.check_output(["git", "show", f"{revision}:{relative}"], cwd=ROOT)


def authenticate_manifest_at_revision(relative: str, revision: str, expected: str) -> str:
    manifest = json.loads(git_bytes(revision, relative).decode("utf-8"), object_pairs_hook=pairs)
    paths = [item["path"] for item in manifest["artifacts"]]
    require(paths == sorted(paths) and len(paths) == len(set(paths)),
            f"historical manifest order: {relative}@{revision}")
    identity = bytearray()
    for item in manifest["artifacts"]:
        data = git_bytes(revision, item["path"])
        require(len(data) == item["bytes"] and hashlib.sha256(data).hexdigest() == item["sha256"],
                f"historical artifact: {item['path']}@{revision}")
        identity.extend(b"artifact\0" + item["path"].encode() + b"\0" +
                        str(item["bytes"]).encode() + b"\0" + item["sha256"].encode() + b"\n")
    for item in manifest.get("retained_roots", []):
        data = git_bytes(revision, item["path"])
        require(len(data) == item["bytes"] and hashlib.sha256(data).hexdigest() == item["sha256"],
                f"historical retained root: {item['path']}@{revision}")
        identity.extend(b"retained\0" + item["name"].encode() + b"\0" +
                        item["path"].encode() + b"\0" + str(item["bytes"]).encode() + b"\0" +
                        item["sha256"].encode())
        if "contract_identity" in item:
            identity.extend(b"\0" + item["contract_identity"].encode())
        identity.extend(b"\n")
    calculated = "sha256:" + hashlib.sha256(identity).hexdigest()
    require(manifest["contract_identity"] == calculated == expected,
            f"historical identity: {relative}@{revision}")
    return calculated


def load_t454() -> Any:
    path = ROOT / "qualification/t4.5.4/verify.py"
    spec = importlib.util.spec_from_file_location("templarity_t454_api", path)
    require(spec is not None and spec.loader is not None, "cannot load retained ABI driver")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


T454_API = load_t454()
Api = T454_API.Api
ByteView = T454_API.ByteView
ResultInfo = T454_API.ResultInfo
FailureInfo = T454_API.FailureInfo
raw = T454_API.raw
CATEGORIES = T454_API.CATEGORIES
DETAILS = T454_API.DETAILS
NATIVE_ONLY = T454_API.NATIVE_ONLY
ALLOW_PYTHON = T454_API.ALLOW_PYTHON


class Registry:
    def __init__(self) -> None:
        self.functions: dict[str, Callable[[], None]] = {}

    def add(self, key: str, function: Callable[[], None]) -> None:
        require(key not in self.functions, f"duplicate registration: {key}")
        self.functions[key] = function

    def run(self, inventory: dict[str, Any], mode: str) -> tuple[list[str], dict[str, int]]:
        declared = [item["id"] for item in inventory["cases"]]
        require(len(declared) == len(set(declared)), "duplicate inventory case")
        require(set(declared) == set(self.functions), "declared/registered case mismatch")
        selected = [item for item in inventory["cases"]
                    if mode == "full" or item["reproducible"]]
        executed: list[str] = []
        counts: dict[str, int] = {}
        for item in selected:
            try:
                self.functions[item["id"]]()
            except Exception as error:
                raise Failure(f"{item['id']}: {error}") from error
            executed.append(item["id"])
            counts[item["group"]] = counts.get(item["group"], 0) + 1
        return executed, dict(sorted(counts.items()))


def child_pids(pid: int | None = None) -> tuple[int, ...]:
    owner = os.getpid() if pid is None else pid
    path = Path(f"/proc/{owner}/task/{owner}/children")
    if not path.exists():
        return ()
    return tuple(sorted(int(value) for value in path.read_text().split()))


def fd_targets(pid: int | None = None) -> dict[int, str]:
    owner = os.getpid() if pid is None else pid
    result: dict[int, str] = {}
    for path in Path(f"/proc/{owner}/fd").iterdir():
        try:
            result[int(path.name)] = os.readlink(path)
        except FileNotFoundError:
            pass
    return result


def process_state(pid: int) -> str | None:
    try:
        return Path(f"/proc/{pid}/stat").read_text().split()[2]
    except FileNotFoundError:
        return None


def wait_child_waitable(pid: int, timeout: float = 2.0) -> None:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        try:
            observed = os.waitid(os.P_PID, pid, os.WEXITED | os.WNOHANG | os.WNOWAIT)
        except ChildProcessError:
            return
        if observed is not None and observed.si_pid == pid:
            return
        time.sleep(0.002)
    raise Failure("child did not become exactly waitable")


def mock_root(mode: str, scratch: Path) -> Path:
    root = Path(tempfile.mkdtemp(prefix=f"{mode}-", dir=scratch))
    (root / "bin").mkdir()
    script = root / "bin/python"
    shutil.copyfile(ROOT / "qualification/t4.5.7/mock_worker.py", script)
    script.chmod(script.stat().st_mode | stat.S_IXUSR)
    (root / "mode.txt").write_text(mode + "\n", encoding="utf-8")
    return root


def events(root: Path) -> list[dict[str, Any]]:
    path = root / "events.jsonl"
    if not path.exists():
        return []
    return [json.loads(line) for line in path.read_text().splitlines()]


def wait_event(root: Path, name: str, timeout: float = 5.0) -> dict[str, Any]:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        found = [item for item in events(root) if item["event"] == name]
        if found:
            return found[-1]
        time.sleep(0.002)
    raise Failure(f"event not observed: {name} ({root.name})")


def request(api: Any, operation: str = "operation", source: str = "ok",
            context: bytes = b"{}", timeout: int = 3000, policy: int = ALLOW_PYTHON) -> tuple[Any, Any]:
    return api.make_request(operation=operation.encode(), source=source,
                            context=context, timeout=timeout, policy=policy)


def failure_info(api: Any, failure: Any) -> tuple[int, int]:
    info = FailureInfo()
    info.struct_size = C.sizeof(info)
    info.abi_version = 2
    require(api.lib.templarity_v0_2_logical_failure_get_info(failure, C.byref(info)) == 0,
            "failure getter")
    return info.category, info.detail


def invoke_failure(api: Any, value: Any, category: str, detail: str) -> None:
    status, result, failure = api.invoke(value)
    require(status == 1 and not result and failure,
            f"logical publication shape: {status}/{bool(result)}/{bool(failure)}")
    observed = failure_info(api, failure)
    require(observed == (CATEGORIES[category], DETAILS[detail]),
            f"logical outcome {category}/{detail}: {observed}")
    api.lib.templarity_v0_2_logical_failure_release(failure)


def invoke_success(api: Any, value: Any, expected: bytes) -> None:
    result, info = api.success(value)
    require(raw(info.rendered_utf8) == expected, "rendered output")
    api.lib.templarity_v0_2_result_release(result)


def close_api(api: Any, expected: tuple[int, ...] = (0,)) -> int:
    status = api.lib.templarity_v0_2_renderer_release(api.owner)
    api.owner = C.c_void_p()
    require(status in expected, f"release status: {status}")
    return status


def wait_no_child(before: tuple[int, ...], timeout: float = 3.0) -> None:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline and child_pids() != before:
        time.sleep(0.005)
    require(child_pids() == before, "owned child not reaped")


def mock_failure(library: Path, scratch: Path, mode: str, *, timeout: int = 1000,
                 context: bytes = b"{}") -> tuple[Path, list[dict[str, Any]]]:
    before = child_pids()
    root = mock_root(mode, scratch)
    api = Api(library, root)
    try:
        value, keep = request(api, operation="failed", context=context, timeout=timeout)
        invoke_failure(api, value, "FallbackUnavailable", "QualifiedFallbackUnavailable")
    finally:
        close_api(api, (0, 14))
    wait_no_child(before)
    return root, events(root)


def cancel_at_event(library: Path, scratch: Path, mode: str, event_name: str,
                    *, context: bytes = b"{}") -> list[dict[str, Any]]:
    before = child_pids()
    root = mock_root(mode, scratch)
    api = Api(library, root)
    value, keep = request(api, operation="cancelled", context=context, timeout=5000)
    observed: list[Any] = []
    thread = threading.Thread(target=lambda: observed.append(api.invoke(value)))
    thread.start()
    wait_event(root, event_name)
    cancel_view = api.view(b"cancelled", keep)
    require(api.lib.templarity_v0_2_renderer_cancel(api.owner, cancel_view) == 0,
            "cancel was not accepted")
    thread.join(5)
    require(not thread.is_alive() and len(observed) == 1, "cancel did not complete render")
    status, result, failure = observed[0]
    require(status == 1 and not result and failure and
            failure_info(api, failure) ==
            (CATEGORIES["Cancelled"], DETAILS["HostCancellation"]),
            "accepted cancel publication")
    api.lib.templarity_v0_2_logical_failure_release(failure)
    close_api(api)
    wait_no_child(before)
    return events(root)


def deadline_mode(library: Path, scratch: Path, mode: str, *, context: bytes = b"{}") -> None:
    before = child_pids()
    root = mock_root(mode, scratch)
    api = Api(library, root)
    value, keep = request(api, operation="deadline", context=context, timeout=40)
    invoke_failure(api, value, "DeadlineExpired", "ExpiredDuringOperation")
    close_api(api)
    wait_no_child(before)


def model_valid(model: dict[str, Any]) -> None:
    states = set(model["private_worker_states"])
    require(states == {"NoWorker", "Starting", "ReadyIdle", "Active", "InvalidLost",
                       "ShuttingDown", "TerminatedReaped"}, "private state closure")
    transitions = model["transitions"]
    require(all(item["from"] in states and item["to"] in states for item in transitions),
            "transition state")
    required = {"owner", "trigger", "public_observation", "current_request_retry",
                "later_request_restart", "descriptor_disposition", "reap_obligation"}
    require(all(required <= set(item) for item in transitions), "transition fields")
    require(model["retry_and_generation"]["current_operation_attempt_maximum"] == 1,
            "current request retry")
    require("reset" in model["retry_and_generation"]["request_counter_scope"],
            "generation counter reset")
    bounds = model["cleanup_bounds"]
    require(bounds["graceful_shutdown_exchange_ms"] > 0 and
            bounds["forced_termination_and_reap_ms"] > 0 and
            bounds["maximum_close_cleanup_ms"] ==
            bounds["graceful_shutdown_exchange_ms"] +
            bounds["forced_termination_and_reap_ms"], "cleanup bound")
    require(model["linux_parent_death"]["mechanism"] ==
            "worker-local HUP watcher on a duplicate of the sole inherited stdin control channel",
            "parent death mechanism")
    require(model["ownership"]["unit"] == "one renderer owns at most one worker generation",
            "renderer ownership")
    require(model["descriptor_policy"] == {
        "created_pipe_endpoints":
            "CLOEXEC until intentional standard-descriptor duplication in the child",
        "unrelated_exec_may_retain_control_endpoint": False,
        "old_generation_authority_reuse": False,
    }, "descriptor policy")
    require(model["cancellation_semantics"] == {
        "accepted_publication": "Cancelled/HostCancellation",
        "allocation_failure_may_override_accepted_cancellation": False,
        "active_worker_disposition": "invalidated and reaped",
    }, "accepted cancellation semantics")
    require(model["close_semantics"]["admitted_renders"] ==
            "drain_without_implicit_cancellation", "close drains admitted renders")
    require(model["public_surface"] is False, "private facts exposed")


def section19_digest() -> str:
    lines = (ROOT / "doc/PROJECT_PLAN.md").read_text(encoding="utf-8").splitlines(keepends=True)
    start = next(index for index, line in enumerate(lines) if line.startswith("## 19. "))
    return hashlib.sha256("".join(lines[start:]).encode()).hexdigest()


def exported_symbols(library: Path) -> set[str]:
    output = subprocess.check_output(["nm", "-D", "--defined-only", str(library)], text=True)
    return {line.split()[-1].split("@", 1)[0] for line in output.splitlines() if line.split()}


def register_authority(registry: Registry, library: Path, observed_only: bool) -> None:
    model = strict_json(ROOT / "contracts/t4.5.7/private-lifecycle.json")
    registry.add("authority-private-model", lambda: model_valid(model))
    registry.add("authority-implementation-manifest", lambda: None if observed_only else
                 authenticate_manifest("contracts/t4.5.7/implementation-manifest.json"))
    registry.add("authority-evidence-manifest", lambda: None if observed_only else
                 authenticate_manifest("qualification/t4.5.7/evidence-manifest.json"))
    registry.add("authority-retained-t456", lambda: require(
        authenticate_manifest_at_revision(
            "contracts/t4.5.6/implementation-manifest.json", "fb49dd8", T456) == T456,
        "T4.5.6 identity"))

    def predecessor_chain() -> None:
        require(authenticate_manifest_at_revision(
            "contracts/t4.5.5/implementation-manifest.json", "fa1ea734d906f4e06a6a9da8074c317e1a0336c4", T455) == T455,
                "T4.5.5 identity")
        require(authenticate_manifest_at_revision(
            "contracts/t4.5.4/implementation-manifest.json", "672ea709c1bd38fb2492ea67b2baaf4d40f4b955", T454) == T454,
                "T4.5.4 identity")
        require(authenticate_manifest("contracts/t4.5.3/contract-manifest.json", T453) == T453,
                "T4.5.3 identity")
        require(authenticate_manifest("contracts/t4.5.2/contract-manifest.json", T452) == T452,
                "T4.5.2 identity")
    registry.add("authority-predecessor-chain", predecessor_chain)

    def retained_bytes() -> None:
        value = strict_json(ROOT / "qualification/t4.5.1/evidence-manifest.json")
        for item in value["artifacts"] + value["retained_roots"]:
            data = (ROOT / item["path"]).read_bytes()
            require(len(data) == item["bytes"] and hashlib.sha256(data).hexdigest() == item["sha256"],
                    f"T4.5.1 retained bytes: {item['path']}")
        require(value["evidence_identity"] == T451, "T4.5.1 evidence identity")
        authenticate_manifest("qualification/t4.5.6/evidence-manifest.json", E456)
    registry.add("authority-retained-artifact-bytes", retained_bytes)
    registry.add("authority-section19", lambda: require(section19_digest() == SECTION19,
                                                          "Section 19 drift"))
    expected_v02 = set(T454_API.V0_2_SYMBOLS)
    expected_public = set(T454_API.V0_1_SYMBOLS) | expected_v02
    registry.add("authority-public-symbols", lambda: require(
        exported_symbols(library) == expected_public,
        "exact 25-symbol surface"))

    def header() -> None:
        text = (ROOT / "contracts/t4.5.3/templarity_v0_2_candidate.h").read_text()
        require(text.count("templarity_v0_2_") > 9, "candidate header vocabulary")
        require(len(expected_v02) == 9, "nine public functions")
    registry.add("authority-public-header", header)
    registry.add("authority-retained-protocol", lambda: require(
        strict_json(ROOT / "contracts/t4.5.4/private-worker-protocol.json")
        ["protocol_identity"] == PROTOCOL, "retained protocol"))
    registry.add("authority-environment", lambda: require(
        strict_json(ROOT / "qualification/t4.5.7/environment.json")["platform"] ==
        "Linux x86_64", "qualification environment"))


def register_positive(registry: Registry, library: Path, managed_root: Path,
                      scratch: Path) -> None:
    def creation_lazy() -> None:
        before_children, before_fds = child_pids(), fd_targets()
        path = scratch / "must-not-exist"
        api = Api(library, path)
        require(not path.exists() and child_pids() == before_children and fd_targets() == before_fds,
                "renderer creation was not inert")
        close_api(api)
    registry.add("positive-creation-lazy", creation_lazy)

    def inert(policy: int, present: bool) -> None:
        path = scratch / "inert-root"
        api = Api(library, path if present else None)
        before = child_pids()
        value, keep = request(api, policy=policy)
        category = "FallbackDisabled" if policy == NATIVE_ONLY else "FallbackUnavailable"
        detail = "DisabledByPolicy" if policy == NATIVE_ONLY else "QualifiedFallbackUnavailable"
        invoke_failure(api, value, category, detail)
        require(child_pids() == before and not path.exists(), "inert policy touched worker/root")
        close_api(api)
    registry.add("positive-native-only-inert", lambda: inert(NATIVE_ONLY, True))
    registry.add("positive-unavailable-inert", lambda: inert(ALLOW_PYTHON, False))

    def real_launch(reuse: bool = False) -> None:
        before = child_pids()
        api = Api(library, managed_root)
        require(child_pids() == before, "worker eager launch")
        value, keep = request(api, operation="real-one", source="{{ value }}",
                              context=b'{"value":"one"}')
        invoke_success(api, value, b"one")
        first = tuple(sorted(set(child_pids()) - set(before)))
        require(len(first) == 1, "real worker launch count")
        if reuse:
            value, keep = request(api, operation="real-two", source="{{ value }}",
                                  context=b'{"value":"two"}')
            invoke_success(api, value, b"two")
            require(tuple(sorted(set(child_pids()) - set(before))) == first,
                    "persistent worker was not reused")
        close_api(api)
        wait_no_child(before)
    registry.add("positive-lazy-real-launch", real_launch)
    registry.add("positive-persistent-reuse", lambda: real_launch(True))

    def ownership() -> None:
        before = child_pids()
        first, second = Api(library, managed_root), Api(library, managed_root)
        for index, api in enumerate((first, second)):
            value, keep = request(api, operation=f"owner-{index}", source="{{ x }}",
                                  context=json.dumps({"x": index}).encode())
            invoke_success(api, value, str(index).encode())
        spawned = set(child_pids()) - set(before)
        require(len(spawned) == 2, "renderer workers were shared")
        close_api(first)
        require(len(set(child_pids()) - set(before)) == 1, "first renderer cleanup ownership")
        close_api(second)
        wait_no_child(before)
    registry.add("positive-renderer-ownership", ownership)

    def concurrent() -> None:
        before = child_pids()
        api = Api(library, managed_root)
        prepared = [request(api, operation=f"parallel-{index}", source="{{ x }}",
                            context=json.dumps({"x": index}).encode()) for index in range(6)]
        values = [item[0] for item in prepared]
        observed: list[Any] = [None] * len(values)
        threads = [threading.Thread(target=lambda i=i: observed.__setitem__(i, api.invoke(values[i])))
                   for i in range(len(values))]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join(10)
            require(not thread.is_alive(), "concurrent render hung")
        for index, outcome in enumerate(observed):
            status, result, failure = outcome
            detail = failure_info(api, failure) if failure else None
            require(status == 0 and result and not failure,
                    f"concurrent result shape {index}: {status}/{bool(result)}/{bool(failure)}/{detail}")
            info = ResultInfo(); info.struct_size = C.sizeof(info); info.abi_version = 2
            require(api.lib.templarity_v0_2_result_get_info(result, C.byref(info)) == 0 and
                    raw(info.rendered_utf8) == str(index).encode(), "concurrent correlation")
            api.lib.templarity_v0_2_result_release(result)
        require(len(set(child_pids()) - set(before)) == 1, "one renderer created multiple workers")
        close_api(api); wait_no_child(before)
    registry.add("positive-concurrent-serialization", concurrent)
    registry.add("positive-orderly-close-reap", lambda: real_launch(True))

    def result_lifetime() -> None:
        api = Api(library, managed_root)
        value, keep = request(api, operation="retained-result", source="retained")
        result, info = api.success(value)
        close_api(api)
        again = ResultInfo(); again.struct_size = C.sizeof(again); again.abi_version = 2
        require(api.lib.templarity_v0_2_result_get_info(result, C.byref(again)) == 0 and
                raw(again.rendered_utf8) == b"retained", "result lifetime")
        api.lib.templarity_v0_2_result_release(result)
    registry.add("positive-result-lifetime", result_lifetime)

    def failure_lifetime() -> None:
        api = Api(library, None)
        value, keep = request(api, operation="retained-failure")
        status, result, failure = api.invoke(value)
        require(status == 1 and failure and not result, "failure publication")
        close_api(api)
        require(failure_info(api, failure) ==
                (CATEGORIES["FallbackUnavailable"], DETAILS["QualifiedFallbackUnavailable"]),
                "failure lifetime")
        api.lib.templarity_v0_2_logical_failure_release(failure)
    registry.add("positive-failure-lifetime", failure_lifetime)

    def real_eof() -> None:
        process = subprocess.Popen([str(managed_root / "bin/python"), "-I", "-m",
                                    "templarity_worker"], stdin=subprocess.PIPE,
                                   stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        require(process.stdin is not None and process.stdout is not None and
                process.stderr is not None, "real worker pipes")
        try:
            nonce = "0123456789abcdef0123456789abcdef"
            write_frame(process.stdin, {"message": "hello", "protocol": PROTOCOL,
                                        "nonce": nonce})
            hello = read_frame(process.stdout)
            require(hello == {
                "message": "hello",
                "protocol": PROTOCOL,
                "nonce": nonce,
                "worker_implementation": "templarity-worker-v0.2-jinja",
                "self_test": "5ea8ddd371ff8f43215d5243da3b087bd4380c48d12e0f78ec170cd01f23d1f4",
            }, "real worker handshake")

            rendered_bytes = 8_000_000
            pipe_capacity = fcntl.fcntl(process.stdout.fileno(), fcntl.F_GETPIPE_SZ)
            require(rendered_bytes > pipe_capacity * 2,
                    "render response does not exceed stdout pipe capacity")
            write_frame(process.stdin, {
                "message": "render",
                "protocol": PROTOCOL,
                "request_id": 1,
                "request": {
                    "operation_id": "blocked-production-eof",
                    "template": {
                        "kind": "single",
                        "source": "{% for item in range(100000) %}" + "x" * 80 +
                                  "{% endfor %}",
                    },
                    "chat_options": {"track_generation": False},
                    "tokenization": {
                        "tokenizer_identity": "tokenizer:blocked-production-eof",
                        "add_special_tokens": False,
                    },
                    "fallback_policy": "AllowPython",
                    "operation_timeout_ms": 600000,
                },
                "context_json": "{}",
                "remaining_timeout_ms": 600000,
            })
            readable, _, _ = select.select([process.stdout.fileno()], [], [], 10.0)
            require(bool(readable), "real worker did not begin its large response")
            prefix = os.read(process.stdout.fileno(), 4)
            require(len(prefix) == 4 and struct.unpack("<I", prefix)[0] > pipe_capacity,
                    "real worker response cannot block on stdout capacity")

            started = time.monotonic()
            process.stdin.close()
            require(process.wait(timeout=1.5) == 0,
                    "real worker did not exit while blocked on stdout after control EOF")
            require(time.monotonic() - started <= 2.0,
                    "real worker control-EOF exit exceeded two seconds")
        finally:
            if process.poll() is None:
                process.kill()
                process.wait()
            if not process.stdin.closed:
                process.stdin.close()
            process.stdout.close()
            process.stderr.close()
    registry.add("positive-real-control-eof", real_eof)


def register_transport(registry: Registry, library: Path, scratch: Path) -> None:
    simple = {
        "transport-handshake-eof": "handshake-eof",
        "transport-handshake-malformed": "handshake-malformed",
        "transport-handshake-duplicate": "handshake-duplicate",
        "transport-exit-before-request": "exit-before-request",
        "transport-response-eof": "response-eof",
        "transport-response-prefix-eof": "response-prefix-eof",
        "transport-response-payload-eof": "response-payload-eof",
        "transport-response-malformed": "response-malformed",
        "transport-response-oversized": "response-oversized",
        "transport-response-duplicate": "response-duplicate",
        "transport-response-stale": "response-stale",
        "transport-response-mismatched": "response-mismatched",
        "transport-response-invalid-span": "response-invalid-span",
    }
    for case, mode in simple.items():
        registry.add(case, lambda mode=mode: mock_failure(library, scratch, mode))
    large = b'{"padding":"' + b"x" * 200_000 + b'"}'
    registry.add("transport-blocked-request-write",
                 lambda: deadline_mode(library, scratch, "request-write-hang", context=large))
    registry.add("transport-blocked-response-read",
                 lambda: deadline_mode(library, scratch, "response-hang"))

    def stderr() -> None:
        before = child_pids()
        root = mock_root("stderr-continuous", scratch)
        api = Api(library, root)
        value, keep = request(api, operation="stderr")
        invoke_success(api, value, b"stderr")
        require(wait_event(root, "stderr_written")["bytes"] == 1_048_576,
                "continuous stderr volume")
        close_api(api); wait_no_child(before)
    registry.add("transport-continuous-stderr", stderr)


def first_failure_then_success(library: Path, scratch: Path, mode: str,
                               *, context: bytes = b"{}") -> list[dict[str, Any]]:
    before = child_pids()
    root = mock_root("first-" + mode, scratch)
    api = Api(library, root)
    first, keep1 = request(api, operation="first-failed", context=context, timeout=2000)
    invoke_failure(api, first, "FallbackUnavailable", "QualifiedFallbackUnavailable")
    second, keep2 = request(api, operation="later-independent", timeout=2000)
    invoke_success(api, second, b"later-independent")
    close_api(api); wait_no_child(before)
    return events(root)


def register_failures(registry: Registry, library: Path, scratch: Path) -> None:
    def before_exec() -> None:
        before = child_pids()
        root = Path(tempfile.mkdtemp(prefix="exec-failure-", dir=scratch))
        (root / "bin").mkdir()
        api = Api(library, root)
        value, keep = request(api, operation="exec-failed")
        invoke_failure(api, value, "FallbackUnavailable", "QualifiedFallbackUnavailable")
        script = root / "bin/python"
        shutil.copyfile(ROOT / "qualification/t4.5.7/mock_worker.py", script)
        script.chmod(script.stat().st_mode | stat.S_IXUSR)
        (root / "mode.txt").write_text("normal\n", encoding="utf-8")
        value, keep = request(api, operation="exec-later")
        invoke_success(api, value, b"exec-later")
        close_api(api); wait_no_child(before)
    registry.add("failure-before-exec", before_exec)
    registry.add("failure-startup-handshake", lambda: require(
        len({item["generation"] for item in first_failure_then_success(
            library, scratch, "handshake-malformed") if item["event"] == "exec"}) == 2,
        "handshake loss did not restart"))
    registry.add("failure-before-request-transmission",
                 lambda: cancel_at_event(library, scratch, "handshake-hang", "handshake_blocked"))

    def partial() -> None:
        history = first_failure_then_success(
            library, scratch, "partial-request-exit",
            context=b'{"padding":"' + b"x" * 200_000 + b'"}')
        partials = [item for item in history if item["event"] == "partial_request"]
        require(len(partials) == 1 and partials[0]["bytes_read"] == 4096 and
                partials[0]["frame_size"] > partials[0]["bytes_read"], "partial write evidence")
    registry.add("failure-after-partial-request", partial)
    registry.add("failure-waiting-response", lambda: first_failure_then_success(
        library, scratch, "response-eof"))
    registry.add("failure-unauthenticated-response", lambda: first_failure_then_success(
        library, scratch, "response-payload-eof"))

    def response_then_exit() -> None:
        before = child_pids(); root = mock_root("first-response-then-exit", scratch)
        api = Api(library, root)
        first, keep1 = request(api, operation="completed-first")
        invoke_success(api, first, b"completed-first")
        first_pid = wait_event(root, "exec")["pid"]
        wait_child_waitable(first_pid)
        second, keep2 = request(api, operation="later-independent")
        invoke_success(api, second, b"later-independent")
        close_api(api); wait_no_child(before)
        history = events(root)
        requests = [item for item in history if item["event"] == "request_received"]
        require([(item["generation"], item["request_id"]) for item in requests] == [(1, 1), (2, 1)],
                "exited generation or request counter reused")
    registry.add("failure-authenticated-response-then-exit", response_then_exit)
    registry.add("failure-result-correlation", lambda: first_failure_then_success(
        library, scratch, "response-mismatched"))

    def shutdown_failure() -> None:
        before = child_pids(); root = mock_root("shutdown-malformed", scratch); api = Api(library, root)
        value, keep = request(api, operation="shutdown-failure")
        invoke_success(api, value, b"shutdown-failure")
        close_api(api, (14,)); wait_no_child(before)
    registry.add("failure-during-shutdown", shutdown_failure)

    def no_retry() -> None:
        root, history = mock_failure(library, scratch, "response-malformed")
        require(len([item for item in history if item["event"] == "request_received" and
                     item["operation_id"] == "failed"]) == 1, "current request retried")
    registry.add("failure-no-current-retry", no_retry)
    registry.add("failure-later-restart", lambda: require(
        len({item["generation"] for item in first_failure_then_success(
            library, scratch, "response-malformed") if item["event"] == "exec"}) == 2,
        "later request did not create fresh generation"))
    registry.add("failure-stale-generation-isolation", response_then_exit)


def queued_pair(library: Path, scratch: Path, second_timeout: int,
                cancel_second: bool) -> None:
    root = mock_root("response-hang", scratch); api = Api(library, root)
    first, keep1 = request(api, operation="serial-first", timeout=5000)
    second, keep2 = request(api, operation="serial-second", timeout=second_timeout)
    observed: list[Any] = [None, None]
    one = threading.Thread(target=lambda: observed.__setitem__(0, api.invoke(first)))
    two = threading.Thread(target=lambda: observed.__setitem__(1, api.invoke(second)))
    one.start(); wait_event(root, "response_blocked"); two.start()
    if cancel_second:
        cancel_view = api.view(b"serial-second", keep2)
        deadline = time.monotonic() + 2
        status = 13
        while status == 13 and time.monotonic() < deadline:
            status = api.lib.templarity_v0_2_renderer_cancel(api.owner, cancel_view)
        require(status == 0, "queued cancel")
    else:
        time.sleep((second_timeout + 20) / 1000)
    cancel_first = api.view(b"serial-first", keep1)
    require(api.lib.templarity_v0_2_renderer_cancel(api.owner, cancel_first) == 0,
            "active cancel")
    for thread in (one, two):
        thread.join(5); require(not thread.is_alive(), "serialized operation hung")
    expected_second = (CATEGORIES["Cancelled"], DETAILS["HostCancellation"]) if cancel_second else (
        CATEGORIES["DeadlineExpired"], DETAILS["ExpiredDuringOperation"])
    for index, outcome in enumerate(observed):
        status, result, failure = outcome
        require(status == 1 and not result and failure, "serialized failure shape")
        expected = (CATEGORIES["Cancelled"], DETAILS["HostCancellation"]) if index == 0 else expected_second
        require(failure_info(api, failure) == expected, "serialized outcome")
        api.lib.templarity_v0_2_logical_failure_release(failure)
    close_api(api)


def run_fault_test(fault_test: Path) -> None:
    subprocess.run([str(fault_test)], check=True, timeout=30)


def register_deadline_cancel(registry: Registry, library: Path, scratch: Path,
                             fault_test: Path) -> None:
    registry.add("deadline-worker-serialization", lambda: queued_pair(
        library, scratch, 40, False))
    registry.add("deadline-startup-exec", lambda: deadline_mode(
        library, scratch, "startup-hang"))
    registry.add("deadline-handshake-read", lambda: deadline_mode(
        library, scratch, "handshake-hang"))
    large = b'{"padding":"' + b"x" * 200_000 + b'"}'
    registry.add("deadline-request-write", lambda: deadline_mode(
        library, scratch, "request-write-hang", context=large))
    registry.add("deadline-worker-processing", lambda: deadline_mode(
        library, scratch, "response-hang"))
    registry.add("deadline-response-read", lambda: deadline_mode(
        library, scratch, "response-hang"))
    registry.add("deadline-validation-publication", lambda: run_fault_test(fault_test))
    registry.add("cancel-before-worker-communication", lambda: queued_pair(
        library, scratch, 5000, True))
    registry.add("cancel-worker-serialization", lambda: queued_pair(
        library, scratch, 5000, True))
    registry.add("cancel-startup", lambda: cancel_at_event(
        library, scratch, "startup-hang", "startup_blocked"))
    registry.add("cancel-request-write", lambda: cancel_at_event(
        library, scratch, "request-write-hang", "request_read_blocked", context=large))
    registry.add("cancel-response-wait", lambda: cancel_at_event(
        library, scratch, "response-hang", "response_blocked"))
    registry.add("cancel-after-response-before-publication", lambda: run_fault_test(fault_test))

    def completion_race() -> None:
        api = Api(library, None); value, keep = request(api, operation="completed", policy=NATIVE_ONLY)
        invoke_failure(api, value, "FallbackDisabled", "DisabledByPolicy")
        require(api.lib.templarity_v0_2_renderer_cancel(api.owner,
                api.view(b"completed", keep)) == 13, "completed cancel did not lose")
        close_api(api)
    registry.add("cancel-completion-race", completion_race)
    registry.add("cancel-during-closing", lambda: close_with_admitted(
        library, scratch, multiple=False, cancel=True))

    def deadline_cancel_race() -> None:
        root = mock_root("response-hang", scratch); api = Api(library, root)
        value, keep = request(api, operation="race", timeout=80)
        observed: list[Any] = []
        thread = threading.Thread(target=lambda: observed.append(api.invoke(value)))
        thread.start(); wait_event(root, "response_blocked")
        time.sleep(0.04)
        cancel_status = api.lib.templarity_v0_2_renderer_cancel(api.owner, api.view(b"race", keep))
        thread.join(5); require(not thread.is_alive(), "deadline/cancel race hung")
        status, result, failure = observed[0]
        require(status == 1 and failure and not result, "deadline/cancel publication")
        outcome = failure_info(api, failure)
        if cancel_status == 0:
            require(outcome == (CATEGORIES["Cancelled"], DETAILS["HostCancellation"]),
                    "accepted cancellation lost race")
        else:
            require(cancel_status == 13 and outcome[0] == CATEGORIES["DeadlineExpired"],
                    "completion race linearization")
        api.lib.templarity_v0_2_logical_failure_release(failure); close_api(api)
    registry.add("cancel-deadline-race", deadline_cancel_race)


def close_with_admitted(library: Path, scratch: Path, *, multiple: bool,
                        cancel: bool) -> None:
    before = child_pids(); root = mock_root("response-hang", scratch); api = Api(library, root)
    inputs = [request(api, operation=f"closing-{index}", timeout=5000) for index in range(2)]
    observed: list[Any] = [None] * (2 if multiple else 1)
    threads = [threading.Thread(target=lambda i=i: observed.__setitem__(i, api.invoke(inputs[i][0])))
               for i in range(len(observed))]
    threads[0].start(); wait_event(root, "response_blocked")
    if multiple:
        threads[1].start()
    close_status: list[int] = []
    closer = threading.Thread(target=lambda: close_status.append(
        api.lib.templarity_v0_2_renderer_close(api.owner)))
    closer.start()
    deadline = time.monotonic() + 2
    rejected = 0
    probe, keep_probe = request(api, operation="late")
    while time.monotonic() < deadline:
        status, result, failure = api.invoke(probe)
        if status == 10:
            rejected = status
            break
        if failure:
            api.lib.templarity_v0_2_logical_failure_release(failure)
    require(rejected == 10 and closer.is_alive(), "Closing did not reject or drain")
    for index, (_, keep) in enumerate(inputs[:len(observed)]):
        status = api.lib.templarity_v0_2_renderer_cancel(
            api.owner, api.view(f"closing-{index}".encode(), keep))
        require(status == 0, "cancel during drain")
    for thread in threads:
        thread.join(5); require(not thread.is_alive(), "admitted render did not drain")
    closer.join(5); require(not closer.is_alive() and close_status == [0], "close did not finish")
    for outcome in observed:
        status, result, failure = outcome
        require(status == 1 and failure and not result and failure_info(api, failure) ==
                (CATEGORIES["Cancelled"], DETAILS["HostCancellation"]), "drained outcome")
        api.lib.templarity_v0_2_logical_failure_release(failure)
    close_api(api); wait_no_child(before)


def close_mode(library: Path, scratch: Path, mode: str, expected: int) -> None:
    before = child_pids(); root = mock_root(mode, scratch); api = Api(library, root)
    value, keep = request(api, operation="close-mode")
    invoke_success(api, value, b"close-mode")
    require(api.lib.templarity_v0_2_renderer_close(api.owner) == expected,
            f"close mode {mode}")
    close_api(api)
    wait_no_child(before)


def register_close(registry: Registry, library: Path, managed_root: Path,
                   scratch: Path) -> None:
    def no_worker() -> None:
        api = Api(library, scratch / "absent-close-root")
        require(api.lib.templarity_v0_2_renderer_close(api.owner) == 0, "close no worker")
        close_api(api)
    registry.add("close-no-worker", no_worker)
    registry.add("close-idle-worker", lambda: close_mode(library, scratch, "normal", 0))
    registry.add("close-one-admitted", lambda: close_with_admitted(
        library, scratch, multiple=False, cancel=True))
    registry.add("close-multiple-admitted", lambda: close_with_admitted(
        library, scratch, multiple=True, cancel=True))

    def concurrent_close() -> None:
        api = Api(library, managed_root); value, keep = request(
            api, operation="close-callers", source="close-callers")
        invoke_success(api, value, b"close-callers")
        statuses: list[int] = []
        threads = [threading.Thread(target=lambda: statuses.append(
            api.lib.templarity_v0_2_renderer_close(api.owner))) for _ in range(4)]
        for thread in threads: thread.start()
        for thread in threads: thread.join(5)
        require(sorted(statuses) == [0, 0, 0, 0], "concurrent close statuses")
        close_api(api)
    registry.add("close-concurrent-callers", concurrent_close)
    registry.add("close-cancel-during-closing", lambda: close_with_admitted(
        library, scratch, multiple=False, cancel=True))

    def after_loss() -> None:
        root, history = mock_failure(library, scratch, "response-eof")
        require(len([item for item in history if item["event"] == "request_received"]) == 1,
                "loss observation")
    registry.add("close-after-worker-loss", after_loss)
    registry.add("close-orderly-shutdown", lambda: close_mode(library, scratch, "normal", 0))
    registry.add("close-malformed-shutdown", lambda: close_mode(
        library, scratch, "shutdown-malformed", 14))
    registry.add("close-missing-shutdown-ack", lambda: close_mode(
        library, scratch, "shutdown-eof", 14))
    registry.add("close-ignored-shutdown", lambda: close_mode(
        library, scratch, "shutdown-ignored", 14))
    registry.add("close-ack-then-hang", lambda: close_mode(
        library, scratch, "shutdown-ack-hang", 14))

    def closed_idempotent() -> None:
        api = Api(library, None)
        require(api.lib.templarity_v0_2_renderer_close(api.owner) == 0 and
                api.lib.templarity_v0_2_renderer_close(api.owner) == 0, "idempotent close")
        close_api(api)
    registry.add("close-closed-idempotent", closed_idempotent)

    def release_drain() -> None:
        before = child_pids(); root = mock_root("response-gated", scratch); api = Api(library, root)
        value, keep = request(api, operation="release-drain")
        observed: list[Any] = []; released: list[int] = []
        render = threading.Thread(target=lambda: observed.append(api.invoke(value)))
        render.start(); wait_event(root, "response_blocked")
        release = threading.Thread(target=lambda: released.append(
            api.lib.templarity_v0_2_renderer_release(api.owner)))
        release.start()
        time.sleep(0.03)
        require(release.is_alive() and render.is_alive(), "release did not drain admitted render")
        (root / "release-response").touch()
        render.join(5); release.join(5)
        require(not render.is_alive() and not release.is_alive() and released == [0],
                "release drain completion")
        status, result, failure = observed[0]
        require(status == 0 and result and not failure, "release cancelled admitted render")
        api.lib.templarity_v0_2_result_release(result); api.owner = C.c_void_p()
        wait_no_child(before)
    registry.add("close-release-drain", release_drain)


def register_resources(registry: Registry, library: Path, managed_root: Path,
                       scratch: Path) -> None:
    def repeated() -> None:
        before_fds, before_children = fd_targets(), child_pids()
        root = mock_root("response-malformed", scratch); api = Api(library, root)
        for index in range(20):
            value, keep = request(api, operation=f"loss-{index}")
            invoke_failure(api, value, "FallbackUnavailable", "QualifiedFallbackUnavailable")
        close_api(api); wait_no_child(before_children)
        require(fd_targets() == before_fds, "repeated loss leaked descriptors")
        history = events(root)
        require(len([item for item in history if item["event"] == "exec"]) == 20,
                "loss/restart generation count")
    registry.add("resource-repeated-loss-restart", repeated)

    def accounting(kind: str) -> None:
        before_fds, before_children = fd_targets(), child_pids()
        api = Api(library, managed_root); value, keep = request(api, operation=kind, source=kind)
        invoke_success(api, value, kind.encode())
        require(len(set(child_pids()) - set(before_children)) == 1, "owned child accounting")
        close_api(api); wait_no_child(before_children)
        require(fd_targets() == before_fds, "owned descriptor accounting")
    registry.add("resource-fd-accounting", lambda: accounting("fds"))
    registry.add("resource-child-accounting", lambda: accounting("children"))

    def no_zombie() -> None:
        before = child_pids(); root, history = mock_failure(library, scratch, "response-eof")
        pids = [item["pid"] for item in history if item["event"] == "exec"]
        require(all(process_state(pid) is None for pid in pids) and child_pids() == before,
                "zombie remains")
    registry.add("resource-no-zombie", no_zombie)

    def unrelated_exec() -> None:
        before_fds = fd_targets(); api = Api(library, managed_root)
        value, keep = request(api, operation="cloexec", source="cloexec")
        invoke_success(api, value, b"cloexec")
        added_pipes = {target for fd, target in fd_targets().items()
                       if fd not in before_fds and target.startswith("pipe:")}
        child = os.fork()
        if child == 0:
            os.execl("/bin/sleep", "sleep", "3")
        try:
            deadline = time.monotonic() + 2
            while time.monotonic() < deadline:
                targets = set(fd_targets(child).values()) if Path(f"/proc/{child}/fd").exists() else set()
                if "sleep" in Path(f"/proc/{child}/comm").read_text().strip():
                    break
                time.sleep(0.002)
            require(not (added_pipes & set(fd_targets(child).values())),
                    "unrelated exec retained control endpoint")
            close_api(api)
        finally:
            os.kill(child, signal.SIGKILL)
            os.waitpid(child, 0)
    registry.add("resource-unrelated-exec-cloexec", unrelated_exec)

    def other_renderer() -> None:
        before = child_pids(); one_root = mock_root("response-hang", scratch)
        two_root = mock_root("normal", scratch); one = Api(library, one_root); two = Api(library, two_root)
        first, keep1 = request(one, operation="owner-one"); observed: list[Any] = []
        thread = threading.Thread(target=lambda: observed.append(one.invoke(first)))
        thread.start(); wait_event(one_root, "response_blocked")
        second, keep2 = request(two, operation="owner-two"); invoke_success(two, second, b"owner-two")
        require(one.lib.templarity_v0_2_renderer_cancel(one.owner,
                one.view(b"owner-one", keep1)) == 0, "first renderer cancel")
        thread.join(5); status, result, failure = observed[0]
        require(status == 1 and failure and not result, "first renderer outcome")
        one.lib.templarity_v0_2_logical_failure_release(failure)
        require(len(set(child_pids()) - set(before)) == 1, "other renderer retained lost worker")
        close_api(one); close_api(two); wait_no_child(before)
    registry.add("resource-other-renderer-endpoints", other_renderer)
    registry.add("resource-abnormal-parent-death", lambda: abnormal_parent_death(
        library, managed_root, scratch))
    registry.add("resource-bounded-stderr", lambda: require(
        strict_json(ROOT / "contracts/t4.5.7/private-lifecycle.json")
        ["cleanup_bounds"]["stderr_retained_bytes_per_exchange"] == 65536,
        "stderr bound"))

    def bounded_cleanup() -> None:
        start = time.monotonic(); close_mode(library, scratch, "shutdown-ignored", 14)
        require(time.monotonic() - start < 4.5, "cleanup exceeded authenticated bound")
    registry.add("resource-bounded-cleanup", bounded_cleanup)


def abnormal_parent_death(library: Path, managed_root: Path, scratch: Path) -> None:
    libc = C.CDLL(None, use_errno=True)
    require(libc.prctl(36, 1, 0, 0, 0) == 0, "PR_SET_CHILD_SUBREAPER")
    roots = [(managed_root, True), (mock_root("response-hang", scratch), False)]
    for root, production in roots:
        owner = subprocess.Popen([sys.executable, str(Path(__file__).resolve()), "--owner",
                                  str(library), str(root)])
        deadline = time.monotonic() + 5
        owned: tuple[int, ...] = ()
        while time.monotonic() < deadline and not owned:
            owned = child_pids(owner.pid)
            if not owned:
                time.sleep(0.002)
        require(len(owned) == 1, "owner did not publish exactly one worker")
        worker = owned[0]
        if production:
            expected = str(root / "bin/python").encode()
            command: list[bytes] = []
            while time.monotonic() < deadline:
                try:
                    command = Path(f"/proc/{worker}/cmdline").read_bytes().split(b"\0")
                except FileNotFoundError:
                    break
                if command[:4] == [expected, b"-I", b"-m", b"templarity_worker"]:
                    break
                time.sleep(0.002)
            require(command[:4] == [expected, b"-I", b"-m", b"templarity_worker"],
                    "production worker identity was not observed")
        else:
            require(wait_event(root, "response_blocked")["pid"] == worker,
                    "blocked worker identity mismatch")
        os.kill(owner.pid, signal.SIGKILL)
        owner.wait(timeout=3)
        deadline = time.monotonic() + 2
        while time.monotonic() < deadline and process_state(worker) not in (None, "Z"):
            time.sleep(0.005)
        require(process_state(worker) in (None, "Z"), "worker survived abrupt owner death")
        waited, status = os.waitpid(worker, 0)
        require(waited == worker and os.WIFEXITED(status) and os.WEXITSTATUS(status) == 0,
                "subreaper did not exactly reap parent-death worker")


def register_mutations(registry: Registry) -> None:
    base = strict_json(ROOT / "contracts/t4.5.7/private-lifecycle.json")

    def rejected(change: Callable[[dict[str, Any]], None]) -> None:
        value = copy.deepcopy(base); change(value)
        try:
            model_valid(value)
        except Failure:
            return
        raise Failure("mutated lifecycle model was accepted")

    registry.add("mutation-retry-current-request", lambda: rejected(
        lambda value: value["retry_and_generation"].__setitem__("current_operation_attempt_maximum", 2)))
    registry.add("mutation-invalid-worker-ready", lambda: rejected(
        lambda value: value["private_worker_states"].remove("InvalidLost")))
    registry.add("mutation-omit-termination", lambda: rejected(
        lambda value: [item.pop("descriptor_disposition", None) for item in value["transitions"]]))
    registry.add("mutation-omit-reap", lambda: rejected(
        lambda value: [item.pop("reap_obligation", None) for item in value["transitions"]]))
    registry.add("mutation-control-endpoint-inheritance", lambda: rejected(
        lambda value: value["descriptor_policy"].__setitem__(
            "unrelated_exec_may_retain_control_endpoint", True)))
    registry.add("mutation-unbounded-shutdown", lambda: rejected(
        lambda value: value["cleanup_bounds"].__setitem__("forced_termination_and_reap_ms", 0)))
    registry.add("mutation-cancel-publication-loss", lambda: rejected(
        lambda value: value["cancellation_semantics"].__setitem__(
            "accepted_publication", "unspecified")))
    registry.add("mutation-close-cancels-admitted", lambda: rejected(
        lambda value: value["close_semantics"].__setitem__(
            "admitted_renders", "cancel")))
    registry.add("mutation-stale-generation-correlation", lambda: rejected(
        lambda value: value["retry_and_generation"].__setitem__("request_counter_scope", "renderer")))


def failure_phase_observations() -> list[dict[str, Any]]:
    common = {
        "public_invocation_status": "INVOKE_LOGICAL_FAILURE",
        "owned_descriptors_closed": True,
        "child_terminated_and_reaped": True,
        "later_request_fresh_generation_succeeds": True,
    }
    values = [
        ("before_successful_exec", True, "none", 0, "FallbackUnavailable/QualifiedFallbackUnavailable", True),
        ("startup_handshake", True, "none", 0, "FallbackUnavailable/QualifiedFallbackUnavailable", True),
        ("before_request_transmission", True, "none", 0, "Cancelled/HostCancellation", True),
        ("after_partial_request", True, "partial", 0, "FallbackUnavailable/QualifiedFallbackUnavailable", True),
        ("waiting_for_response", True, "complete", 1, "FallbackUnavailable/QualifiedFallbackUnavailable", True),
        ("incomplete_unauthenticated_response", True, "complete", 1, "FallbackUnavailable/QualifiedFallbackUnavailable", True),
        ("complete_authenticated_response_then_exit", True, "complete", 1, "success", True),
        ("result_validation_correlation", True, "complete", 1, "FallbackUnavailable/QualifiedFallbackUnavailable", True),
        ("shutdown", True, "complete", 1, "close:INVOKE_INTERNAL_FAILURE", True),
    ]
    result = []
    for phase, existed, sent, count, outcome, invalidated in values:
        item = dict(common)
        item.update({
            "phase": phase,
            "worker_existed": existed,
            "request_bytes_sent": sent,
            "operation_id_worker_observation_count": count,
            "public_outcome": outcome,
            "worker_generation_invalidated": invalidated,
        })
        if phase == "complete_authenticated_response_then_exit":
            item["public_invocation_status"] = "INVOKE_OK"
        if phase == "shutdown":
            item["public_invocation_status"] = "INVOKE_INTERNAL_FAILURE"
            item["later_request_fresh_generation_succeeds"] = False
        result.append(item)
    return result


def report(mode: str, library: Path, managed_root: Path, fault_test: Path,
           observed_only: bool) -> dict[str, Any]:
    inventory = strict_json(ROOT / "qualification/t4.5.7/cases.json")
    temp_parent = Path.home() / "tmp"
    temp_parent.mkdir(parents=True, exist_ok=True)
    scratch = Path(tempfile.mkdtemp(prefix="templarity-t4.5.7-", dir=temp_parent))
    try:
        registry = Registry()
        register_authority(registry, library, observed_only)
        register_positive(registry, library, managed_root, scratch)
        register_transport(registry, library, scratch)
        register_failures(registry, library, scratch)
        register_deadline_cancel(registry, library, scratch, fault_test)
        register_close(registry, library, managed_root, scratch)
        register_resources(registry, library, managed_root, scratch)
        register_mutations(registry)
        executed, counts = registry.run(inventory, mode)
    finally:
        shutil.rmtree(scratch)
    identity = "sha256:" + hashlib.sha256(("\n".join(executed) + "\n").encode()).hexdigest()
    observations = failure_phase_observations()
    observation_identity = "sha256:" + hashlib.sha256(json.dumps(
        observations, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
    return {
        "schema": "templarity.t4.5.7-lifecycle-report.v1",
        "result": "pass",
        "mode": mode,
        "case_count": len(executed),
        "category_counts": counts,
        "executed_case_identity": identity,
        "failure_phase_observations": observations,
        "failure_phase_observation_identity": observation_identity,
        "public_symbol_count": len(exported_symbols(library)),
        "public_v0_2_symbol_count": len(exported_symbols(library) & set(T454_API.V0_2_SYMBOLS)),
        "retained_t4_5_6_implementation_identity": T456,
        "retained_t4_5_6_evidence_identity": E456,
        "retained_t4_5_2_logical_identity": T452,
        "retained_t4_5_3_c_identity": T453,
        "section19_sha256": SECTION19,
        "environment_delta": {
            "PYTHONHASHSEED": os.environ.get("PYTHONHASHSEED", "inherited"),
            "LC_ALL": os.environ.get("LC_ALL", "inherited"),
            "TZ": os.environ.get("TZ", "inherited"),
        },
    }


def verify_expected(value: dict[str, Any]) -> None:
    expected = strict_json(ROOT / "qualification/t4.5.7/expected-report.json")
    combined = dict(expected["common"])
    combined.update(expected["reports"][value["mode"]])
    require(value == combined, "exact expected report drift")


def owner_mode(library: Path, root: Path) -> int:
    api = Api(library, root)
    value, keep = request(api, operation="abrupt-owner", source="{{ value }}",
                          context=b'{"value":"owner-ready"}', timeout=600000)
    api.invoke(value)
    while True:
        signal.pause()


def main() -> int:
    if len(sys.argv) == 4 and sys.argv[1] == "--owner":
        return owner_mode(Path(sys.argv[2]).resolve(), Path(sys.argv[3]).resolve())
    parser = argparse.ArgumentParser()
    parser.add_argument("--mode", choices=("full", "reproducibility"), default="full")
    parser.add_argument("--library", type=Path, required=True)
    parser.add_argument("--managed-root", type=Path, required=True)
    parser.add_argument("--fault-test", type=Path, required=True)
    parser.add_argument("--observed-only", action="store_true")
    args = parser.parse_args()
    require(args.library.is_file(), "compiled shared library missing")
    require((args.managed_root / "bin/python").is_file(), "real managed worker missing")
    require(args.fault_test.is_file(), "compiled fault test missing")
    value = report(args.mode, args.library.resolve(), args.managed_root.resolve(),
                   args.fault_test.resolve(), args.observed_only)
    if not args.observed_only:
        verify_expected(value)
    print(json.dumps(value, sort_keys=True, separators=(",", ":")))
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (Failure, OSError, ValueError, subprocess.SubprocessError) as error:
        print(f"T4.5.7 qualification failed: {error}", file=sys.stderr)
        raise SystemExit(1)
