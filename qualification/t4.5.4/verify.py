#!/usr/bin/env python3
"""T4.5.4 real-library and real-worker qualification."""

from __future__ import annotations

import argparse
import ctypes as C
import hashlib
import importlib.metadata
import json
import os
from pathlib import Path
import shutil
import stat
import subprocess
import sys
import tempfile
import threading
import time
from typing import Any, Callable


ROOT = Path(__file__).resolve().parents[2]
T452 = "sha256:552ec163100e5f4ea026035a8388bdb1180ad480ec87efa1d4ad958938c38aca"
T453 = "sha256:22e19d5f5b39a3ff3a4740523f3d1da3962c00ee095f9c6fafdc6cce1658b7a3"
PROTOCOL = "templarity-private-pipe-v0.2.1"
FRAME_MAXIMUM = 50_677_404
V0_1_SYMBOLS = {
    "templarity_error_get_info", "templarity_error_release",
    "templarity_fallback_requirements_get_info", "templarity_fallback_requirements_release",
    "templarity_fallback_snapshot_get_info", "templarity_fallback_snapshot_get_requirements",
    "templarity_fallback_snapshot_release", "templarity_renderer_close",
    "templarity_renderer_create", "templarity_renderer_create_requirements",
    "templarity_renderer_get_fallback_info", "templarity_renderer_probe_fallback",
    "templarity_renderer_release", "templarity_renderer_render",
    "templarity_render_result_get_info", "templarity_render_result_release",
}
V0_2_SYMBOLS = {
    "templarity_v0_2_renderer_create", "templarity_v0_2_renderer_render",
    "templarity_v0_2_renderer_cancel", "templarity_v0_2_renderer_close",
    "templarity_v0_2_renderer_release", "templarity_v0_2_result_get_info",
    "templarity_v0_2_result_release", "templarity_v0_2_logical_failure_get_info",
    "templarity_v0_2_logical_failure_release",
}


class Failure(Exception):
    pass


def require(value: bool, message: str) -> None:
    if not value:
        raise Failure(message)


def strict_json(path: Path) -> Any:
    data = path.read_bytes()
    return json.loads(data.decode("utf-8"), object_pairs_hook=lambda pairs: _pairs(pairs))


def _pairs(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    value: dict[str, Any] = {}
    for name, item in pairs:
        require(name not in value, f"duplicate JSON member in retained artifact: {name}")
        value[name] = item
    return value


def resolve_json_pointer(document: Any, pointer: str) -> Any:
    require(pointer.startswith("/"), f"invalid JSON pointer: {pointer}")
    current = document
    for encoded in pointer[1:].split("/"):
        token = encoded.replace("~1", "/").replace("~0", "~")
        if isinstance(current, dict):
            require(token in current, f"missing JSON pointer target: {pointer}")
            current = current[token]
        elif isinstance(current, list):
            require(token.isdigit(), f"non-numeric array pointer token: {pointer}")
            index = int(token)
            require(index < len(current), f"array pointer is out of range: {pointer}")
            current = current[index]
        else:
            raise Failure(f"JSON pointer traverses a scalar: {pointer}")
    return current


def markdown_section(path: Path, section: str) -> str:
    heading = f"## {section}"
    lines = path.read_text(encoding="utf-8").splitlines()
    matches = [index for index, line in enumerate(lines) if line == heading]
    require(len(matches) == 1, f"missing or ambiguous Markdown section: {path}:{heading}")
    start = matches[0] + 1
    end = next((index for index in range(start, len(lines)) if lines[index].startswith("## ")),
               len(lines))
    return "\n".join(lines[start:end])


def authenticate_manifest(relative: str, expected: str | None = None) -> str:
    manifest = strict_json(ROOT / relative)
    require([item["path"] for item in manifest["artifacts"]] ==
            sorted(item["path"] for item in manifest["artifacts"]),
            f"artifact order drift: {relative}")
    identity_input = bytearray()
    for item in manifest["artifacts"]:
        data = (ROOT / item["path"]).read_bytes()
        require(len(data) == item["bytes"], f"byte count drift: {item['path']}")
        require(hashlib.sha256(data).hexdigest() == item["sha256"],
                f"digest drift: {item['path']}")
        identity_input.extend(
            b"artifact\0" + item["path"].encode() + b"\0" + str(item["bytes"]).encode() +
            b"\0" + item["sha256"].encode() + b"\n")
    for item in manifest.get("retained_roots", []):
        data = (ROOT / item["path"]).read_bytes()
        require(len(data) == item["bytes"], f"retained byte count drift: {item['path']}")
        require(hashlib.sha256(data).hexdigest() == item["sha256"],
                f"retained digest drift: {item['path']}")
        identity_input.extend(
            b"retained\0" + item["name"].encode() + b"\0" + item["path"].encode() + b"\0" +
            str(item["bytes"]).encode() + b"\0" + item["sha256"].encode())
        if "contract_identity" in item:
            identity_input.extend(b"\0" + item["contract_identity"].encode())
        identity_input.extend(b"\n")
    calculated = "sha256:" + hashlib.sha256(identity_input).hexdigest()
    require(manifest["contract_identity"] == calculated,
            f"calculated contract identity drift: {relative}")
    if expected is not None:
        require(calculated == expected, f"contract identity drift: {relative}")
    return calculated


class ByteView(C.Structure):
    _fields_ = [("data", C.POINTER(C.c_uint8)), ("size", C.c_size_t)]


class Sha256(C.Structure):
    _fields_ = [("bytes", C.c_uint8 * 32)]


class OptionalView(C.Structure):
    _fields_ = [("state", C.c_int32), ("reserved_zero", C.c_uint32), ("value", ByteView)]


class Member(C.Structure):
    _fields_ = [("name", ByteView), ("source", ByteView)]


class MemberView(C.Structure):
    _fields_ = [("data", C.POINTER(Member)), ("count", C.c_size_t)]


class Config(C.Structure):
    _fields_ = [("struct_size", C.c_size_t), ("abi_version", C.c_uint32),
                ("reserved_zero", C.c_uint32), ("managed_fallback_root", OptionalView),
                ("reserved_zero_2", C.c_uint64 * 4)]


class Request(C.Structure):
    _fields_ = [
        ("struct_size", C.c_size_t), ("abi_version", C.c_uint32),
        ("reserved_zero", C.c_uint32), ("operation_id", ByteView),
        ("template_kind", C.c_int32), ("reserved_zero_2", C.c_uint32),
        ("template_source", ByteView), ("template_members", MemberView),
        ("selected_template_name", ByteView), ("context_json", ByteView),
        ("add_generation_prompt", C.c_int32), ("continuation", C.c_int32),
        ("track_generation", C.c_int32), ("add_special_tokens", C.c_int32),
        ("fallback_policy", C.c_int32), ("reserved_zero_3", C.c_uint32),
        ("continuation_field_name", ByteView), ("tokenizer_identity", ByteView),
        ("operation_timeout_ms", C.c_uint64), ("reserved_zero_4", C.c_uint64 * 4),
    ]


class Span(C.Structure):
    _fields_ = [("start_byte", C.c_uint64), ("end_byte", C.c_uint64)]


class SpanView(C.Structure):
    _fields_ = [("data", C.POINTER(Span)), ("count", C.c_size_t)]


class ResultInfo(C.Structure):
    _fields_ = [
        ("struct_size", C.c_size_t), ("abi_version", C.c_uint32),
        ("reserved_zero", C.c_uint32), ("operation_id", ByteView),
        ("rendered_utf8", ByteView), ("template_kind", C.c_int32),
        ("backend", C.c_int32), ("selected_template_name", OptionalView),
        ("selected_source_sha256", Sha256), ("generation_spans", SpanView),
        ("tokenizer_identity", ByteView), ("add_special_tokens", C.c_int32),
        ("reserved_zero_2", C.c_uint32), ("rendered_sha256", Sha256),
        ("reserved_zero_3", C.c_uint64 * 4),
    ]


class FailureInfo(C.Structure):
    _fields_ = [
        ("struct_size", C.c_size_t), ("abi_version", C.c_uint32),
        ("reserved_zero", C.c_uint32), ("operation_id_state", C.c_int32),
        ("reserved_zero_2", C.c_uint32), ("operation_id", ByteView),
        ("category", C.c_int32), ("detail", C.c_int32), ("diagnostic", OptionalView),
        ("reserved_zero_3", C.c_uint64 * 4),
    ]


INVOKE_OK = 0
INVOKE_LOGICAL = 1
VIEW_PRESENT = 1
SINGLE = 1
BUNDLE = 2
NATIVE_ONLY = 1
ALLOW_PYTHON = 2
COMPARE = 3
CATEGORIES = {
    "InvalidRequest": 0x0201, "TemplateSelection": 0x0202, "ResourceLimit": 0x0203,
    "UnsupportedEnvironment": 0x0204, "TemplateSyntax": 0x0205,
    "UndefinedUse": 0x0206, "TemplateControlled": 0x0207,
    "TemplateEvaluation": 0x0208, "ContinuationFailure": 0x0209,
    "DeadlineExpired": 0x020A, "Cancelled": 0x020B, "NativeIneligible": 0x020C,
    "FallbackDisabled": 0x020D, "FallbackUnavailable": 0x020E,
    "ComparisonMismatch": 0x020F, "InternalInvariant": 0x0210,
}
DETAILS = {
    "InvalidUtf8":0x1001, "BomNotPermitted":0x1002, "EmbeddedNul":0x1003,
    "JsonSyntax":0x1004, "DuplicateMember":0x1005, "InvalidNumber":0x1006,
    "SchemaViolation":0x1007, "SemanticViolation":0x1008, "InvalidBundle":0x1101,
    "DuplicateTemplateName":0x1102, "SelectedMemberMissing":0x1103,
    "RawContextJson":0x1202, "JsonDepth":0x1203, "JsonNodes":0x1204,
    "ObjectMembers":0x1205, "ObjectMembersTotal":0x1206, "ArrayItems":0x1207,
    "ArrayItemsTotal":0x1208, "ObjectKey":0x1209, "StringValue":0x120A,
    "NumberToken":0x120B, "OperationId":0x120C, "TokenizerIdentity":0x120D,
    "ContinuationFieldName":0x120E, "TemplateSource":0x120F,
    "TemplateMemberName":0x1210, "TemplateMembers":0x1211,
    "TemplateSourcesTotal":0x1212, "TemplateAstNodes":0x1213,
    "IncludeInheritanceDepth":0x1214, "IncludeCycle":0x1215,
    "LoopIterations":0x1216, "RangeItems":0x1217, "MacroTemplateRecursion":0x1218,
    "GenerationRegions":0x1219, "RenderedUtf8":0x121A, "DiagnosticUtf8":0x121B,
    "OperationTimeoutMaximum":0x121C, "RandomUnavailable":0x1305,
    "TimeHelperUnavailable":0x1307, "UnsafeAccess":0x1308, "InvalidSyntax":0x1401,
    "UndefinedOperation":0x1501, "RaisedByTemplate":0x1601, "InvalidOperation":0x1701,
    "AlreadyExpired":0x1901, "ExpiredDuringOperation":0x1902, "ExactBoundary":0x1903,
    "HostCancellation":0x1A01, "ExactTemplateNotEligible":0x1B01,
    "DisabledByPolicy":0x1C01, "QualifiedFallbackUnavailable":0x1D01,
}


def raw(view: ByteView) -> bytes:
    return b"" if view.size == 0 else C.string_at(view.data, view.size)


class Api:
    def __init__(self, library: Path, root: Path) -> None:
        self.lib = C.CDLL(str(library))
        renderer = C.c_void_p
        result = C.c_void_p
        failure = C.c_void_p
        self.lib.templarity_v0_2_renderer_create.argtypes = [C.POINTER(Config), C.POINTER(renderer)]
        self.lib.templarity_v0_2_renderer_create.restype = C.c_int32
        self.lib.templarity_v0_2_renderer_render.argtypes = [renderer, C.POINTER(Request), C.POINTER(result), C.POINTER(failure)]
        self.lib.templarity_v0_2_renderer_render.restype = C.c_int32
        self.lib.templarity_v0_2_renderer_cancel.argtypes = [renderer, ByteView]
        self.lib.templarity_v0_2_renderer_cancel.restype = C.c_int32
        self.lib.templarity_v0_2_renderer_close.argtypes = [renderer]
        self.lib.templarity_v0_2_renderer_close.restype = C.c_int32
        self.lib.templarity_v0_2_renderer_release.argtypes = [renderer]
        self.lib.templarity_v0_2_renderer_release.restype = C.c_int32
        self.lib.templarity_v0_2_result_get_info.argtypes = [result, C.POINTER(ResultInfo)]
        self.lib.templarity_v0_2_result_get_info.restype = C.c_int32
        self.lib.templarity_v0_2_result_release.argtypes = [result]
        self.lib.templarity_v0_2_logical_failure_get_info.argtypes = [failure, C.POINTER(FailureInfo)]
        self.lib.templarity_v0_2_logical_failure_get_info.restype = C.c_int32
        self.lib.templarity_v0_2_logical_failure_release.argtypes = [failure]
        self.root = root
        self.owner = self.create(root)
        self.counter = 0

    @staticmethod
    def view(value: bytes, keep: list[Any]) -> ByteView:
        if not value:
            return ByteView(None, 0)
        buffer = (C.c_uint8 * len(value)).from_buffer_copy(value)
        keep.append(buffer)
        return ByteView(C.cast(buffer, C.POINTER(C.c_uint8)), len(value))

    def create(self, root: Path | None) -> C.c_void_p:
        keep: list[Any] = []
        config = Config()
        config.struct_size = C.sizeof(Config)
        config.abi_version = 2
        if root is not None:
            config.managed_fallback_root.state = VIEW_PRESENT
            config.managed_fallback_root.value = self.view(os.fsencode(root), keep)
        owner = C.c_void_p()
        require(self.lib.templarity_v0_2_renderer_create(C.byref(config), C.byref(owner)) == 0,
                "renderer create failed")
        require(bool(owner), "renderer was not published")
        return owner

    def make_request(self, *, operation: bytes | None = None, source: str = "",
                     context: bytes = b"{}", policy: int = ALLOW_PYTHON,
                     members: list[tuple[str, str]] | None = None, selected: str = "",
                     generation: int = 0, continuation: int = 0,
                     continuation_field: str = "", track: int = 0,
                     tokenizer: str = "tokenizer:t4.5.4", timeout: int = 10000) -> tuple[Request, list[Any]]:
        self.counter += 1
        keep: list[Any] = []
        value = Request()
        value.struct_size = C.sizeof(Request)
        value.abi_version = 2
        value.operation_id = self.view(
            f"op-{self.counter}".encode() if operation is None else operation, keep)
        value.template_kind = BUNDLE if members is not None else SINGLE
        value.template_source = self.view(source.encode(), keep)
        if members is not None:
            array = (Member * len(members))()
            for index, (name, member_source) in enumerate(members):
                array[index].name = self.view(name.encode(), keep)
                array[index].source = self.view(member_source.encode(), keep)
            keep.append(array)
            value.template_members = MemberView(C.cast(array, C.POINTER(Member)), len(members))
            value.selected_template_name = self.view(selected.encode(), keep)
        value.context_json = self.view(context, keep)
        value.add_generation_prompt = generation
        value.continuation = continuation
        value.track_generation = track
        value.add_special_tokens = 0
        value.fallback_policy = policy
        value.continuation_field_name = self.view(continuation_field.encode(), keep)
        value.tokenizer_identity = self.view(tokenizer.encode(), keep)
        value.operation_timeout_ms = timeout
        return value, keep

    def invoke(self, request: Request) -> tuple[int, C.c_void_p, C.c_void_p]:
        result = C.c_void_p(1)
        failure = C.c_void_p(1)
        status = self.lib.templarity_v0_2_renderer_render(
            self.owner, C.byref(request), C.byref(result), C.byref(failure))
        return status, result, failure

    def failure(self, request: Request, category: str, detail: str,
                operation_state: int | None = None) -> FailureInfo:
        status, result, failure = self.invoke(request)
        require(status == INVOKE_LOGICAL and not result and bool(failure),
                f"expected logical failure {category}/{detail}, got status {status}")
        info = FailureInfo()
        info.struct_size = C.sizeof(info)
        info.abi_version = 2
        require(self.lib.templarity_v0_2_logical_failure_get_info(failure, C.byref(info)) == 0,
                "failure getter failed")
        require((info.category, info.detail) == (CATEGORIES[category], DETAILS[detail]),
                f"wrong failure: {info.category:#x}/{info.detail:#x}, expected {category}/{detail}")
        if operation_state is not None:
            require(info.operation_id_state == operation_state, "wrong operation-ID state")
        self.lib.templarity_v0_2_logical_failure_release(failure)
        return info

    def success(self, request: Request, expected: str | None = None) -> tuple[C.c_void_p, ResultInfo]:
        status, result, failure = self.invoke(request)
        require(status == 0 and bool(result) and not failure, f"render failed with status {status}")
        info = ResultInfo()
        info.struct_size = C.sizeof(info)
        info.abi_version = 2
        require(self.lib.templarity_v0_2_result_get_info(result, C.byref(info)) == 0,
                "result getter failed")
        if expected is not None:
            require(raw(info.rendered_utf8).decode() == expected, "rendered bytes mismatch")
        return result, info

    def release(self) -> None:
        if self.owner:
            status = self.lib.templarity_v0_2_renderer_release(self.owner)
            require(status == 0, f"renderer release failed: {status}")
            self.owner = C.c_void_p()


class Registry:
    def __init__(self) -> None:
        self.cases: dict[str, Callable[[], None]] = {}
        self.positive: set[str] = set()

    def add(self, category: str, name: str, function: Callable[[], None], *, positive: bool = True) -> None:
        key = f"{category}/{name}"
        require(key not in self.cases, f"duplicate registered case: {key}")
        self.cases[key] = function
        if positive:
            self.positive.add(key)

    def run(self, inventory: dict[str, Any], mode: str) -> tuple[list[str], dict[str, int]]:
        declared = [f"{category}/{name}" for category, names in inventory["categories"].items()
                    for name in names]
        require(len(declared) == len(set(declared)), "duplicate declared case")
        require(set(declared) == set(self.cases), "declared/registered case mismatch")
        selected = declared if mode == "full" else inventory["reproducibility_cases"]
        require(len(selected) == len(set(selected)), "duplicate selected case")
        if mode == "reproducibility":
            require(set(selected) <= self.positive, "negative case in reproducibility inventory")
        counts: dict[str, int] = {}
        executed: list[str] = []
        for key in selected:
            try:
                self.cases[key]()
            except Exception as error:
                raise Failure(f"{key}: {error}") from error
            executed.append(key)
            category = key.split("/", 1)[0]
            counts[category] = counts.get(category, 0) + 1
        return executed, counts


def utf8_bytes(size: int) -> str:
    return "é" * (size // 2) + ("x" if size % 2 else "")


def child_pids() -> tuple[int, ...]:
    path = Path(f"/proc/self/task/{os.getpid()}/children")
    if not path.exists():
        return ()
    text = path.read_text(encoding="ascii").strip()
    return tuple(int(value) for value in text.split()) if text else ()


def exported_c_symbols(library: Path) -> set[str]:
    output = subprocess.check_output(["nm", "-D", "--defined-only", str(library)], text=True)
    return {
        line.split()[-1].split("@", 1)[0]
        for line in output.splitlines()
        if line.split()
    }


def mock_root(mode: str, scratch: Path) -> tuple[Path, Path]:
    root = Path(tempfile.mkdtemp(prefix=f"mock-{mode}-", dir=scratch))
    (root / "bin").mkdir(parents=True)
    log = root / "launches.log"
    script = root / "bin" / "python"
    source = f'''#!/usr/bin/python3
import json, struct, sys, time
PROTOCOL={PROTOCOL!r}
MODE={mode!r}
LOG={str(log)!r}
with open(LOG, "a", encoding="utf-8") as f: f.write(json.dumps(sys.argv[1:])+"\\n")
def read():
    head=sys.stdin.buffer.read(4)
    if len(head)!=4: raise EOFError
    size=struct.unpack("<I",head)[0]
    data=sys.stdin.buffer.read(size)
    return json.loads(data)
def send(value):
    data=json.dumps(value,separators=(",",":"),ensure_ascii=False).encode()
    sys.stdout.buffer.write(struct.pack("<I",len(data))+data); sys.stdout.buffer.flush()
hello=read()
if MODE=="startup-deadline": time.sleep(1)
if MODE in ("incompatible-handshake","worker-eof","exact-invocation"):
    if MODE=="incompatible-handshake": send({{"message":"hello","protocol":"wrong"}})
    raise SystemExit(2)
send({{"message":"hello","protocol":PROTOCOL,"nonce":hello["nonce"],"worker_implementation":"templarity-worker-v0.2-jinja","self_test":"5ea8ddd371ff8f43215d5243da3b087bd4380c48d12e0f78ec170cd01f23d1f4"}})
if MODE=="stderr-backpressure":
    sys.stderr.write("x"*200000); sys.stderr.flush()
value=read()
if value.get("message")=="shutdown": send({{"message":"shutdown","protocol":PROTOCOL}}); raise SystemExit(0)
rid=value["request_id"]; oid=value["request"]["operation_id"]
if MODE=="processing-deadline": time.sleep(1)
if MODE=="malformed-response": send({{"message":"success"}})
elif MODE=="correlation-mismatch": send({{"message":"success","protocol":PROTOCOL,"request_id":rid+1,"operation_id":oid,"rendered_utf8":"x","generation_spans":[]}})
elif MODE=="stale-response": send({{"message":"success","protocol":PROTOCOL,"request_id":0,"operation_id":oid,"rendered_utf8":"x","generation_spans":[]}})
elif MODE=="stdout-bound": sys.stdout.buffer.write(struct.pack("<I",{FRAME_MAXIMUM + 1})); sys.stdout.buffer.flush()
elif MODE=="diagnostic-max": send({{"message":"failure","protocol":PROTOCOL,"request_id":rid,"operation_id":oid,"category":"TemplateControlled","detail":"RaisedByTemplate","diagnostic":"x"*4096}})
elif MODE=="diagnostic-over": send({{"message":"failure","protocol":PROTOCOL,"request_id":rid,"operation_id":oid,"category":"TemplateControlled","detail":"RaisedByTemplate","diagnostic":"x"*4097}})
elif MODE=="stderr-backpressure": send({{"message":"success","protocol":PROTOCOL,"request_id":rid,"operation_id":oid,"rendered_utf8":"ok","generation_spans":[]}})
elif MODE=="slow-success":
    time.sleep(0.25)
    send({{"message":"success","protocol":PROTOCOL,"request_id":rid,"operation_id":oid,"rendered_utf8":"ok","generation_spans":[]}})
elif MODE=="publication-deadline": send({{"message":"success","protocol":PROTOCOL,"request_id":rid,"operation_id":oid,"rendered_utf8":"x"*8388608,"generation_spans":[]}})
else: raise SystemExit(2)
if MODE in ("diagnostic-max","stderr-backpressure","slow-success","publication-deadline"):
    value=read()
    if value.get("message")=="shutdown": send({{"message":"shutdown","protocol":PROTOCOL}}); raise SystemExit(0)
    raise SystemExit(2)
'''
    script.write_text(source, encoding="utf-8")
    script.chmod(script.stat().st_mode | stat.S_IXUSR)
    return root, log


def with_api(library: Path, root: Path, function: Callable[[Api], None]) -> None:
    value = Api(library, root)
    try:
        function(value)
    finally:
        value.release()


def register_basic(registry: Registry, api: Api, library: Path, managed_root: Path,
                   scratch: Path) -> None:
    def frozen_roots() -> None:
        require(authenticate_manifest("contracts/t4.5.2/contract-manifest.json", T452) == T452,
                "T4.5.2 frozen root drift")
        require(authenticate_manifest("contracts/t4.5.3/contract-manifest.json", T453) == T453,
                "T4.5.3 frozen root drift")
        amendment = strict_json(ROOT / "contracts/t4.5.4/precedence-amendment.json")
        implementation = strict_json(ROOT / "contracts/t4.5.4/implementation-manifest.json")
        require(
            [(item["path"], item["contract_identity"], item["retention"])
             for item in amendment["historical_contracts"]] == [
                ("contracts/t4.5.2/contract-manifest.json", T452, "byte-identical"),
                ("contracts/t4.5.3/contract-manifest.json", T453, "byte-identical"),
            ],
            "precedence amendment historical authority drift")
        require(implementation["effective_contract_authority"] == {
            "historical_roots": ["t4.5.2-logical-contract", "t4.5.3-public-c-abi"],
            "superseding_amendment": "contracts/t4.5.4/precedence-amendment.json",
            "amendment_scope":
                "Only the conflicting Jinja-dependent validation versus backend-resolution precedence.",
        }, "implementation authority chain drift")
        replaced_t452 = amendment["replaced_precedence"]["t4_5_2"]
        replaced_t453 = amendment["replaced_precedence"]["t4_5_3"]
        require(replaced_t452["path"] == "contracts/t4.5.2/errors.json",
                "T4.5.2 precedence path drift")
        require(replaced_t453["path"] == "contracts/t4.5.3/lifecycle.json",
                "T4.5.3 precedence path drift")
        errors = strict_json(ROOT / replaced_t452["path"])
        lifecycle = strict_json(ROOT / replaced_t453["path"])
        require(replaced_t452["json_pointer"] == "/precedence",
                "T4.5.2 precedence pointer drift")
        precedence = resolve_json_pointer(errors, replaced_t452["json_pointer"])
        require(precedence == errors["precedence"], "T4.5.2 precedence target drift")
        require(replaced_t453["json_pointer"] == "/entry_and_logical_precedence/7" and
                resolve_json_pointer(lifecycle, replaced_t453["json_pointer"]) ==
                lifecycle["entry_and_logical_precedence"][7],
                "T4.5.3 precedence target drift")

        affected = replaced_t452["affected_rules"]
        expected_rule_paths = [
            "doc/ABI_V0_2_LOGICAL_CONTRACT.md",
            "contracts/t4.5.2/bounds.json",
            "contracts/t4.5.2/errors.json",
            "contracts/t4.5.2/errors.json",
        ]
        require([item["path"] for item in affected] == expected_rule_paths,
                "amendment affected-rule path drift")
        expected_stages = [
            "TemplateSyntax",
            "UnsupportedEnvironment.static",
            "NativeIneligible_or_fallback_resolution",
        ]
        require(replaced_t452["affected_stages"] == expected_stages and
                [stage for stage in precedence if stage in set(expected_stages)] ==
                expected_stages,
                "amendment affected stage does not resolve in frozen precedence")

        documented = affected[0]
        section = markdown_section(ROOT / documented["path"], documented["section"])
        require(documented["rule"] in section,
                "amendment Markdown rule does not exist in its referenced section")
        bounds = strict_json(ROOT / affected[1]["path"])
        bound_names = {item["name"] for item in bounds["limits"]}
        require(set(affected[1]["names"]) <= bound_names,
                "amendment bound target does not exist")
        detail_errors = strict_json(ROOT / affected[2]["path"])
        detail_names = {detail for details in detail_errors["categories"].values()
                        for detail in details}
        require(set(affected[2]["details"]) <= detail_names,
                "amendment logical-detail target does not exist")
        selection_errors = strict_json(ROOT / affected[3]["path"])
        selection_details = {detail for details in selection_errors["categories"].values()
                             for detail in details}
        require(affected[3]["detail"] in selection_details,
                "amendment selected-member target does not exist")
    registry.add("identity", "frozen-roots", frozen_roots)

    def header_equivalence() -> None:
        candidate = subprocess.run(["cc", "-E", "-P", "-x", "c", "-"], input=(ROOT / "contracts/t4.5.3/templarity_v0_2_candidate.h").read_bytes(), stdout=subprocess.PIPE, check=True).stdout
        production = subprocess.run(["cc", "-E", "-P", "-I", str(ROOT), "-x", "c", "-"], input=b'#include "include/templarity/templarity_v0_2.h"\n', stdout=subprocess.PIPE, check=True).stdout
        require(candidate == production, "production declaration drift")
    registry.add("identity", "header-equivalence", header_equivalence)

    registry.add("identity", "symbol-surface", lambda: require(
        exported_c_symbols(library) == V0_1_SYMBOLS | V0_2_SYMBOLS,
        "exact shared C export set drift"))
    registry.add("identity", "protocol-identity", lambda: require(
        PROTOCOL in (ROOT / "src/v0_2.cpp").read_text() and
        PROTOCOL in (ROOT / "worker_v0_2/templarity_worker/main.py").read_text(),
        "private protocol identity drift"))

    def absent_root() -> None:
        owner = api.create(None)
        require(api.lib.templarity_v0_2_renderer_release(owner) == 0, "absent-root release")
    registry.add("creation", "absent-root", absent_root)
    registry.add("creation", "present-root", lambda: with_api(library, managed_root, lambda _v: None))
    def creation_no_activity() -> None:
        nonexistent = scratch / "must-not-be-read"
        before = child_pids()
        owner = api.create(nonexistent)
        require(child_pids() == before and not nonexistent.exists(), "creation touched process/filesystem")
        require(api.lib.templarity_v0_2_renderer_release(owner) == 0, "creation-only release")
    registry.add("creation", "creation-no-activity", creation_no_activity)
    def invalid_root() -> None:
        config = Config(); config.struct_size=C.sizeof(config); config.abi_version=2
        config.managed_fallback_root.state=VIEW_PRESENT
        owner=C.c_void_p(1)
        require(api.lib.templarity_v0_2_renderer_create(C.byref(config), C.byref(owner)) == 15 and not owner,
                "empty present root accepted")
    registry.add("creation", "invalid-root", invalid_root, positive=False)

    invalid_jinja = "{{ lipsum("

    def policy_failure(policy: int, category: str, detail: str, root: Path | None,
                       *, source: str = invalid_jinja) -> None:
        owner = api.owner
        if root is None:
            owner = api.create(None)
        saved = api.owner; api.owner = owner
        try:
            before = child_pids()
            request, keep = api.make_request(policy=policy, source=source)
            api.failure(request, category, detail)
            if policy != ALLOW_PYTHON or root is None:
                require(child_pids() == before, "policy failure unexpectedly started a worker")
        finally:
            api.owner = saved
            if root is None: require(api.lib.templarity_v0_2_renderer_release(owner) == 0, "policy release")
    registry.add("policy", "native-only", lambda: policy_failure(NATIVE_ONLY, "FallbackDisabled", "DisabledByPolicy", managed_root))
    registry.add("policy", "allow-python-unavailable", lambda: policy_failure(ALLOW_PYTHON, "FallbackUnavailable", "QualifiedFallbackUnavailable", None))
    registry.add("policy", "compare-native-ineligible", lambda: policy_failure(COMPARE, "NativeIneligible", "ExactTemplateNotEligible", managed_root))

    def startup_unavailable() -> None:
        missing = scratch / "missing-worker-root"
        require(not missing.exists(), "startup-unavailable root unexpectedly exists")
        def check(value: Api) -> None:
            request, keep = value.make_request(source=invalid_jinja)
            value.failure(request, "FallbackUnavailable", "QualifiedFallbackUnavailable")
        with_api(library, missing, check)
    registry.add("policy", "fallback-startup-unavailable", startup_unavailable, positive=False)

    def allow_invalid_jinja() -> None:
        request, keep = api.make_request(source=invalid_jinja)
        api.failure(request, "TemplateSyntax", "InvalidSyntax")
    registry.add("policy", "allow-python-invalid-jinja", allow_invalid_jinja, positive=False)

    def every_policy(expected_category: str, expected_detail: str, **kwargs: Any) -> None:
        for policy in (NATIVE_ONLY, ALLOW_PYTHON, COMPARE):
            request, keep = api.make_request(policy=policy, **kwargs)
            api.failure(request, expected_category, expected_detail,
                        0 if kwargs.get("operation") == b"" else 1)
    registry.add("policy", "context-before-policy", lambda: every_policy(
        "InvalidRequest", "JsonSyntax", context=b"{"), positive=False)
    registry.add("policy", "operation-id-before-policy", lambda: every_policy(
        "InvalidRequest", "SemanticViolation", operation=b""), positive=False)
    registry.add("policy", "selection-before-policy", lambda: every_policy(
        "TemplateSelection", "SelectedMemberMissing",
        members=[("only", "ok")], selected="missing"), positive=False)
    registry.add("policy", "projection-before-policy", lambda: every_policy(
        "InvalidRequest", "SemanticViolation", context=b'{"add_generation_prompt":false}'),
        positive=False)


def register_render_and_errors(registry: Registry, api: Api) -> None:
    def success(source: str, context: Any, expected: str, **kwargs: Any) -> None:
        encoded = json.dumps(context, ensure_ascii=False, separators=(",", ":")).encode()
        request, keep = api.make_request(source=source, context=encoded, **kwargs)
        result, info = api.success(request, expected)
        require(bytes(info.selected_source_sha256.bytes) == hashlib.sha256(
            (kwargs.get("members") and dict(kwargs["members"])[kwargs["selected"]] or source).encode()).digest(),
                "selected source digest mismatch")
        require(bytes(info.rendered_sha256.bytes) == hashlib.sha256(expected.encode()).digest(),
                "rendered digest mismatch")
        api.lib.templarity_v0_2_result_release(result)

    registry.add("render", "single", lambda: success("Hello {{ name }}", {"name":"world"}, "Hello world"))
    registry.add("render", "unicode", lambda: success("{{ value }}", {"value":"雪é"}, "雪é"))
    registry.add("render", "bundle", lambda: success("", {"x":"B"}, "B", members=[("main","{{ x }}")], selected="main"))
    registry.add("render", "include", lambda: success("", {"target":"part"}, "AB", members=[("main","A{% include target %}"),("part","B")], selected="main"))
    registry.add("render", "import", lambda: success("", {"name":"X"}, "Hi X", members=[("main","{% import 'mac' as m %}{{ m.hi(name) }}"),("mac","{% macro hi(x) %}Hi {{ x }}{% endmacro %}")], selected="main"))
    registry.add("render", "inheritance", lambda: success("", {}, "Base Child", members=[("base","Base {% block x %}{% endblock %}"),("child","{% extends 'base' %}{% block x %}Child{% endblock %}")], selected="child"))
    registry.add("render", "chat-wrapper", lambda: success("{{ messages|length }}:{{ tools is none }}:{{ add_generation_prompt }}", {}, "0:True:False"))
    def continuation() -> None:
        context = {"messages":[{"role":"assistant","content":[{"text":"pré"}]}]}
        request, keep = api.make_request(source="{{ messages[-1].content[-1].text }} suffix",
                                         context=json.dumps(context, ensure_ascii=False).encode(),
                                         continuation=3)
        result, info = api.success(request, "pré")
        api.lib.templarity_v0_2_result_release(result)
    registry.add("render", "structured-continuation", continuation)
    def spans() -> None:
        request, keep = api.make_request(source="x{% generation %}é{% endgeneration %}z", track=2)
        result, info = api.success(request, "xéz")
        require(info.generation_spans.count == 1 and
                (info.generation_spans.data[0].start_byte, info.generation_spans.data[0].end_byte) == (1,3),
                "generation span mismatch")
        api.lib.templarity_v0_2_result_release(result)
    registry.add("render", "generation-spans", spans)
    def reuse() -> None:
        before = child_pids()
        request, keep = api.make_request(source="one")
        result, _ = api.success(request, "one"); api.lib.templarity_v0_2_result_release(result)
        middle = child_pids()
        request, keep = api.make_request(source="two")
        result, _ = api.success(request, "two"); api.lib.templarity_v0_2_result_release(result)
        after = child_pids()
        require(middle == after and len(set(middle) - set(before)) <= 1, "worker was not reused")
    registry.add("render", "persistent-reuse", reuse)

    def fail(source: str, category: str, detail: str, *, context: bytes = b"{}",
             operation: bytes | None = None, state: int | None = 1, **kwargs: Any) -> None:
        request, keep = api.make_request(source=source, context=context, operation=operation, **kwargs)
        api.failure(request, category, detail, state)

    registry.add("errors", "json-before-operation-id", lambda: fail("", "InvalidRequest", "JsonSyntax", context=b"{", operation=b"", state=0), positive=False)
    registry.add("errors", "operation-id-rejected", lambda: fail("", "InvalidRequest", "SemanticViolation", operation=b"", state=0), positive=False)
    registry.add("errors", "operation-id-available", lambda: fail("", "FallbackDisabled", "DisabledByPolicy", policy=NATIVE_ONLY), positive=False)
    registry.add("errors", "duplicate-json", lambda: fail("", "InvalidRequest", "DuplicateMember", context=b'{"x":1,"x":2}'), positive=False)
    registry.add("errors", "invalid-number", lambda: fail("", "InvalidRequest", "InvalidNumber", context=b'{"x":1e2}'), positive=False)
    registry.add("errors", "malformed-number-run", lambda: fail(
        "", "InvalidRequest", "JsonSyntax", context=b'{"x":1-' + b'2' * 800 + b'}'),
        positive=False)
    registry.add("errors", "template-controlled", lambda: fail("{{ raise_exception('stop') }}", "TemplateControlled", "RaisedByTemplate"), positive=False)
    registry.add("errors", "undefined-use", lambda: fail("{{ missing + 1 }}", "UndefinedUse", "UndefinedOperation"), positive=False)
    registry.add("errors", "unsafe-access", lambda: fail("{{ value.__class__ }}", "UnsupportedEnvironment", "UnsafeAccess", context=b'{"value":"x"}'), positive=False)
    registry.add("errors", "time-helper", lambda: fail("{{ strftime_now('%Y') }}", "UnsupportedEnvironment", "TimeHelperUnavailable"), positive=False)
    registry.add("errors", "random-filter", lambda: fail("{{ [1]|random }}", "UnsupportedEnvironment", "RandomUnavailable"), positive=False)
    registry.add("errors", "bundle-member-preflight", lambda: fail(
        "", "UnsupportedEnvironment", "RandomUnavailable",
        members=[("main", "ok"), ("unused", "{{ [1]|random }}")], selected="main"),
        positive=False)
    registry.add("errors", "selection", lambda: fail("", "TemplateSelection", "SelectedMemberMissing", members=[("x","")], selected="missing"), positive=False)
    registry.add("errors", "deadline-zero", lambda: fail("", "DeadlineExpired", "AlreadyExpired", timeout=0), positive=False)
    def deadline_over_validation_failure() -> None:
        prefix = b'{"x":"'
        suffix = b'","x":0}'
        context = prefix + b"a" * (LIMITS["raw_context_json"] - len(prefix) - len(suffix)) + suffix
        fail("", "DeadlineExpired", "ExpiredDuringOperation", context=context, timeout=1)
    registry.add("errors", "deadline-over-validation-failure",
                 deadline_over_validation_failure, positive=False)


LIMITS = {
    "raw_context_json":1048576, "json_depth":64, "json_nodes":100000,
    "object_members":16384, "object_members_total":65536, "array_items":65536,
    "array_items_total":99994, "object_key":1024, "string_value":262144,
    "number_token":768, "operation_id":256, "tokenizer_identity":512,
    "continuation_field_name":1024, "template_source":524288,
    "template_member_name":256, "template_members":64,
    "template_sources_total":2097152, "template_ast_nodes":200000,
    "include_inheritance_depth":32, "loop_iterations":100000, "range_items":100000,
    "macro_template_recursion":128, "generation_regions":8192,
    "rendered_utf8":8388608, "diagnostic_utf8":4096, "operation_timeout":600000,
}
BOUND_DETAIL = {
    "raw_context_json":"RawContextJson", "json_depth":"JsonDepth", "json_nodes":"JsonNodes",
    "object_members":"ObjectMembers", "object_members_total":"ObjectMembersTotal",
    "array_items":"ArrayItems", "array_items_total":"ArrayItemsTotal", "object_key":"ObjectKey",
    "string_value":"StringValue", "number_token":"NumberToken", "operation_id":"OperationId",
    "tokenizer_identity":"TokenizerIdentity", "continuation_field_name":"ContinuationFieldName",
    "template_source":"TemplateSource", "template_member_name":"TemplateMemberName",
    "template_members":"TemplateMembers", "template_sources_total":"TemplateSourcesTotal",
    "template_ast_nodes":"TemplateAstNodes", "include_inheritance_depth":"IncludeInheritanceDepth",
    "loop_iterations":"LoopIterations", "range_items":"RangeItems",
    "macro_template_recursion":"MacroTemplateRecursion", "generation_regions":"GenerationRegions",
    "rendered_utf8":"RenderedUtf8", "diagnostic_utf8":"DiagnosticUtf8",
    "operation_timeout":"OperationTimeoutMaximum",
}


def bound_request(api: Api, name: str, observed: int) -> tuple[Request, list[Any], bool]:
    kwargs: dict[str, Any] = {"policy":NATIVE_ONLY, "timeout":10000}
    execution = False
    context_bounds = {"raw_context_json","json_depth","json_nodes","object_members",
                      "object_members_total","array_items","array_items_total","object_key",
                      "string_value","number_token"}
    if name in context_bounds:
        kwargs["policy"] = ALLOW_PYTHON
        execution = True
    if name == "raw_context_json":
        kwargs["context"] = b"{}" + b" " * (observed - 2)
    elif name == "json_depth":
        kwargs["context"] = b'{"x":' * (observed - 1) + b"0" + b"}" * (observed - 1)
    elif name == "json_nodes":
        leaves = observed - 7
        first = min(leaves, 65536)
        kwargs["context"] = json.dumps({"a":[0]*first,"b":[0]*(leaves-first)}, separators=(",",":")).encode()
    elif name == "object_members":
        kwargs["context"] = json.dumps({f"k{i}":0 for i in range(observed - 4)}, separators=(",",":")).encode()
    elif name == "object_members_total":
        remaining = observed - 5
        values = []
        while remaining:
            count = min(remaining, 16384)
            values.append({f"k{i}":0 for i in range(count)})
            remaining -= count
        kwargs["context"] = json.dumps({"g":values}, separators=(",",":")).encode()
    elif name == "array_items":
        kwargs["context"] = json.dumps({"x":[0]*observed}, separators=(",",":")).encode()
    elif name == "array_items_total":
        first = min(observed, 65536)
        kwargs["context"] = json.dumps({"messages":[0]*first,"x":[0]*(observed-first),
                                         "tools":None,"documents":None}, separators=(",",":")).encode()
    elif name == "object_key":
        kwargs["context"] = json.dumps({utf8_bytes(observed):0}, ensure_ascii=False, separators=(",",":")).encode()
    elif name == "string_value":
        kwargs["context"] = json.dumps({"x":utf8_bytes(observed)}, ensure_ascii=False, separators=(",",":")).encode()
    elif name == "number_token":
        token = b"0." + b"1" * (observed - 2)
        kwargs["context"] = b'{"x":' + token + b'}'
    elif name == "operation_id":
        kwargs["operation"] = utf8_bytes(observed).encode()
    elif name == "tokenizer_identity":
        kwargs["tokenizer"] = utf8_bytes(observed)
    elif name == "continuation_field_name":
        kwargs["continuation"] = 4
        kwargs["continuation_field"] = utf8_bytes(observed)
    elif name == "template_source":
        kwargs["source"] = utf8_bytes(observed)
    elif name == "template_member_name":
        member = utf8_bytes(observed)
        kwargs["members"] = [(member, "")]
        kwargs["selected"] = member
    elif name == "template_members":
        kwargs["members"] = [(str(index), "") for index in range(observed)]
        kwargs["selected"] = "0"
    elif name == "template_sources_total":
        remaining = observed; members = []
        while remaining:
            count = min(remaining, 524288)
            members.append((str(len(members)), utf8_bytes(count)))
            remaining -= count
        kwargs["members"] = members; kwargs["selected"] = "0"
    elif name == "template_ast_nodes":
        kwargs["source"] = "{{[" + ",".join("0" for _ in range(observed - 3)) + "]}}"
        kwargs["policy"] = ALLOW_PYTHON; execution = True
    elif name == "include_inheritance_depth":
        kwargs["members"] = [(f"t{i}", "x" if i == observed-1 else "{% include targets["+str(i)+"] %}") for i in range(observed)]
        kwargs["selected"] = "t0"
        kwargs["context"] = json.dumps({"targets":[f"t{i+1}" for i in range(observed-1)]}, separators=(",",":")).encode()
        kwargs["policy"] = ALLOW_PYTHON; execution = True
    elif name == "loop_iterations":
        first = observed // 2
        kwargs["source"] = "{% for x in range(first) %}{% endfor %}{% for x in range(second) %}{% endfor %}"
        kwargs["context"] = json.dumps({"first":first,"second":observed-first}, separators=(",",":")).encode()
        kwargs["policy"] = ALLOW_PYTHON; execution = True
    elif name == "range_items":
        kwargs["source"] = "{{ range(count)|list|length }}"
        kwargs["context"] = f'{{"count":{observed}}}'.encode()
        kwargs["policy"] = ALLOW_PYTHON; execution = True
    elif name == "macro_template_recursion":
        kwargs["source"] = "{% macro r(n) %}{% if n %}{{ r(n-1) }}{% endif %}{% endmacro %}{{ r(count) }}"
        kwargs["context"] = f'{{"count":{observed-1}}}'.encode()
        kwargs["policy"] = ALLOW_PYTHON; execution = True
    elif name == "generation_regions":
        kwargs["source"] = "{% generation %}{% endgeneration %}" * observed
        kwargs["track"] = 2; kwargs["policy"] = ALLOW_PYTHON; execution = True
    elif name == "rendered_utf8":
        chunk = utf8_bytes(262144)
        repetitions, remainder = divmod(observed, len(chunk.encode()))
        kwargs["source"] = "{{ chunk * repetitions }}{{ suffix }}"
        kwargs["context"] = json.dumps({"chunk":chunk,"repetitions":repetitions,"suffix":utf8_bytes(remainder)}, ensure_ascii=False, separators=(",",":")).encode()
        kwargs["policy"] = ALLOW_PYTHON; kwargs["timeout"] = 30000; execution = True
    elif name == "operation_timeout":
        kwargs["timeout"] = observed
    else:
        raise Failure(f"no request vector for {name}")
    request, keep = api.make_request(**kwargs)
    return request, keep, execution


def register_bounds(registry: Registry, api: Api, library: Path, scratch: Path) -> None:
    for name, maximum in LIMITS.items():
        if name == "diagnostic_utf8":
            def diagnostic_max(name: str = name) -> None:
                root, log = mock_root("diagnostic-max", scratch)
                value = Api(library, root)
                try:
                    request, keep = value.make_request()
                    value.failure(request, "TemplateControlled", "RaisedByTemplate")
                finally: value.release()
            def diagnostic_over(name: str = name) -> None:
                root, log = mock_root("diagnostic-over", scratch)
                value = Api(library, root)
                try:
                    request, keep = value.make_request()
                    value.failure(request, "FallbackUnavailable", "QualifiedFallbackUnavailable")
                finally:
                    status = value.lib.templarity_v0_2_renderer_release(value.owner)
                    require(status in (0,14), "mock cleanup status")
                    value.owner = C.c_void_p()
            registry.add("bounds", f"{name}-max", diagnostic_max)
            registry.add("bounds", f"{name}-over", diagnostic_over, positive=False)
            continue
        def maximum_case(name: str = name, maximum: int = maximum) -> None:
            request, keep, execution = bound_request(api, name, maximum)
            if execution:
                result, info = api.success(request)
                api.lib.templarity_v0_2_result_release(result)
            else:
                api.failure(request, "FallbackDisabled", "DisabledByPolicy")
        def over_case(name: str = name, maximum: int = maximum) -> None:
            request, keep, execution = bound_request(api, name, maximum + 1)
            api.failure(request, "ResourceLimit", BOUND_DETAIL[name])
        registry.add("bounds", f"{name}-max", maximum_case)
        registry.add("bounds", f"{name}-over", over_case, positive=False)

    def rendered_control_exact() -> None:
        source = "{% for item in range(65536) %}" + "\x01" * 128 + "{% endfor %}"
        request, keep = api.make_request(source=source, timeout=60000)
        result, info = api.success(request)
        rendered = raw(info.rendered_utf8)
        require(len(rendered) == LIMITS["rendered_utf8"] and
                rendered == b"\x01" * LIMITS["rendered_utf8"],
                "exact-fit control-character response drift")
        api.lib.templarity_v0_2_result_release(result)
    registry.add("bounds", "rendered_utf8-control-max", rendered_control_exact)


def register_protocol(registry: Registry, library: Path, managed_root: Path,
                      scratch: Path) -> None:
    def mock_failure(mode: str) -> tuple[Path, Path]:
        before = child_pids()
        root, log = mock_root(mode, scratch)
        value = Api(library, root)
        try:
            request, keep = value.make_request(timeout=3000)
            value.failure(request, "FallbackUnavailable", "QualifiedFallbackUnavailable")
        finally:
            status = value.lib.templarity_v0_2_renderer_release(value.owner)
            require(status in (0,14), f"mock close status {status}")
            value.owner = C.c_void_p()
        require(child_pids() == before, f"{mode} worker was not reaped")
        return root, log

    def exact_invocation() -> None:
        root, log = mock_failure("exact-invocation")
        launches = [json.loads(line) for line in log.read_text().splitlines()]
        require(launches == [["-I", "-m", "templarity_worker"]], "worker argv drift")
    registry.add("protocol", "exact-invocation", exact_invocation, positive=False)
    for name in ("incompatible-handshake", "malformed-response", "correlation-mismatch",
                 "stale-response", "worker-eof", "stdout-bound"):
        registry.add("protocol", name, lambda name=name: mock_failure(name), positive=False)
    def no_retry() -> None:
        root, log = mock_failure("malformed-response")
        require(len(log.read_text().splitlines()) == 1, "failed request was retried")
    registry.add("protocol", "failed-request-no-retry", no_retry, positive=False)
    def restart() -> None:
        root, log = mock_root("malformed-response", scratch)
        value = Api(library, root)
        try:
            for _ in range(2):
                request, keep = value.make_request(timeout=3000)
                value.failure(request, "FallbackUnavailable", "QualifiedFallbackUnavailable")
            require(len(log.read_text().splitlines()) == 2, "later render did not restart worker")
        finally:
            status = value.lib.templarity_v0_2_renderer_release(value.owner)
            require(status in (0,14), "restart mock cleanup")
            value.owner = C.c_void_p()
    registry.add("protocol", "later-restart", restart, positive=False)
    def stderr_case() -> None:
        root, log = mock_root("stderr-backpressure", scratch)
        value = Api(library, root)
        try:
            request, keep = value.make_request(timeout=5000)
            result, info = value.success(request, "ok")
            value.lib.templarity_v0_2_result_release(result)
        finally: value.release()
    registry.add("protocol", "stderr-backpressure", stderr_case, positive=False)

    def deadline(mode: str, timeout: int) -> None:
        before = child_pids()
        root, log = mock_root(mode, scratch)
        value = Api(library, root)
        try:
            request, keep = value.make_request(timeout=timeout)
            value.failure(request, "DeadlineExpired", "ExpiredDuringOperation")
        finally:
            status = value.lib.templarity_v0_2_renderer_release(value.owner)
            require(status in (0, 14), f"{mode} cleanup status")
            value.owner = C.c_void_p()
        require(child_pids() == before, f"{mode} worker was not reaped")
    registry.add("protocol", "deadline-startup",
                 lambda: deadline("startup-deadline", 25), positive=False)
    registry.add("protocol", "deadline-request-processing",
                 lambda: deadline("processing-deadline", 50), positive=False)
    registry.add("protocol", "deadline-publication",
                 lambda: deadline("publication-deadline", 25), positive=False)

    def eof_shutdown() -> None:
        process = subprocess.Popen(
            [str(managed_root / "bin" / "python"), "-I", "-m", "templarity_worker"],
            stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        require(process.stdin is not None, "worker stdin unavailable")
        process.stdin.close()
        require(process.wait(timeout=5) == 0, "worker did not shut down on EOF")
    registry.add("protocol", "control-eof-shutdown", eof_shutdown)

    def worker_rejects(payload: bytes) -> None:
        import struct
        def frame(value: bytes) -> bytes:
            return struct.pack("<I", len(value)) + value
        hello = json.dumps(
            {"message":"hello", "protocol":PROTOCOL, "nonce":"0" * 32},
            separators=(",", ":")).encode()
        process = subprocess.run(
            [str(managed_root / "bin" / "python"), "-I", "-m", "templarity_worker"],
            input=frame(hello) + frame(payload), stdout=subprocess.PIPE,
            stderr=subprocess.PIPE, timeout=5)
        require(process.returncode == 2, "real worker accepted malformed private request")

    registry.add("protocol", "worker-rejects-duplicate-request", lambda: worker_rejects(
        b'{"message":"render","message":"render"}'), positive=False)
    registry.add("protocol", "worker-rejects-trailing-request", lambda: worker_rejects(
        b'{"message":"render"}x'), positive=False)
    contradictory = {
        "message":"render", "protocol":PROTOCOL, "request_id":1,
        "request":{
            "operation_id":"x", "template":{"kind":"single", "source":"x"},
            "chat_options":{},
            "tokenization":{"tokenizer_identity":"t", "add_special_tokens":False},
            "fallback_policy":"AllowPython", "operation_timeout_ms":1,
        },
        "context_json":"{}", "remaining_timeout_ms":2,
    }
    registry.add("protocol", "worker-rejects-contradictory-timeout", lambda: worker_rejects(
        json.dumps(contradictory, separators=(",", ":")).encode()), positive=False)


def register_lifecycle(registry: Registry, api: Api, library: Path, managed_root: Path,
                       scratch: Path) -> None:
    def cancel_active() -> None:
        value = Api(library, managed_root)
        request, keep = value.make_request(
            source="{% for x in range(100000) %}{{ x|string }}{% endfor %}", timeout=10000)
        observed: list[Any] = []
        thread = threading.Thread(target=lambda: observed.append(value.invoke(request)))
        thread.start()
        cancel_view = value.view(raw(request.operation_id), keep)
        status = 13
        for _ in range(1000):
            status = value.lib.templarity_v0_2_renderer_cancel(value.owner, cancel_view)
            if status == 0: break
            time.sleep(0.001)
        require(status == 0, "active operation was not cancellable")
        thread.join(10)
        require(not thread.is_alive() and len(observed) == 1, "cancel did not unblock render")
        invoke, result, failure = observed[0]
        require(invoke == 1 and not result and failure, "cancel publication shape")
        info=FailureInfo(); info.struct_size=C.sizeof(info); info.abi_version=2
        require(value.lib.templarity_v0_2_logical_failure_get_info(failure,C.byref(info))==0 and
                (info.category,info.detail)==(CATEGORIES["Cancelled"],DETAILS["HostCancellation"]),
                "cancel result drift")
        value.lib.templarity_v0_2_logical_failure_release(failure)
        value.release()
    registry.add("lifecycle", "cancel-active", cancel_active, positive=False)

    def cancel_queued() -> None:
        root, log = mock_root("slow-success", scratch)
        value = Api(library, root)
        requests = [value.make_request(operation=f"queued-{index}".encode(), timeout=5000)
                    for index in range(2)]
        observed: list[tuple[int, C.c_void_p, C.c_void_p] | None] = [None, None]
        threads = [threading.Thread(
            target=lambda index=index: observed.__setitem__(index, value.invoke(requests[index][0])))
                   for index in range(2)]
        threads[0].start()
        deadline = time.monotonic() + 2
        while not log.exists() and time.monotonic() < deadline:
            time.sleep(0.001)
        require(log.exists(), "first render did not launch worker")
        threads[1].start()
        time.sleep(0.02)
        request, keep = requests[1]
        cancel_view = value.view(raw(request.operation_id), keep)
        require(value.lib.templarity_v0_2_renderer_cancel(value.owner, cancel_view) == 0,
                "queued operation was not cancellable")
        for thread in threads:
            thread.join(5)
            require(not thread.is_alive(), "queued cancellation did not drain")
        first = observed[0]
        second = observed[1]
        require(first is not None and first[0] == 0 and bool(first[1]) and not first[2],
                "active operation was disrupted by queued cancellation")
        value.lib.templarity_v0_2_result_release(first[1])
        require(second is not None and second[0] == INVOKE_LOGICAL and not second[1] and second[2],
                "queued cancellation publication shape")
        info = FailureInfo(); info.struct_size = C.sizeof(info); info.abi_version = 2
        require(value.lib.templarity_v0_2_logical_failure_get_info(second[2], C.byref(info)) == 0 and
                (info.category, info.detail) ==
                (CATEGORIES["Cancelled"], DETAILS["HostCancellation"]),
                "queued cancellation logical outcome")
        value.lib.templarity_v0_2_logical_failure_release(second[2])
        value.release()
    registry.add("lifecycle", "cancel-before-worker-communication", cancel_queued,
                 positive=False)

    def deadline_rendering() -> None:
        value = Api(library, managed_root)
        try:
            warmup, keep = value.make_request(source="warm")
            result, _ = value.success(warmup, "warm")
            value.lib.templarity_v0_2_result_release(result)
            request, keep = value.make_request(
                source="{% for x in range(100000) %}{{ x|string }}{% endfor %}", timeout=1)
            value.failure(request, "DeadlineExpired", "ExpiredDuringOperation")
        finally:
            status = value.lib.templarity_v0_2_renderer_release(value.owner)
            require(status in (0, 14), "render-deadline cleanup")
            value.owner = C.c_void_p()
    registry.add("lifecycle", "deadline-rendering", deadline_rendering, positive=False)
    registry.add("lifecycle", "cancel-missing", lambda: require(
        api.lib.templarity_v0_2_renderer_cancel(api.owner, ByteView(None,0)) == 13,
        "missing cancel target accepted"), positive=False)
    def close_idempotent() -> None:
        value=Api(library,managed_root)
        require(value.lib.templarity_v0_2_renderer_close(value.owner)==0 and
                value.lib.templarity_v0_2_renderer_close(value.owner)==0,"close not idempotent")
        require(value.lib.templarity_v0_2_renderer_release(value.owner)==0,"closed release")
        value.owner=C.c_void_p()
    registry.add("lifecycle", "close-idempotent", close_idempotent)
    def result_survives() -> None:
        value=Api(library,managed_root); request,keep=value.make_request(source="retained")
        result,info=value.success(request,"retained"); require(value.lib.templarity_v0_2_renderer_close(value.owner)==0,"close")
        info2=ResultInfo(); info2.struct_size=C.sizeof(info2); info2.abi_version=2
        require(value.lib.templarity_v0_2_result_get_info(result,C.byref(info2))==0 and raw(info2.rendered_utf8)==b"retained","result owner alias")
        value.lib.templarity_v0_2_result_release(result); require(value.lib.templarity_v0_2_renderer_release(value.owner)==0,"release"); value.owner=C.c_void_p()
    registry.add("lifecycle", "result-survives-close", result_survives)
    def failure_survives() -> None:
        value=Api(library,managed_root); request,keep=value.make_request(policy=NATIVE_ONLY)
        status,result,failure=value.invoke(request); require(status==1 and failure,"failure missing")
        require(value.lib.templarity_v0_2_renderer_close(value.owner)==0,"close")
        info=FailureInfo(); info.struct_size=C.sizeof(info); info.abi_version=2
        require(value.lib.templarity_v0_2_logical_failure_get_info(failure,C.byref(info))==0,"failure owner alias")
        value.lib.templarity_v0_2_logical_failure_release(failure); require(value.lib.templarity_v0_2_renderer_release(value.owner)==0,"release"); value.owner=C.c_void_p()
    registry.add("lifecycle", "failure-survives-close", failure_survives)
    registry.add("lifecycle", "release-null", lambda: require(
        api.lib.templarity_v0_2_renderer_release(C.c_void_p()) == 0, "release(NULL) drift"))
    def output_alias() -> None:
        request,keep=api.make_request(); slot=C.c_void_p(1)
        status=api.lib.templarity_v0_2_renderer_render(api.owner,C.byref(request),C.byref(slot),C.byref(slot))
        require(status==16 and not slot,"aliased outputs were not rejected atomically")
    registry.add("lifecycle", "output-alias", output_alias, positive=False)
    def no_partial() -> None:
        request,keep=api.make_request(); request.struct_size=0
        status,result,failure=api.invoke(request)
        require(status==5 and not result and not failure,"invocation failure partially published")
    registry.add("lifecycle", "no-partial-publication", no_partial, positive=False)

    def concurrent_calls() -> None:
        value = Api(library, managed_root)
        requests = [value.make_request(operation=f"parallel-{index}".encode(),
                                       source="{{ value }}",
                                       context=json.dumps({"value": index}).encode())
                    for index in range(4)]
        observed: list[tuple[int, C.c_void_p, C.c_void_p] | None] = [None] * 4
        threads = [threading.Thread(
            target=lambda index=index: observed.__setitem__(index, value.invoke(requests[index][0])))
                   for index in range(4)]
        for thread in threads: thread.start()
        for thread in threads:
            thread.join(10)
            require(not thread.is_alive(), "concurrent render did not drain")
        for index, outcome in enumerate(observed):
            require(outcome is not None and outcome[0] == INVOKE_OK and outcome[1] and not outcome[2],
                    f"concurrent render {index} failed")
            info = ResultInfo(); info.struct_size = C.sizeof(info); info.abi_version = 2
            require(value.lib.templarity_v0_2_result_get_info(outcome[1], C.byref(info)) == 0 and
                    raw(info.rendered_utf8) == str(index).encode(),
                    f"concurrent render {index} was miscorrelated")
            value.lib.templarity_v0_2_result_release(outcome[1])
        value.release()
    registry.add("lifecycle", "concurrent-calls", concurrent_calls)

    def orderly_reap() -> None:
        before = child_pids()
        value = Api(library, managed_root)
        request, keep = value.make_request(source="live")
        result, _ = value.success(request, "live")
        value.lib.templarity_v0_2_result_release(result)
        during = child_pids()
        require(len(set(during) - set(before)) == 1, "worker process was not observable")
        value.release()
        require(child_pids() == before, "orderly close did not reap worker")
    registry.add("lifecycle", "orderly-close-reap", orderly_reap)


def register_dependencies(registry: Registry, library: Path, managed_root: Path) -> None:
    python = managed_root / "bin" / "python"
    def distribution(name: str, expected: str) -> None:
        output=subprocess.check_output([str(python),"-I","-c",f"import importlib.metadata;print(importlib.metadata.version({name!r}))"],text=True).strip()
        require(output==expected,f"{name} version drift")
    registry.add("dependencies", "jinja2", lambda: distribution("Jinja2","3.1.6"))
    registry.add("dependencies", "markupsafe", lambda: distribution("MarkupSafe","3.0.3"))
    def installed_worker_identity() -> None:
        output = subprocess.check_output(
            [str(python), "-I", "-c",
             "import json,pathlib,templarity_worker;"
             "p=pathlib.Path(templarity_worker.__file__).parent;"
             "print(json.dumps([str(p/n) for n in ('__init__.py','__main__.py','engine.py','main.py')]))"],
            text=True)
        installed = [Path(path) for path in json.loads(output)]
        source_root = ROOT / "worker_v0_2" / "templarity_worker"
        require(all(path.resolve().is_relative_to(managed_root.resolve()) for path in installed),
                "worker module escaped managed root")
        for path in installed:
            require(path.read_bytes() == (source_root / path.name).read_bytes(),
                    f"installed production worker drift: {path.name}")
    registry.add("dependencies", "installed-worker-identity", installed_worker_identity)
    registry.add("dependencies", "transformers-absent", lambda: require(
        subprocess.run([str(python),"-I","-c","import importlib.metadata;import sys;sys.exit(0 if not any(d.metadata['Name'].lower()=='transformers' for d in importlib.metadata.distributions()) else 1)"]).returncode==0,
        "Transformers distribution installed"))
    registry.add("dependencies", "transformers-import-fails", lambda: require(
        subprocess.run([str(python),"-I","-c","import transformers"],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL).returncode!=0,
        "Transformers import succeeded"))
    registry.add("dependencies", "no-libpython", lambda: require(
        "libpython" not in subprocess.check_output(["ldd",str(library)],text=True).lower(),"native library links libpython"))
    source=(ROOT/"worker_v0_2/templarity_worker/main.py").read_text()+(ROOT/"worker_v0_2/templarity_worker/engine.py").read_text()
    registry.add("dependencies", "no-runtime-installer", lambda: require(
        all(token not in source for token in ("subprocess","ensurepip","pip.main","venv.create")),"runtime installer authority found"))
    def no_network() -> None:
        import ast
        modules=set()
        for path in (ROOT/"worker_v0_2/templarity_worker").glob("*.py"):
            tree=ast.parse(path.read_text(),filename=str(path))
            for node in ast.walk(tree):
                if isinstance(node,ast.Import): modules.update(alias.name.split('.')[0] for alias in node.names)
                elif isinstance(node,ast.ImportFrom) and node.module: modules.add(node.module.split('.')[0])
        require(not modules & {"socket","urllib","http","requests","aiohttp"},"network import in worker")
    registry.add("dependencies", "no-network-imports", no_network)


def report(mode: str, library: Path, managed_root: Path) -> dict[str, Any]:
    inventory = strict_json(ROOT / "qualification/t4.5.4/cases.json")
    authenticate_manifest("contracts/t4.5.4/implementation-manifest.json")
    authenticate_manifest("qualification/t4.5.4/evidence-manifest.json")
    temp_parent = Path.home() / "tmp"
    temp_parent.mkdir(parents=True, exist_ok=True)
    scratch = Path(tempfile.mkdtemp(prefix="templarity-t4.5.4-", dir=temp_parent))
    api = Api(library, managed_root)
    try:
        registry = Registry()
        register_basic(registry, api, library, managed_root, scratch)
        register_render_and_errors(registry, api)
        register_bounds(registry, api, library, scratch)
        register_protocol(registry, library, managed_root, scratch)
        register_lifecycle(registry, api, library, managed_root, scratch)
        register_dependencies(registry, library, managed_root)
        executed, counts = registry.run(inventory, mode)
    finally:
        api.release()
        shutil.rmtree(scratch)
    identity = "sha256:" + hashlib.sha256(("\n".join(executed)+"\n").encode()).hexdigest()
    symbols = exported_c_symbols(library)
    return {
        "schema":"templarity.t4.5.4-qualification-report.v1",
        "mode":mode,
        "result":"pass",
        "case_count":len(executed),
        "category_counts":counts,
        "executed_case_identity":identity,
        "api_numeric_identity":2,
        "abi_numeric_identity":2,
        "exported_c_symbol_count":len(symbols),
        "exported_v0_2_symbol_count":len(symbols & V0_2_SYMBOLS),
        "logical_bound_count":26,
        "private_protocol_identity":PROTOCOL,
        "retained_t4_5_2_contract_identity":T452,
        "retained_t4_5_3_contract_identity":T453,
        "production_dependencies":{"Jinja2":"3.1.6","MarkupSafe":"3.0.3","Transformers":None},
        "environment_delta":{
            "python_hash_seed":os.environ.get("PYTHONHASHSEED","default"),
            "locale":os.environ.get("LC_ALL","inherited"),
            "timezone":os.environ.get("TZ","inherited"),
        },
    }


def verify_expected(value: dict[str, Any]) -> None:
    expected = strict_json(ROOT / "qualification/t4.5.4/expected-report.json")
    mode = value["mode"]
    for name in ("result", "case_count", "category_counts", "executed_case_identity",
                 "environment_delta"):
        require(value[name] == expected[mode][name], f"expected {mode} {name} drift")
    for name in ("api_numeric_identity", "abi_numeric_identity",
                 "exported_c_symbol_count", "exported_v0_2_symbol_count", "logical_bound_count",
                 "private_protocol_identity", "retained_t4_5_2_contract_identity",
                 "retained_t4_5_3_contract_identity", "production_dependencies"):
        require(value[name] == expected[name], f"expected common {name} drift")


def main() -> int:
    parser=argparse.ArgumentParser()
    parser.add_argument("--mode",choices=("full","reproducibility"),default="full")
    parser.add_argument("--library",type=Path,required=True)
    parser.add_argument("--managed-root",type=Path,required=True)
    args=parser.parse_args()
    require(args.library.is_file(),"compiled library is missing")
    require((args.managed_root/"bin"/"python").is_file(),"managed interpreter is missing")
    value=report(args.mode,args.library.resolve(),args.managed_root.resolve())
    verify_expected(value)
    print(json.dumps(value,ensure_ascii=False,sort_keys=True,separators=(",",":")))
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (Failure,OSError,ValueError,subprocess.SubprocessError) as error:
        print(f"T4.5.4 qualification failed: {error}",file=sys.stderr)
        raise SystemExit(1)
