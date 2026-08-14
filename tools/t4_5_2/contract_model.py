"""Executable model for the T4.5.2 implementation-independent logical contract.

This is qualification tooling, not the ABI v0.2 native front end or worker.
"""

from __future__ import annotations

from contextlib import contextmanager
from datetime import datetime, timezone
import hashlib
import json
import math
import re
from typing import Any, Iterator


INTEGER = re.compile(r"(?:0|-?[1-9][0-9]*)\Z")
DECIMAL = re.compile(r"-?(?:0|[1-9][0-9]*)\.[0-9]*[1-9]\Z")
TIME = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z\Z")
ALLOWED_TIME_DIRECTIVES = {"%Y", "%m", "%d", "%H", "%M", "%S", "%F", "%T", "%%"}
BOUND_DETAILS = {
    "raw_context_json":"RawContextJson", "json_depth":"JsonDepth", "json_nodes":"JsonNodes",
    "object_members":"ObjectMembers", "object_members_total":"ObjectMembersTotal", "array_items":"ArrayItems",
    "array_items_total":"ArrayItemsTotal", "object_key":"ObjectKey", "string_value":"StringValue",
    "number_token":"NumberToken", "decoded_context":"DecodedContext", "template_source":"TemplateSource",
    "template_member_name":"TemplateMemberName", "template_members":"TemplateMembers",
    "template_sources_total":"TemplateSourcesTotal", "template_ast_nodes":"TemplateAstNodes",
    "include_inheritance_depth":"IncludeInheritanceDepth", "loop_iterations":"LoopIterations",
    "range_items":"RangeItems", "macro_template_recursion":"MacroTemplateRecursion",
    "generation_regions":"GenerationRegions", "rendered_utf8":"RenderedUtf8",
    "result_metadata":"ResultMetadata", "diagnostic_utf8":"DiagnosticUtf8",
    "operation_timeout":"OperationTimeoutMaximum",
}


class LogicalFailure(Exception):
    def __init__(self, category: str, detail: str) -> None:
        super().__init__(f"{category}/{detail}")
        self.category = category
        self.detail = detail


def fail(category: str, detail: str) -> None:
    raise LogicalFailure(category, detail)


def sha256_identity(data: bytes) -> str:
    return "sha256:" + hashlib.sha256(data).hexdigest()


def checked_add(current: int, addition: int, maximum: int = (1 << 64) - 1) -> int:
    if current < 0 or addition < 0 or current > maximum - addition:
        fail("ResourceLimit", "CheckedOverflow")
    return current + addition


def enforce_bound(name: str, observed: int, limits: dict[str, int]) -> None:
    if name not in BOUND_DETAILS or name not in limits or observed < 0:
        fail("InternalInvariant", "InvariantViolation")
    if observed > limits[name]:
        fail("ResourceLimit", BOUND_DETAILS[name])


def validate_numeric_result(value: int | float) -> None:
    if type(value) is int and type(value) is not bool and not -(1 << 63) <= value <= (1 << 63) - 1:
        fail("TemplateEvaluation", "InvalidOperation")
    if type(value) is float:
        if not math.isfinite(value):
            fail("TemplateEvaluation", "NonFiniteResult")
        if value == 0.0 and math.copysign(1.0, value) < 0:
            fail("TemplateEvaluation", "InvalidOperation")


def _decode_integer(token: str) -> int:
    if len(token) > 768:
        fail("ResourceLimit", "NumberToken")
    if not INTEGER.fullmatch(token) or token == "-0":
        fail("InvalidRequest", "InvalidNumber")
    value = int(token)
    if not -(1 << 63) <= value <= (1 << 63) - 1:
        fail("InvalidRequest", "InvalidNumber")
    return value


def _decode_decimal(token: str) -> float:
    if len(token) > 768:
        fail("ResourceLimit", "NumberToken")
    if not DECIMAL.fullmatch(token):
        fail("InvalidRequest", "InvalidNumber")
    value = float(token)
    if not math.isfinite(value) or value == 0.0:
        fail("InvalidRequest", "InvalidNumber")
    return value


def strict_decode(data: bytes, limits: dict[str, int]) -> dict[str, Any]:
    if len(data) > limits["raw_context_json"]:
        fail("ResourceLimit", "RawContextJson")
    if data.startswith(b"\xef\xbb\xbf"):
        fail("InvalidRequest", "BomNotPermitted")
    try:
        text = data.decode("utf-8", "strict")
    except UnicodeDecodeError:
        fail("InvalidRequest", "InvalidUtf8")
    if any(0xD800 <= ord(character) <= 0xDFFF for character in text):
        fail("InvalidRequest", "InvalidUtf8")

    def pairs(items: list[tuple[str, Any]]) -> dict[str, Any]:
        value: dict[str, Any] = {}
        for name, member in items:
            if name in value:
                fail("InvalidRequest", "DuplicateMember")
            value[name] = member
        return value

    try:
        value = json.loads(
            text,
            object_pairs_hook=pairs,
            parse_int=_decode_integer,
            parse_float=_decode_decimal,
            parse_constant=lambda _token: fail("InvalidRequest", "InvalidNumber"),
        )
    except LogicalFailure:
        raise
    except (json.JSONDecodeError, RecursionError, ValueError):
        fail("InvalidRequest", "JsonSyntax")
    if type(value) is not dict:
        fail("InvalidRequest", "SchemaViolation")
    validate_context(value, limits)
    return value


def validate_context(root: dict[str, Any], limits: dict[str, int]) -> None:
    stack: list[tuple[Any, int]] = [(root, 1)]
    nodes = members = array_items = logical = 0
    while stack:
        value, depth = stack.pop()
        nodes = checked_add(nodes, 1)
        if nodes > limits["json_nodes"]:
            fail("ResourceLimit", "JsonNodes")
        if depth > limits["json_depth"]:
            fail("ResourceLimit", "JsonDepth")
        if type(value) is dict:
            logical = checked_add(logical, 8)
            if len(value) > limits["object_members"]:
                fail("ResourceLimit", "ObjectMembers")
            members = checked_add(members, len(value))
            if members > limits["object_members_total"]:
                fail("ResourceLimit", "ObjectMembersTotal")
            for name, member in reversed(tuple(value.items())):
                raw = name.encode("utf-8")
                if b"\0" in raw:
                    fail("InvalidRequest", "EmbeddedNul")
                if len(raw) > limits["object_key"]:
                    fail("ResourceLimit", "ObjectKey")
                logical = checked_add(logical, len(raw))
                stack.append((member, depth + 1))
        elif type(value) is list:
            logical = checked_add(logical, 8)
            if len(value) > limits["array_items"]:
                fail("ResourceLimit", "ArrayItems")
            array_items = checked_add(array_items, len(value))
            if array_items > limits["array_items_total"]:
                fail("ResourceLimit", "ArrayItemsTotal")
            stack.extend((member, depth + 1) for member in reversed(value))
        elif type(value) is str:
            try:
                raw = value.encode("utf-8")
            except UnicodeEncodeError:
                fail("InvalidRequest", "InvalidUtf8")
            if b"\0" in raw:
                fail("InvalidRequest", "EmbeddedNul")
            if len(raw) > limits["string_value"]:
                fail("ResourceLimit", "StringValue")
            logical = checked_add(logical, len(raw))
        elif type(value) is float:
            logical = checked_add(logical, 8)
            if not math.isfinite(value) or value == 0.0 and math.copysign(1.0, value) < 0:
                fail("InvalidRequest", "InvalidNumber")
        elif type(value) is int and type(value) is not bool:
            logical = checked_add(logical, 8)
            if not -(1 << 63) <= value <= (1 << 63) - 1:
                fail("InvalidRequest", "InvalidNumber")
        elif type(value) in {bool, type(None)}:
            logical = checked_add(logical, 8)
        else:
            fail("InvalidRequest", "SchemaViolation")
        if logical > limits["decoded_context"]:
            fail("ResourceLimit", "DecodedContext")


def select_template(spec: dict[str, Any], limits: dict[str, int]) -> tuple[str, str | None, dict[str, str]]:
    if type(spec) is not dict:
        fail("TemplateSelection", "InvalidBundle")
    if spec.get("kind") == "single" and set(spec) == {"kind", "source"}:
        source = spec["source"]
        if type(source) is not str or "\0" in source:
            fail("TemplateSelection", "InvalidBundle")
        if len(source.encode()) > limits["template_source"]:
            fail("ResourceLimit", "TemplateSource")
        return source, None, {}
    if spec.get("kind") != "bundle" or set(spec) != {"kind", "members", "selected"}:
        fail("TemplateSelection", "InvalidBundle")
    members, selected = spec["members"], spec["selected"]
    if type(members) is not list or not members or len(members) > limits["template_members"]:
        fail("ResourceLimit" if type(members) is list else "TemplateSelection", "TemplateMembers" if type(members) is list else "InvalidBundle")
    if type(selected) is not str or not selected or "\0" in selected:
        fail("TemplateSelection", "InvalidBundle")
    mapping: dict[str, str] = {}
    total = 0
    for member in members:
        if type(member) is not dict or set(member) != {"name", "source"}:
            fail("TemplateSelection", "InvalidBundle")
        name, source = member["name"], member["source"]
        if type(name) is not str or not name or "\0" in name or type(source) is not str or "\0" in source:
            fail("TemplateSelection", "InvalidBundle")
        if len(name.encode()) > limits["template_member_name"]:
            fail("ResourceLimit", "TemplateMemberName")
        if len(source.encode()) > limits["template_source"]:
            fail("ResourceLimit", "TemplateSource")
        if name in mapping:
            fail("TemplateSelection", "DuplicateTemplateName")
        mapping[name] = source
        total = checked_add(total, len(source.encode()))
    if total > limits["template_sources_total"]:
        fail("ResourceLimit", "TemplateSourcesTotal")
    if selected not in mapping:
        fail("TemplateSelection", "SelectedMemberMissing")
    return mapping[selected], selected, mapping


def validate_literal_template_graph(mapping: dict[str, str], limits: dict[str, int]) -> None:
    import jinja2
    from jinja2 import meta

    environment = make_environment(loader=jinja2.DictLoader(mapping))
    graph: dict[str, list[str]] = {}
    nodes = 0
    for name, source in mapping.items():
        try:
            tree = environment.parse(source)
        except jinja2.TemplateSyntaxError:
            fail("TemplateSyntax", "InvalidSyntax")
        nodes = checked_add(nodes, 1 + sum(1 for _ in tree.find_all(jinja2.nodes.Node)))
        enforce_bound("template_ast_nodes", nodes, limits)
        graph[name] = [item for item in meta.find_referenced_templates(tree) if item is not None]

    memo: dict[str, int] = {}

    def depth(name: str, active: tuple[str, ...]) -> int:
        if name in active:
            fail("ResourceLimit", "IncludeCycle")
        if name in memo:
            return memo[name]
        if name not in graph:
            fail("TemplateSelection", "SelectedMemberMissing")
        value = 1
        for target in graph[name]:
            if target not in graph:
                fail("TemplateSelection", "SelectedMemberMissing")
            value = max(value, 1 + depth(target, active + (name,)))
        if value > limits["include_inheritance_depth"]:
            fail("ResourceLimit", "IncludeInheritanceDepth")
        memo[name] = value
        return value

    for name in graph:
        depth(name, ())


def parse_time_authority(value: str | None) -> datetime:
    if value is None:
        fail("UnsupportedEnvironment", "TimeAuthorityRequired")
    if type(value) is not str or not TIME.fullmatch(value):
        fail("UnsupportedEnvironment", "InvalidTimeAuthority")
    try:
        instant = datetime.strptime(value, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)
    except ValueError:
        fail("UnsupportedEnvironment", "InvalidTimeAuthority")
    if instant.strftime("%Y-%m-%dT%H:%M:%SZ") != value:
        fail("UnsupportedEnvironment", "InvalidTimeAuthority")
    return instant


def format_time(instant: datetime, format_value: str) -> str:
    index = 0
    while index < len(format_value):
        if format_value[index] != "%":
            index += 1
            continue
        token = format_value[index:index + 2]
        if token not in ALLOWED_TIME_DIRECTIVES:
            fail("UnsupportedEnvironment", "TimeFormatUnsupported")
        index += 2
    return instant.strftime(format_value)


def validate_spans(rendered: str, spans: list[tuple[int, int]]) -> None:
    raw = rendered.encode("utf-8")
    boundaries = {0, len(raw)}
    offset = 0
    for character in rendered:
        offset += len(character.encode("utf-8"))
        boundaries.add(offset)
    prior = 0
    for start, end in spans:
        if start not in boundaries or end not in boundaries or start > end or start < prior:
            fail("InternalInvariant", "InvariantViolation")
        prior = end


def resolve_backend(policy: str, *, native_eligible: bool, fallback_available: bool) -> str:
    if policy == "NativeOnly":
        if not native_eligible:
            fail("FallbackDisabled", "DisabledByPolicy")
        return "Native"
    if policy == "AllowPython":
        if native_eligible:
            return "Native"
        if not fallback_available:
            fail("FallbackUnavailable", "QualifiedFallbackUnavailable")
        return "PythonFallback"
    if policy == "CompareWithPython":
        if not native_eligible:
            fail("NativeIneligible", "ExactTemplateNotEligible")
        if not fallback_available:
            fail("FallbackUnavailable", "QualifiedFallbackUnavailable")
        return "ComparedNativeAndPython"
    fail("InvalidRequest", "SemanticViolation")


def deadline_outcome(timeout_ms: int, elapsed_ms: int, *, cancelled: bool = False) -> None:
    if cancelled:
        fail("Cancelled", "HostCancellation")
    if timeout_ms == 0:
        fail("DeadlineExpired", "AlreadyExpired")
    if elapsed_ms == timeout_ms:
        fail("DeadlineExpired", "ExactBoundary")
    if elapsed_ms > timeout_ms:
        fail("DeadlineExpired", "ExpiredDuringOperation")


def compare_observations(left: dict[str, Any], right: dict[str, Any]) -> None:
    surface = ("rendered_utf8", "template_selection", "selected_source_identity", "generation_spans", "tokenization")
    left_error, right_error = left.get("error"), right.get("error")
    if left_error is not None or right_error is not None:
        if left_error is None or right_error is None:
            fail("ComparisonMismatch", "SuccessErrorMismatch")
        if (left_error.get("category"), left_error.get("detail")) != (right_error.get("category"), right_error.get("detail")):
            fail("ComparisonMismatch", "ErrorMismatch")
        return
    if any(left.get(name) != right.get(name) for name in surface):
        fail("ComparisonMismatch", "SuccessMismatch")


def correlate(request: dict[str, Any], result: dict[str, Any]) -> None:
    source, selected, _mapping = select_template(request["template"], LIMITS_FROM_REQUEST(request))
    selection = {"kind":"single"} if selected is None else {"kind":"bundle","name":selected}
    rendered = result.get("rendered_utf8")
    allowed_backends = {
        "NativeOnly":{"Native"},
        "AllowPython":{"Native", "PythonFallback"},
        "CompareWithPython":{"ComparedNativeAndPython"},
    }.get(request.get("fallback_policy"), set())
    if (
        result.get("operation_id") != request.get("operation_id")
        or result.get("template_selection") != selection
        or result.get("selected_source_identity") != sha256_identity(source.encode())
        or type(rendered) is not str
        or result.get("backend") not in allowed_backends
        or result.get("tokenization", {}).get("tokenizer_identity") != request.get("tokenization", {}).get("tokenizer_identity")
        or result.get("tokenization", {}).get("add_special_tokens") != request.get("tokenization", {}).get("add_special_tokens")
        or result.get("tokenization", {}).get("special_tokens") != request.get("chat", {}).get("special_tokens", {})
        or result.get("tokenization", {}).get("rendered_identity") != sha256_identity(rendered.encode())
    ):
        fail("InternalInvariant", "InvariantViolation")
    spans = [(item["start_byte"], item["end_byte"]) for item in result.get("generation_spans", [])]
    validate_spans(rendered, spans)


_ACTIVE_LIMITS: dict[str, int] = {}


def set_limits(limits: dict[str, int]) -> None:
    _ACTIVE_LIMITS.clear()
    _ACTIVE_LIMITS.update(limits)


def LIMITS_FROM_REQUEST(_request: dict[str, Any]) -> dict[str, int]:
    return _ACTIVE_LIMITS


def make_environment(time_authority: str | None = None, loader: Any = None) -> Any:
    import jinja2
    from jinja2.ext import Extension
    from jinja2.sandbox import ImmutableSandboxedEnvironment

    class Generation(Extension):
        tags = {"generation"}

        def __init__(self, environment: Any) -> None:
            super().__init__(environment)
            environment.extend(templarity_generation_activate=self.activate)
            self.blocks: list[str] | None = None
            self.spans: list[tuple[int, int]] | None = None

        def parse(self, parser: Any) -> Any:
            line = next(parser.stream).lineno
            body = parser.parse_statements(["name:endgeneration"], drop_needle=True)
            return jinja2.nodes.CallBlock(self.call_method("record"), [], [], body).set_lineno(line)

        def record(self, caller: Any) -> str:
            emitted = caller()
            if self.blocks is not None and self.spans is not None:
                start = len("".join(self.blocks).encode())
                self.spans.append((start, start + len(emitted.encode())))
            return emitted

        @contextmanager
        def activate(self, blocks: list[str], spans: list[tuple[int, int]]) -> Iterator[None]:
            self.blocks, self.spans = blocks, spans
            try:
                yield
            finally:
                self.blocks = self.spans = None

    class Environment(ImmutableSandboxedEnvironment):
        def is_safe_attribute(self, obj: Any, attr: str, value: Any) -> bool:
            methods = {
                dict: {"get", "items", "keys", "values"},
                list: {"count", "index"},
                str: {"capitalize","casefold","center","count","endswith","expandtabs","find","format","index","isalnum","isalpha","isascii","isdecimal","isdigit","isidentifier","islower","isnumeric","isprintable","isspace","istitle","isupper","join","ljust","lower","lstrip","partition","removeprefix","removesuffix","replace","rfind","rindex","rjust","rpartition","rsplit","rstrip","split","splitlines","startswith","strip","swapcase","title","upper","zfill"},
            }
            if type(obj) in methods:
                return not attr.startswith("_") and attr in methods[type(obj)]
            return super().is_safe_attribute(obj, attr, value)

    environment = Environment(loader=loader, autoescape=False, trim_blocks=True, lstrip_blocks=True, keep_trailing_newline=False, extensions=[Generation, jinja2.ext.loopcontrols])
    environment.globals.pop("lipsum", None)
    environment.filters.pop("random", None)

    def raise_exception(_value: Any) -> None:
        fail("TemplateControlled", "RaisedByTemplate")

    def tojson(value: Any, ensure_ascii: bool = False, indent: int | None = None, separators: Any = None, sort_keys: bool = False) -> str:
        stack = [value]
        while stack:
            member = stack.pop()
            if type(member) is dict:
                stack.extend(member.values())
            elif type(member) is list:
                stack.extend(member)
            elif type(member) in {int, float}:
                validate_numeric_result(member)
        return json.dumps(value, ensure_ascii=ensure_ascii, indent=indent, separators=separators, sort_keys=sort_keys, allow_nan=False)

    def strftime_now(format_value: str) -> str:
        return format_time(parse_time_authority(time_authority), format_value)

    environment.globals["raise_exception"] = raise_exception
    environment.globals["strftime_now"] = strftime_now
    environment.filters["tojson"] = tojson
    return environment


def preflight_environment(source: str) -> None:
    import jinja2

    environment = make_environment()
    try:
        tree = environment.parse(source)
    except jinja2.TemplateSyntaxError:
        fail("TemplateSyntax", "InvalidSyntax")
    for node in tree.find_all(jinja2.nodes.Filter):
        if node.name == "random":
            fail("UnsupportedEnvironment", "RandomUnavailable")
        if node.name not in environment.filters:
            fail("UnsupportedEnvironment", "UnsupportedFilter")
    for node in tree.find_all(jinja2.nodes.Test):
        if node.name not in environment.tests:
            fail("UnsupportedEnvironment", "UnsupportedTest")
    for node in tree.find_all(jinja2.nodes.Name):
        if node.name == "lipsum":
            fail("UnsupportedEnvironment", "LipsumUnavailable")


def render_public(environment: Any, source: str, variables: dict[str, Any]) -> str:
    import jinja2

    try:
        return environment.from_string(source).render(**variables)
    except LogicalFailure:
        raise
    except jinja2.UndefinedError:
        fail("UndefinedUse", "UndefinedOperation")
    except jinja2.TemplateSyntaxError:
        fail("TemplateSyntax", "InvalidSyntax")
    except jinja2.SecurityError:
        fail("UnsupportedEnvironment", "UnsafeAccess")
    except (ArithmeticError, TypeError, ValueError):
        fail("TemplateEvaluation", "InvalidOperation")


def project_chat(request: dict[str, Any]) -> dict[str, Any]:
    context = dict(request.get("context", {}))
    chat = request.get("chat", {})
    special = chat.get("special_tokens", {})
    base_reserved = {"messages", "tools", "documents", "add_generation_prompt"}
    if base_reserved.intersection(special):
        fail("InvalidRequest", "SemanticViolation")
    reserved = {*base_reserved, *special}
    if reserved.intersection(context):
        fail("InvalidRequest", "SemanticViolation")
    context["messages"] = chat.get("messages", [])
    context["tools"] = chat.get("tools")
    context["documents"] = chat.get("documents")
    context["add_generation_prompt"] = chat.get("add_generation_prompt", False)
    context.update(special)
    return context


def continuation_selection(request: dict[str, Any]) -> tuple[str, Any] | None:
    chat = request.get("chat", {})
    option = chat.get("continue_final_message")
    if option in {None, False}:
        return None
    if chat.get("add_generation_prompt") is True:
        fail("ContinuationFailure", "ConflictWithGenerationPrompt")
    if chat.get("track_generation") is True:
        fail("ContinuationFailure", "ConflictWithGenerationTracking")
    messages = chat.get("messages", [])
    if not messages or type(messages[-1]) is not dict:
        fail("ContinuationFailure", "FinalMessageMissing")
    field = "content" if option is True else option
    if field not in messages[-1]:
        fail("ContinuationFailure", "SelectedFieldMissing")
    value = messages[-1][field]
    if type(value) is list:
        for block in reversed(value):
            if type(block) is dict and "text" in block:
                return field, block["text"]
        fail("ContinuationFailure", "StructuredTextMissing")
    if type(value) is not str:
        fail("ContinuationFailure", "SelectedFieldMissing")
    return field, value


def validate_continuation_reference(field: str, sources: list[str]) -> None:
    if not any(field in source for source in sources):
        fail("ContinuationFailure", "SelectedFieldNotReferenced")


def finalize_continuation(rendered: str, final_value: str) -> str:
    marker = "CONTINUE_FINAL_MESSAGE_TAG "
    stripped = marker.strip()
    if final_value.strip() not in rendered or stripped not in rendered:
        fail("ContinuationFailure", "FinalValueNotRendered")
    position = rendered.rindex(stripped)
    if rendered[position:position + len(marker)] == marker:
        return rendered[:position]
    return rendered[:position].rstrip()


def render_with_spans(template: Any, variables: dict[str, Any]) -> tuple[str, list[tuple[int, int]]]:
    blocks: list[str] = []
    spans: list[tuple[int, int]] = []
    with template.environment.templarity_generation_activate(blocks, spans):
        for block in template.generate(**variables):
            blocks.append(block)
    rendered = "".join(blocks)
    validate_spans(rendered, spans)
    return rendered, spans
