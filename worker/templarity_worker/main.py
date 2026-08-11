from __future__ import annotations

import hashlib
import json
import secrets
import struct
import sys
from typing import Any, BinaryIO, NoReturn

from jinja2.exceptions import TemplateError, UndefinedError

PROFILE = "hf-transformers-b3a36037-cpython314-jinja316-v1"
NORMALIZER = "urn:templarity:normalizer:hft-b3a36037:none:v1:sha256:cefe34c1e00b9b58ba155772c30838354ec0aa526c7ceec6f8475e54808d308f"
EVIDENCE = "sha256:0289437fac9b7c01acadd995943ed6d0e44d464e0508336661af893be133af3b"
REFERENCE = "urn:templarity:reference-environment:sha256:676956624f9b84319598a57c76b47deafde42188c8105bf5c38305ec9d13ef49"
WORKER = "urn:templarity:worker:sha256:bb19e299029c6f73fa000821bcffc1bf1c72905344a6f542164023383a74e1dd"
PROTOCOL = "templarity-worker-pipe-v1"
CAPABILITY_NAMES = (
    "StringContent", "NullContent", "StructuredContent", "System", "Developer",
    "GenerationPrompt", "ContinueFinalMessage", "ThinkingInput", "ThinkingOption",
    "ReasoningEffort", "ModelIdentity", "ToolDefinitions", "ToolCalls", "ToolResults",
    "Documents", "ImagePlaceholder", "VideoPlaceholder", "AudioPlaceholder",
    "EnvironmentDate", "OrderedObjectObservation", "ResponseContract", "BuiltInTools",
)
# These are exactly the nine tuples exercised by the retained T1.2 Mistral/Mixtral
# oracle matrix. They do not advertise support for any other capability tuple.
SUPPORTED_BITS = (0, 1, 2, 3, 9, 11, 33, 65, 8193)
SUPPORTED = [
    {
        "compatibility_profile": PROFILE,
        "render_input_normalizer_identity": NORMALIZER,
        "processor_identity": None,
        "required_capability_bits": bits,
    }
    for bits in SUPPORTED_BITS
]

LIMIT_NAMES = (
    "request_json", "json_nesting", "json_nodes", "templates", "template_name",
    "template_source", "template_sources_total", "messages", "role",
    "content_blocks_per_message", "content_blocks_total", "text_or_reasoning_value",
    "text_values_total", "reasoning_values_total", "tool_definitions", "tool_calls",
    "tool_results", "tool_or_function_name", "tool_call_id",
    "tool_definitions_and_arguments", "documents", "documents_raw_slice",
    "ordered_object_members", "ordered_object_key", "media_blocks", "media_id",
    "media_metadata", "special_tokens", "special_token_name", "special_token_value",
    "special_token_values_total", "built_in_tools", "option_non_identity_string",
    "profile_or_authenticated_identity", "rendered_utf8", "media_annotations",
    "emitted_media_literal", "media_required_metadata_names",
    "media_required_metadata_name", "fixed_media_expansion_count",
    "media_count_validation_rule", "tokenizer_mode", "logical_capability_set",
    "canonicalizer_version", "result_metadata", "concurrent_renders",
    "queued_worker_requests", "worker_startup_timeout_ms", "worker_handshake_timeout_ms",
    "worker_render_timeout_ms", "worker_shutdown_timeout_ms", "worker_frame_payload_bytes",
    "diagnostic_bytes", "retained_availability_observations",
)
LIMIT_MAXIMUMS = (
    16777216, 64, 1000000, 64, 256, 4194304, 8388608, 4096, 32, 1024, 16384,
    4194304, 12582912, 8388608, 1024, 4096, 4096, 256, 512, 8388608, 1024,
    8388608, 65536, 256, 16384, 512, 8388608, 1024, 256, 1048576, 4194304,
    256, 256, 512, 67108864, 16384, 1048576, 256, 256, 16777216, 512, 256, 22,
    256, 8388608, 65536, 65536, 60000, 60000, 600000, 60000, 453050368, 65536,
    65536,
)


class ProtocolError(Exception):
    pass


class RenderFailure(Exception):
    def __init__(self, category: str, detail: int) -> None:
        self.category = category
        self.detail = detail


def parse_integer(token: str) -> int:
    if token == "-0" or (token.startswith("-") and len(token) > 2 and token[1] == "0") or (len(token) > 1 and token[0] == "0"):
        raise ProtocolError("noncanonical integer")
    return int(token)


def exact(value: Any, required: set[str]) -> dict[str, Any]:
    if type(value) is not dict or set(value) != required:
        raise ProtocolError("invalid closed object")
    return value


def bounded_text(value: Any, maximum: int, *, empty: bool = True) -> str:
    if type(value) is not str or "\x00" in value or len(value.encode()) > maximum or (not empty and not value):
        raise ProtocolError("bounded string invalid")
    return value


def strict_loads(raw: bytes) -> Any:
    if raw.startswith(b"\xef\xbb\xbf"):
        raise ProtocolError("BOM rejected")
    try:
        text = raw.decode("utf-8", "strict")
    except UnicodeDecodeError as error:
        raise ProtocolError("invalid UTF-8") from error
    if any(0xD800 <= ord(character) <= 0xDFFF for character in text):
        raise ProtocolError("surrogate rejected")

    def pairs(items: list[tuple[str, Any]]) -> dict[str, Any]:
        result: dict[str, Any] = {}
        for name, value in items:
            if name in result:
                raise ProtocolError("duplicate key")
            result[name] = value
        return result

    try:
        return json.loads(
            text,
            object_pairs_hook=pairs,
            parse_int=parse_integer,
            parse_float=lambda _token: (_ for _ in ()).throw(ProtocolError("float rejected")),
            parse_constant=lambda _token: (_ for _ in ()).throw(ProtocolError("constant rejected")),
        )
    except (json.JSONDecodeError, ValueError, RecursionError) as error:
        raise ProtocolError("invalid JSON") from error


def encode(value: Any) -> bytes:
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"), allow_nan=False).encode()


def read_exact(stream: BinaryIO, size: int) -> bytes:
    result = bytearray()
    while len(result) != size:
        chunk = stream.read(size - len(result))
        if not chunk:
            raise EOFError
        result.extend(chunk)
    return bytes(result)


def checked_shape(value: Any, maximum_depth: int, maximum_nodes: int) -> None:
    stack: list[tuple[Any, int]] = [(value, 1)]
    nodes = 0
    while stack:
        current, depth = stack.pop()
        nodes += 1
        if nodes > maximum_nodes or depth > maximum_depth:
            raise ProtocolError("JSON shape limit")
        if type(current) is dict:
            stack.extend((item, depth + 1) for item in current.values())
        elif type(current) is list:
            stack.extend((item, depth + 1) for item in current)


def receive(stream: BinaryIO, maximum: int, maximum_depth: int = 64,
            maximum_nodes: int = 1_000_000) -> dict[str, Any]:
    prefix = read_exact(stream, 4)
    size = struct.unpack("<I", prefix)[0]
    if size > maximum:
        raise ProtocolError("frame limit")
    payload = read_exact(stream, size)
    value = strict_loads(payload)
    if type(value) is not dict:
        raise ProtocolError("message is not object")
    checked_shape(value, maximum_depth, maximum_nodes)
    return value


def send(stream: BinaryIO, value: Any, maximum: int) -> None:
    payload = encode(value)
    if len(payload) > maximum:
        raise ProtocolError("frame limit")
    stream.write(struct.pack("<I", len(payload)))
    stream.write(payload)
    stream.flush()


def verify_environment() -> Any:
    if sys.implementation.name != "cpython" or sys.version_info[:2] != (3, 14):
        raise ProtocolError("Python ABI mismatch")
    from transformers.utils import chat_template_utils
    return chat_template_utils


def validate_hello(value: Any) -> tuple[str, int, str, dict[str, int]]:
    value = exact(value, {"message", "magic", "protocol_identity", "protocol_version",
                         "renderer_implementation_identity", "session_nonce", "effective_limits",
                         "limits_identity", "maximum_frame_payload_bytes"})
    if value["message"] != "renderer_hello" or value["magic"] != "TMPL" or value["protocol_identity"] != PROTOCOL or value["protocol_version"] != 1:
        raise ProtocolError("incompatible protocol")
    nonce = value["session_nonce"]
    if type(nonce) is not str or len(nonce) != 32 or any(c not in "0123456789abcdef" for c in nonce):
        raise ProtocolError("invalid nonce")
    limits = exact(value["effective_limits"], set(LIMIT_NAMES))
    if list(limits) != list(LIMIT_NAMES) or any(
        type(limits[name]) is not int or limits[name] <= 0 or limits[name] > maximum
        for name, maximum in zip(LIMIT_NAMES, LIMIT_MAXIMUMS, strict=True)
    ):
        raise ProtocolError("invalid limits")
    canonical = encode(limits)
    identity = "sha256:" + hashlib.sha256(canonical).hexdigest()
    maximum = limits["worker_frame_payload_bytes"]
    if maximum < 6 * limits["rendered_utf8"] + 6 * limits["result_metadata"] + 65536:
        raise ProtocolError("invalid frame relation")
    if value["limits_identity"] != identity or value["maximum_frame_payload_bytes"] != maximum:
        raise ProtocolError("invalid limits identity")
    return nonce, maximum, identity, limits


def selected_template(request: dict[str, Any], limits: dict[str, int]) -> tuple[str | None, str]:
    template = exact(request["template"], {"owner", "bundle", "selection"})
    if type(template["owner"]) is not str or template["owner"] not in {"tokenizer", "processor"}:
        raise ProtocolError("unsupported owner")
    bundle = template["bundle"]
    selection = template["selection"]
    if type(bundle) is not dict or type(selection) is not dict or \
            type(bundle.get("kind")) is not str or type(selection.get("mode")) is not str:
        raise ProtocolError("template structure invalid")
    if bundle["kind"] == "single":
        exact(bundle, {"kind", "source"})
        source = bounded_text(bundle["source"], limits["template_source"])
        candidates: dict[str, str] | None = None
        source_total = len(source.encode())
    elif bundle["kind"] == "named":
        exact(bundle, {"kind", "candidates"})
        if type(bundle["candidates"]) is not list or not bundle["candidates"] or len(bundle["candidates"]) > limits["templates"]:
            raise ProtocolError("template candidate count invalid")
        names: set[str] = set()
        candidates = {}
        source_total = 0
        for item in bundle["candidates"]:
            exact(item, {"name", "source"})
            name = bounded_text(item["name"], limits["template_name"], empty=False)
            source = bounded_text(item["source"], limits["template_source"])
            if name in names:
                raise ProtocolError("duplicate template candidate")
            names.add(name)
            candidates[name] = source
            source_total += len(source.encode())
    else:
        raise ProtocolError("template bundle invalid")
    mode = selection["mode"]
    if mode == "inline_source":
        exact(selection, {"mode", "source"})
        selected = bounded_text(selection["source"], limits["template_source"])
        source_total += len(selected.encode())
        if source_total > limits["template_sources_total"]:
            raise ProtocolError("template-source aggregate limit")
        return None, selected
    if source_total > limits["template_sources_total"]:
        raise ProtocolError("template-source aggregate limit")
    if candidates is None:
        exact(selection, {"mode"})
        if mode != "profile_default":
            raise ProtocolError("single template selection invalid")
        return None, source
    if mode == "named":
        exact(selection, {"mode", "name"})
        name = bounded_text(selection["name"], limits["template_name"], empty=False)
    elif mode == "profile_default":
        exact(selection, {"mode"})
        name = "default"
    else:
        raise ProtocolError("unsupported selection")
    if name not in candidates:
        raise ProtocolError("missing template")
    return name, candidates[name]


def capability_names(bits: int) -> list[str]:
    return [name for index, name in enumerate(CAPABILITY_NAMES) if bits & (1 << index)]


def invoke_reference(ctu: Any, request: dict[str, Any], source: str,
                     kwargs: dict[str, Any], add_generation_prompt: bool | None,
                     continue_final_message: bool | str) -> list[str]:
    try:
        observation = ctu.render_jinja_template(
            conversations=[request["messages"]], tools=None, documents=None,
            chat_template=source, continue_final_message=continue_final_message,
            add_generation_prompt=add_generation_prompt, **kwargs,
        )
    except UndefinedError as error:
        raise RenderFailure("MissingVariable", 44) from error
    except (TemplateError, TypeError) as error:
        raise RenderFailure("TemplateFailure", 0) from error
    rendered, _indices = observation
    return rendered


def render(message: dict[str, Any], ctu: Any, limits: dict[str, int]) -> dict[str, Any]:
    message = exact(message, {"message", "protocol_version", "session_identity", "request_id",
                              "compatibility_profile", "fallback_policy", "requirements", "request"})
    request_id = message["request_id"]
    requirements = exact(message["requirements"], set(SUPPORTED[0]))
    if message["message"] != "render_request" or type(message["protocol_version"]) is not int or message["protocol_version"] != 1 or \
            type(request_id) is not int or not 1 <= request_id <= 2**64 - 1 or \
            type(message["fallback_policy"]) is not str or \
            message["fallback_policy"] not in {"AllowPython", "CompareWithPython"} or \
            requirements not in SUPPORTED or type(requirements["required_capability_bits"]) is not int or \
            message["compatibility_profile"] != PROFILE:
        raise ProtocolError("invalid render request")
    request = message["request"]
    checked_shape(request, limits["json_nesting"], limits["json_nodes"])
    if len(encode(request)) > limits["request_json"]:
        raise ProtocolError("request limit")
    required = {"schema", "template", "render_input_normalizer_identity", "processor_identity",
                "messages", "special_tokens", "tokenizer_identity", "options"}
    request = exact(request, required)
    if request["schema"] != "templarity.render-request.v1" or request["render_input_normalizer_identity"] != NORMALIZER or request["processor_identity"] is not None:
        raise ProtocolError("request correlation failed")
    if type(request["messages"]) is not list or not request["messages"] or len(request["messages"]) > limits["messages"]:
        raise ProtocolError("messages invalid")
    text_total = 0
    derived_capabilities = 0
    for item in request["messages"]:
        if type(item) is not dict or set(item) not in ({"role"}, {"role", "content"}):
            raise ProtocolError("unsupported message shape")
        role = bounded_text(item["role"], limits["role"], empty=False)
        if role not in {"system", "developer", "user", "assistant", "tool"}:
            raise ProtocolError("invalid message role")
        if role == "system":
            derived_capabilities |= 1 << 3
        elif role == "developer":
            derived_capabilities |= 1 << 4
        elif role == "tool":
            derived_capabilities |= 1 << 13
        if "content" in item:
            content = item["content"]
            if content is None:
                derived_capabilities |= 1 << 1
            else:
                content = bounded_text(content, limits["text_or_reasoning_value"])
                derived_capabilities |= 1
                text_total += len(content.encode())
                if text_total > limits["text_values_total"]:
                    raise ProtocolError("text aggregate limit")
    if type(request["special_tokens"]) is not list or type(request["options"]) is not dict:
        raise ProtocolError("request collections invalid")
    options = request["options"]
    if not set(options) <= {"add_generation_prompt", "continue_final_message"}:
        raise ProtocolError("unsupported request tuple")
    add_generation_prompt: bool | None = False
    if "add_generation_prompt" in options:
        derived_capabilities |= 1 << 5
        add_generation_prompt = options["add_generation_prompt"]
        if add_generation_prompt is not None and type(add_generation_prompt) is not bool:
            raise ProtocolError("generation option invalid")
    continue_final_message: bool | str = False
    if "continue_final_message" in options:
        derived_capabilities |= 1 << 6
        continuation = options["continue_final_message"]
        if continuation is not None:
            continuation = exact(continuation, {"enabled", "final_field"})
            if type(continuation["enabled"]) is not bool or \
                    type(continuation["final_field"]) is not str or \
                    continuation["final_field"] not in {"content", "reasoning", "reasoning_content"}:
                raise ProtocolError("continuation option invalid")
            if continuation["enabled"]:
                continue_final_message = bounded_text(
                    continuation["final_field"], limits["option_non_identity_string"], empty=False)
    if derived_capabilities != requirements["required_capability_bits"]:
        raise ProtocolError("capability correlation failed")
    if len(request["special_tokens"]) > limits["special_tokens"]:
        raise ProtocolError("special-token count")
    kwargs: dict[str, Any] = {}
    token_contract: list[dict[str, Any]] = []
    token_total = 0
    for item in request["special_tokens"]:
        exact(item, {"name", "value"})
        name = bounded_text(item["name"], limits["special_token_name"], empty=False)
        if name in kwargs:
            raise ProtocolError("duplicate special token")
        if item["value"] is not None:
            bounded_text(item["value"], limits["special_token_value"])
            token_total += len(item["value"].encode())
            if token_total > limits["special_token_values_total"]:
                raise ProtocolError("special-token aggregate limit")
            token_contract.append({"atomic": True, "name": name, "value": item["value"]})
        kwargs[name] = item["value"]
    tokenizer_identity = request["tokenizer_identity"]
    prefix = "urn:templarity:tokenizer:sha256:"
    if type(tokenizer_identity) is not str or not tokenizer_identity.startswith(prefix) or \
            len(tokenizer_identity) != len(prefix) + 64 or any(c not in "0123456789abcdef" for c in tokenizer_identity[len(prefix):]):
        raise ProtocolError("tokenizer identity invalid")
    selected_name, source = selected_template(request, limits)
    rendered = invoke_reference(ctu, request, source, kwargs, add_generation_prompt,
                                continue_final_message)
    if len(rendered) != 1:
        raise ProtocolError("unexpected render count")
    if len(rendered[0].encode()) > limits["rendered_utf8"]:
        raise RenderFailure("ResourceLimit", 1034)
    result = {
        "schema": "templarity.render-result.v1",
        "rendered_utf8": rendered[0],
        "backend": "python",
        "selected_template_name": selected_name,
        "raw_hash": "sha256:" + hashlib.sha256(source.encode()).hexdigest(),
        "canonical_hash": None,
        "canonicalizer_version": None,
        "compatibility_profile": PROFILE,
        "render_input_normalizer_identity": NORMALIZER,
        "registry_semantic_identity": None,
        "registry_entry_identity": None,
        "native_formatter_identity": None,
        "response_contract_identity": None,
        "required_capabilities": capability_names(requirements["required_capability_bits"]),
        "exercised_capabilities": capability_names(requirements["required_capability_bits"]),
        "tokenization_contract": {
            "add_special_tokens": False,
            "generation_prompt_applied": False,
            "media_annotations": [],
            "required_special_tokens": token_contract,
            "schema": "templarity.tokenization-contract.v1",
            "template_owns_bos": type(kwargs.get("bos_token")) is str,
            "template_owns_eos": type(kwargs.get("eos_token")) is str,
            "tokenizer_identity": request["tokenizer_identity"],
            "tokenizer_mode": None,
        },
    }
    return {"message": "render_success", "protocol_version": 1,
            "session_identity": message["session_identity"], "request_id": message["request_id"],
            "result": result}


def fail(stream: BinaryIO, session: str, reason: str, maximum: int) -> NoReturn:
    send(stream, {"message": "protocol_failure", "protocol_version": 1,
                  "session_identity": session, "reason": reason}, maximum)
    raise SystemExit(2)


def run() -> int:
    source = sys.stdin.buffer
    sink = sys.stdout.buffer
    initial_maximum = 453050368
    hello = receive(source, initial_maximum)
    nonce, maximum, limits_identity, limits = validate_hello(hello)
    ctu = verify_environment()
    session = "session:" + secrets.token_hex(16)
    send(sink, {
        "message": "worker_hello", "magic": "TMPL", "protocol_identity": PROTOCOL,
        "protocol_version": 1, "renderer_session_nonce": nonce, "session_identity": session,
        "worker_implementation_identity": WORKER, "reference_environment_identity": REFERENCE,
        "qualification_evidence_identity": EVIDENCE, "accepted_limits_identity": limits_identity,
        "maximum_frame_payload_bytes": maximum, "supported_combinations": SUPPORTED,
    }, maximum)
    rendered, _indices = ctu.render_jinja_template(
        conversations=[[{"role": "user", "content": "Hello"}]], tools=None, documents=None,
        chat_template="{{ messages[0].content }}", continue_final_message=False,
        add_generation_prompt=False,
    )
    passed = rendered == ["Hello"]
    send(sink, {"message": "self_test_result", "protocol_version": 1,
                "session_identity": session, "passed": passed,
                "qualification_evidence_identity": EVIDENCE,
                "diagnostic": "" if passed else "reference self-test failed"}, maximum)
    if not passed:
        return 2
    while True:
        incoming = receive(source, maximum, limits["json_nesting"] + 4,
                           limits["json_nodes"] + 64)
        if incoming.get("session_identity") != session:
            fail(sink, session, "invalid_sequence", maximum)
        if incoming.get("message") == "shutdown_request":
            exact(incoming, {"message", "protocol_version", "session_identity"})
            send(sink, {"message": "shutdown_ack", "protocol_version": 1,
                        "session_identity": session}, maximum)
            return 0
        if incoming.get("message") != "render_request":
            fail(sink, session, "invalid_sequence", maximum)
        try:
            response = render(incoming, ctu, limits)
        except ProtocolError:
            fail(sink, session, "invalid_message", maximum)
        except RenderFailure as error:
            send(sink, {"message": "render_failure", "protocol_version": 1,
                        "session_identity": session, "request_id": incoming["request_id"],
                        "category": error.category, "detail": error.detail,
                        "diagnostic": "reference render failed"}, maximum)
        else:
            send(sink, response, maximum)


def main() -> None:
    if sys.argv != [sys.argv[0], "--templarity-worker-pipe-v1"]:
        raise SystemExit(2)
    try:
        raise SystemExit(run())
    except (EOFError, BrokenPipeError):
        raise SystemExit(2) from None
    except ProtocolError:
        raise SystemExit(2) from None


if __name__ == "__main__":
    main()
