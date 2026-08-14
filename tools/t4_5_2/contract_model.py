"""Execution-backed model for the T4.5.2 logical contract.

This development-only module is not the ABI v0.2 front end or worker.
"""

from __future__ import annotations

from copy import deepcopy
import hashlib
import json
import math
import re
from typing import Any, Iterator


INTEGER = re.compile(r"(?:0|-?[1-9][0-9]*)\Z")
DECIMAL = re.compile(r"-?(?:0|[1-9][0-9]*)\.[0-9]*[1-9]\Z")
BOUND_DETAILS = {
    "raw_context_json":"RawContextJson", "json_depth":"JsonDepth", "json_nodes":"JsonNodes",
    "object_members":"ObjectMembers", "object_members_total":"ObjectMembersTotal",
    "array_items":"ArrayItems", "array_items_total":"ArrayItemsTotal", "object_key":"ObjectKey",
    "string_value":"StringValue", "number_token":"NumberToken",
    "operation_id":"OperationId", "tokenizer_identity":"TokenizerIdentity",
    "continuation_field_name":"ContinuationFieldName", "template_source":"TemplateSource",
    "template_member_name":"TemplateMemberName", "template_members":"TemplateMembers",
    "template_sources_total":"TemplateSourcesTotal", "template_ast_nodes":"TemplateAstNodes",
    "include_inheritance_depth":"IncludeInheritanceDepth", "loop_iterations":"LoopIterations",
    "range_items":"RangeItems", "macro_template_recursion":"MacroTemplateRecursion",
    "generation_regions":"GenerationRegions", "rendered_utf8":"RenderedUtf8",
    "diagnostic_utf8":"DiagnosticUtf8",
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


def _decode_integer(token: str, limits: dict[str, int]) -> int:
    if len(token.encode()) > limits["number_token"]:
        fail("ResourceLimit", "NumberToken")
    if not INTEGER.fullmatch(token) or token == "-0":
        fail("InvalidRequest", "InvalidNumber")
    value = int(token)
    if not -(1 << 63) <= value <= (1 << 63) - 1:
        fail("InvalidRequest", "InvalidNumber")
    return value


def _decode_decimal(token: str, limits: dict[str, int]) -> float:
    if len(token.encode()) > limits["number_token"]:
        fail("ResourceLimit", "NumberToken")
    if not DECIMAL.fullmatch(token):
        fail("InvalidRequest", "InvalidNumber")
    value = float(token)
    if not math.isfinite(value) or value == 0.0:
        fail("InvalidRequest", "InvalidNumber")
    return value


def strict_decode(data: bytes, limits: dict[str, int]) -> dict[str, Any]:
    enforce_bound("raw_context_json", len(data), limits)
    if data.startswith(b"\xef\xbb\xbf"):
        fail("InvalidRequest", "BomNotPermitted")
    try:
        text = data.decode("utf-8", "strict")
    except UnicodeDecodeError:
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
            parse_int=lambda token: _decode_integer(token, limits),
            parse_float=lambda token: _decode_decimal(token, limits),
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


def validate_context(root: dict[str, Any], limits: dict[str, int]) -> int:
    stack: list[tuple[Any, int]] = [(root, 1)]
    nodes = members = items = logical = 0
    while stack:
        value, depth = stack.pop()
        nodes = checked_add(nodes, 1)
        enforce_bound("json_nodes", nodes, limits)
        enforce_bound("json_depth", depth, limits)
        if type(value) is dict:
            enforce_bound("object_members", len(value), limits)
            members = checked_add(members, len(value))
            enforce_bound("object_members_total", members, limits)
            logical = checked_add(logical, 8)
            for name, member in reversed(tuple(value.items())):
                try:
                    raw = name.encode("utf-8")
                except UnicodeEncodeError:
                    fail("InvalidRequest", "InvalidUtf8")
                if b"\0" in raw:
                    fail("InvalidRequest", "EmbeddedNul")
                enforce_bound("object_key", len(raw), limits)
                logical = checked_add(logical, len(raw))
                stack.append((member, depth + 1))
        elif type(value) is list:
            enforce_bound("array_items", len(value), limits)
            items = checked_add(items, len(value))
            enforce_bound("array_items_total", items, limits)
            logical = checked_add(logical, 8)
            stack.extend((member, depth + 1) for member in reversed(value))
        elif type(value) is str:
            try:
                raw = value.encode("utf-8")
            except UnicodeEncodeError:
                fail("InvalidRequest", "InvalidUtf8")
            if b"\0" in raw:
                fail("InvalidRequest", "EmbeddedNul")
            enforce_bound("string_value", len(raw), limits)
            logical = checked_add(logical, len(raw))
        elif type(value) is float:
            if not math.isfinite(value) or value == 0.0 and math.copysign(1.0, value) < 0:
                fail("InvalidRequest", "InvalidNumber")
            logical = checked_add(logical, 8)
        elif type(value) is int and type(value) is not bool:
            if not -(1 << 63) <= value <= (1 << 63) - 1:
                fail("InvalidRequest", "InvalidNumber")
            logical = checked_add(logical, 8)
        elif type(value) in {bool, type(None)}:
            logical = checked_add(logical, 8)
        else:
            fail("InvalidRequest", "SchemaViolation")
    return logical


def project_context(context: dict[str, Any], options: dict[str, Any], limits: dict[str, int]) -> dict[str, Any]:
    if "add_generation_prompt" in context:
        fail("InvalidRequest", "SemanticViolation")
    projected = deepcopy(context)
    projected.setdefault("messages", [])
    projected.setdefault("tools", None)
    projected.setdefault("documents", None)
    projected["add_generation_prompt"] = options.get("add_generation_prompt", False)
    validate_context(projected, limits)
    return projected


def validate_operation_timeout(request: dict[str, Any], limits: dict[str, int]) -> int:
    timeout = request.get("operation_timeout_ms")
    if type(timeout) is not int or timeout < 0:
        fail("InvalidRequest", "SemanticViolation")
    enforce_bound("operation_timeout", timeout, limits)
    return timeout


def validate_operation(request: dict[str, Any], limits: dict[str, int],
                       *, timeout_validated: bool = False) -> None:
    if not timeout_validated:
        validate_operation_timeout(request, limits)
    operation_id = request.get("operation_id")
    tokenizer = request.get("tokenization", {}).get("tokenizer_identity")
    if type(operation_id) is not str or not operation_id or "\0" in operation_id:
        fail("InvalidRequest", "SemanticViolation")
    if type(tokenizer) is not str or not tokenizer or "\0" in tokenizer:
        fail("InvalidRequest", "SemanticViolation")
    enforce_bound("operation_id", len(operation_id.encode()), limits)
    enforce_bound("tokenizer_identity", len(tokenizer.encode()), limits)
    option = request.get("chat_options", {}).get("continue_final_message")
    if type(option) is str:
        enforce_bound("continuation_field_name", len(option.encode()), limits)


def select_template(spec: dict[str, Any], limits: dict[str, int]) -> tuple[str, str | None, dict[str, str]]:
    if type(spec) is not dict:
        fail("TemplateSelection", "InvalidBundle")
    if spec.get("kind") == "single" and set(spec) == {"kind", "source"}:
        source = spec["source"]
        if type(source) is not str or "\0" in source:
            fail("TemplateSelection", "InvalidBundle")
        enforce_bound("template_source", len(source.encode()), limits)
        return source, None, {}
    if spec.get("kind") != "bundle" or set(spec) != {"kind", "members", "selected"}:
        fail("TemplateSelection", "InvalidBundle")
    members, selected = spec["members"], spec["selected"]
    if type(members) is not list or not members:
        fail("TemplateSelection", "InvalidBundle")
    enforce_bound("template_members", len(members), limits)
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
        enforce_bound("template_member_name", len(name.encode()), limits)
        enforce_bound("template_source", len(source.encode()), limits)
        if name in mapping:
            fail("TemplateSelection", "DuplicateTemplateName")
        mapping[name] = source
        total = checked_add(total, len(source.encode()))
        enforce_bound("template_sources_total", total, limits)
    if selected not in mapping:
        fail("TemplateSelection", "SelectedMemberMissing")
    return mapping[selected], selected, mapping


def validate_literal_template_graph(mapping: dict[str, str], limits: dict[str, int]) -> None:
    import jinja2
    from jinja2 import meta

    environment = make_environment(limits, loader=jinja2.DictLoader(mapping))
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
        value = 1
        for target in graph.get(name, []):
            if target not in graph:
                fail("TemplateSelection", "SelectedMemberMissing")
            value = max(value, 1 + depth(target, active + (name,)))
        enforce_bound("include_inheritance_depth", value, limits)
        memo[name] = value
        return value

    for name in graph:
        depth(name, ())


class RenderState:
    def __init__(self, limits: dict[str, int]) -> None:
        self.limits = limits
        self.loop_iterations = 0
        self.macro_depth = 0
        self.template_depth = 0
        self.active_templates: list[str] = []
        self.generation_regions = 0
        self.blocks: list[str] = []
        self.spans: list[tuple[int, int]] = []

    def count_iter(self, value: Any) -> Iterator[Any]:
        for item in value:
            self.loop_iterations = checked_add(self.loop_iterations, 1)
            enforce_bound("loop_iterations", self.loop_iterations, self.limits)
            yield item

    def bounded_range(self, *args: int) -> range:
        try:
            value = range(*args)
        except (TypeError, ValueError, OverflowError):
            fail("TemplateEvaluation", "InvalidOperation")
        enforce_bound("range_items", len(value), self.limits)
        return value


def make_environment(limits: dict[str, int], loader: Any = None) -> Any:
    import jinja2
    from jinja2.ext import Extension
    from jinja2.sandbox import ImmutableSandboxedEnvironment
    from jinja2.visitor import NodeTransformer

    class LoopInstrumenter(NodeTransformer):
        def visit_For(self, node: Any, *args: Any, **kwargs: Any) -> Any:
            node = self.generic_visit(node, *args, **kwargs)
            node.iter = jinja2.nodes.Call(
                jinja2.nodes.Name("_templarity_count_iter", "load"),
                [node.iter], [], None, None,
            ).set_lineno(node.lineno)
            return node

    class Generation(Extension):
        tags = {"generation"}

        def parse(self, parser: Any) -> Any:
            line = next(parser.stream).lineno
            body = parser.parse_statements(["name:endgeneration"], drop_needle=True)
            return jinja2.nodes.CallBlock(self.call_method("record"), [], [], body).set_lineno(line)

        def record(self, caller: Any) -> str:
            state = getattr(self.environment, "_templarity_state", None)
            emitted = caller()
            if state is not None:
                state.generation_regions = checked_add(state.generation_regions, 1)
                enforce_bound("generation_regions", state.generation_regions, state.limits)
                start = len("".join(state.blocks).encode())
                state.spans.append((start, start + len(emitted.encode())))
            return emitted

    class BoundedTemplate(jinja2.Template):
        @classmethod
        def from_code(cls, environment: Any, code: Any, globals: Any,
                      uptodate: Any = None) -> Any:
            template = super().from_code(environment, code, globals, uptodate)
            original = template.root_render_func

            def bounded_root(*args: Any, **kwargs: Any) -> Iterator[str]:
                state = environment._templarity_state
                if state is None:
                    yield from original(*args, **kwargs)
                    return
                name = template.name
                if name is not None and name in state.active_templates:
                    fail("ResourceLimit", "IncludeCycle")
                state.template_depth = checked_add(state.template_depth, 1)
                enforce_bound("include_inheritance_depth", state.template_depth, state.limits)
                if name is not None:
                    state.active_templates.append(name)
                try:
                    yield from original(*args, **kwargs)
                finally:
                    if name is not None:
                        require_name = state.active_templates.pop()
                        if require_name != name:
                            fail("InternalInvariant", "InvariantViolation")
                    state.template_depth -= 1

            template.root_render_func = bounded_root
            return template

    class Environment(ImmutableSandboxedEnvironment):
        _json_types = {dict, list, str, int, float, bool, type(None)}

        def _parse(self, source: str, name: str | None, filename: str | None) -> Any:
            return LoopInstrumenter().visit(super()._parse(source, name, filename))

        def is_safe_attribute(self, obj: Any, attr: str, value: Any) -> bool:
            methods = {
                dict: {"get", "items", "keys", "values"},
                list: {"count", "index"},
                str: {"capitalize","casefold","center","count","endswith","expandtabs","find","format","index","isalnum","isalpha","isascii","isdecimal","isdigit","isidentifier","islower","isnumeric","isprintable","isspace","istitle","isupper","join","ljust","lower","lstrip","partition","removeprefix","removesuffix","replace","rfind","rindex","rjust","rpartition","rsplit","rstrip","split","splitlines","startswith","strip","swapcase","title","upper","zfill"},
                int: set(), float: set(), bool: set(), type(None): set(),
            }
            if type(obj) in methods:
                return not attr.startswith("_") and attr in methods[type(obj)]
            return super().is_safe_attribute(obj, attr, value)

        def getattr(self, obj: Any, attribute: str) -> Any:
            if type(obj) not in self._json_types:
                return super().getattr(obj, attribute)
            try:
                value = getattr(obj, attribute)
            except AttributeError:
                try:
                    return obj[attribute]
                except (KeyError, IndexError, TypeError):
                    return self.undefined(obj=obj, name=attribute)
            if self.is_safe_attribute(obj, attribute, value):
                return value
            fail("UnsupportedEnvironment", "UnsafeAccess")

        def getitem(self, obj: Any, argument: Any) -> Any:
            try:
                return obj[argument]
            except (AttributeError, TypeError, LookupError):
                if isinstance(argument, str) and type(obj) in self._json_types:
                    try:
                        value = getattr(obj, argument)
                    except AttributeError:
                        return self.undefined(obj=obj, name=argument)
                    if self.is_safe_attribute(obj, argument, value):
                        return value
                    fail("UnsupportedEnvironment", "UnsafeAccess")
                return super().getitem(obj, argument)

        def call(self, context: Any, obj: Any, *args: Any, **kwargs: Any) -> Any:
            state = getattr(self, "_templarity_state", None)
            if state is not None and isinstance(obj, jinja2.runtime.Macro):
                state.macro_depth = checked_add(state.macro_depth, 1)
                enforce_bound("macro_template_recursion", state.macro_depth, state.limits)
                try:
                    return super().call(context, obj, *args, **kwargs)
                finally:
                    state.macro_depth -= 1
            return super().call(context, obj, *args, **kwargs)

    environment = Environment(
        loader=loader, autoescape=False, trim_blocks=True, lstrip_blocks=True,
        keep_trailing_newline=False, extensions=[Generation, jinja2.ext.loopcontrols],
    )
    environment.template_class = BoundedTemplate
    environment.globals.pop("lipsum", None)
    environment.filters.pop("random", None)
    environment.globals.pop("range", None)
    environment._templarity_state = None

    def active_state() -> RenderState:
        state = environment._templarity_state
        if state is None:
            fail("InternalInvariant", "InvariantViolation")
        return state

    def raise_exception(_value: Any) -> None:
        fail("TemplateControlled", "RaisedByTemplate")

    def tojson(value: Any, ensure_ascii: bool = False, indent: int | None = None,
               separators: Any = None, sort_keys: bool = False) -> str:
        try:
            return json.dumps(value, ensure_ascii=ensure_ascii, indent=indent,
                              separators=separators, sort_keys=sort_keys, allow_nan=False)
        except (TypeError, ValueError, OverflowError):
            fail("TemplateEvaluation", "InvalidOperation")

    environment.globals["range"] = lambda *args: active_state().bounded_range(*args)
    environment.globals["raise_exception"] = raise_exception
    environment.globals["_templarity_count_iter"] = lambda value: active_state().count_iter(value)
    environment.filters["tojson"] = tojson
    return environment


def preflight_environment(environment: Any, source: str) -> None:
    import jinja2

    if re.search(r"\b_templarity[A-Za-z0-9_]*\b", source):
        fail("UnsupportedEnvironment", "UnsupportedGlobal")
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
        if node.name == "strftime_now":
            fail("UnsupportedEnvironment", "TimeHelperUnavailable")


def render_bounded(environment: Any, template: Any, variables: dict[str, Any], limits: dict[str, int]) -> tuple[str, list[tuple[int, int]]]:
    import jinja2

    state = RenderState(limits)
    if environment._templarity_state is not None:
        fail("InternalInvariant", "InvariantViolation")
    environment._templarity_state = state
    total = 0
    try:
        try:
            for block in template.generate(**variables):
                encoded = block.encode()
                total = checked_add(total, len(encoded))
                enforce_bound("rendered_utf8", total, limits)
                state.blocks.append(block)
        except LogicalFailure:
            raise
        except jinja2.UndefinedError:
            fail("UndefinedUse", "UndefinedOperation")
        except jinja2.exceptions.SecurityError:
            fail("UnsupportedEnvironment", "UnsafeAccess")
        except (ArithmeticError, TypeError, ValueError, OverflowError):
            fail("TemplateEvaluation", "InvalidOperation")
    finally:
        environment._templarity_state = None
    rendered = "".join(state.blocks)
    validate_spans(rendered, state.spans)
    return rendered, state.spans


def validate_spans(rendered: str, spans: list[tuple[int, int]]) -> None:
    raw = rendered.encode()
    boundaries = {0, len(raw)}
    offset = 0
    for character in rendered:
        offset += len(character.encode())
        boundaries.add(offset)
    prior = 0
    for start, end in spans:
        if start not in boundaries or end not in boundaries or start > end or start < prior:
            fail("InternalInvariant", "InvariantViolation")
        prior = end


def continuation_selection(projected: dict[str, Any], options: dict[str, Any]) -> tuple[str, str] | None:
    option = options.get("continue_final_message")
    if option in {None, False}:
        return None
    if options.get("add_generation_prompt") is True:
        fail("ContinuationFailure", "ConflictWithGenerationPrompt")
    if options.get("track_generation") is True:
        fail("ContinuationFailure", "ConflictWithGenerationTracking")
    messages = projected.get("messages")
    if type(messages) is not list or not messages or type(messages[-1]) is not dict:
        fail("ContinuationFailure", "FinalMessageMissing")
    field = "content" if option is True else option
    if field not in messages[-1]:
        fail("ContinuationFailure", "SelectedFieldMissing")
    value = messages[-1][field]
    if type(value) is list:
        for block in reversed(value):
            if type(block) is dict and type(block.get("text")) is str:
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


def execution_plan(policy: str, *, native_eligible: bool, fallback_available: bool) -> list[str]:
    backend = resolve_backend(policy, native_eligible=native_eligible, fallback_available=fallback_available)
    return ["Native", "PythonFallback"] if backend == "ComparedNativeAndPython" else [backend]


def execute_plan(plan: list[str], outcomes: dict[str, dict[str, Any] | LogicalFailure | None],
                 calls: list[str]) -> list[dict[str, Any]]:
    observations: list[dict[str, Any]] = []
    for backend in plan:
        calls.append(backend)
        outcome = outcomes.get(backend)
        if isinstance(outcome, LogicalFailure):
            observations.append({"error":{"category":outcome.category, "detail":outcome.detail}})
        else:
            observations.append({} if outcome is None else outcome)
    if len(observations) == 1:
        error = observations[0].get("error")
        if error is not None:
            fail(error["category"], error["detail"])
        return observations
    if len(observations) != 2:
        fail("InternalInvariant", "InvariantViolation")
    compare_observations(observations[0], observations[1])
    error = observations[0].get("error")
    if error is not None:
        fail(error["category"], error["detail"])
    return observations


def deadline_outcome(timeout_ms: int, elapsed_ms: int, *, cancelled: bool = False) -> None:
    if cancelled:
        fail("Cancelled", "HostCancellation")
    if timeout_ms == 0:
        fail("DeadlineExpired", "AlreadyExpired")
    if elapsed_ms == timeout_ms:
        fail("DeadlineExpired", "ExactBoundary")
    if elapsed_ms > timeout_ms:
        fail("DeadlineExpired", "ExpiredDuringOperation")


class OperationDeadline:
    def __init__(self, timeout_ms: int) -> None:
        self.timeout_ms = timeout_ms
        self.elapsed_ms = 0
        deadline_outcome(timeout_ms, 0)

    def advance(self, duration_ms: int) -> None:
        if type(duration_ms) is not int or type(duration_ms) is bool or duration_ms < 0:
            fail("InternalInvariant", "InvariantViolation")
        self.elapsed_ms = checked_add(self.elapsed_ms, duration_ms)
        deadline_outcome(self.timeout_ms, self.elapsed_ms)


def execute_operation_model(request: dict[str, Any], context_bytes: bytes,
                            limits: dict[str, int], phase_costs: dict[str, int],
                            *, native_eligible: bool, fallback_available: bool,
                            cancelled: bool = False) -> tuple[str, str]:
    if cancelled:
        deadline_outcome(request.get("operation_timeout_ms", 0), 0, cancelled=True)
    timeout = validate_operation_timeout(request, limits)
    deadline = OperationDeadline(timeout)

    def phase(name: str, function: Any) -> Any:
        failure: LogicalFailure | None = None
        result: Any = None
        try:
            result = function()
        except LogicalFailure as error:
            failure = error
        deadline.advance(phase_costs.get(name, 0))
        if failure is not None:
            raise failure
        return result

    def validation_phase() -> dict[str, Any]:
        context = strict_decode(context_bytes, limits)
        validate_operation(request, limits, timeout_validated=True)
        return context

    context = phase("validation", validation_phase)
    source, selected, mapping = phase("selection", lambda: select_template(request.get("template"), limits))

    def environment_phase() -> tuple[dict[str, Any], Any]:
        projected = project_context(context, request.get("chat_options", {}), limits)
        environment = make_environment(
            limits, loader=None if selected is None else __import__("jinja2").DictLoader(mapping),
        )
        preflight_environment(environment, source)
        if mapping:
            validate_literal_template_graph(mapping, limits)
        return projected, environment

    projected, environment = phase("environment", environment_phase)
    backend = phase("backend", lambda: resolve_backend(
        request.get("fallback_policy"), native_eligible=native_eligible,
        fallback_available=fallback_available,
    ))
    template = environment.from_string(source) if selected is None else environment.get_template(selected)
    rendered, spans = phase("render", lambda: render_bounded(environment, template, projected, limits))

    def result_phase() -> None:
        selection = {"kind":"single"} if selected is None else {"kind":"bundle", "name":selected}
        result = {
            "schema":"templarity.render-result.v2",
            "operation_id":request["operation_id"],
            "rendered_utf8":rendered,
            "template_selection":selection,
            "selected_source_identity":sha256_identity(source.encode()),
            "backend":backend,
            "generation_spans":[{"start_byte":start, "end_byte":end} for start, end in spans],
            "tokenization":{
                "tokenizer_identity":request["tokenization"]["tokenizer_identity"],
                "add_special_tokens":request["tokenization"]["add_special_tokens"],
                "rendered_identity":sha256_identity(rendered.encode()),
            },
        }
        correlate(request, result, limits)

    phase("result", result_phase)
    return backend, rendered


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


def correlate(request: dict[str, Any], result: dict[str, Any], limits: dict[str, int]) -> None:
    source, selected, _mapping = select_template(request["template"], limits)
    selection = {"kind":"single"} if selected is None else {"kind":"bundle","name":selected}
    rendered = result.get("rendered_utf8")
    allowed = {"NativeOnly":{"Native"}, "AllowPython":{"Native", "PythonFallback"},
               "CompareWithPython":{"ComparedNativeAndPython"}}.get(request.get("fallback_policy"), set())
    if (
        result.get("operation_id") != request.get("operation_id")
        or result.get("template_selection") != selection
        or result.get("selected_source_identity") != sha256_identity(source.encode())
        or type(rendered) is not str or result.get("backend") not in allowed
        or result.get("tokenization", {}).get("tokenizer_identity") != request.get("tokenization", {}).get("tokenizer_identity")
        or result.get("tokenization", {}).get("add_special_tokens") != request.get("tokenization", {}).get("add_special_tokens")
        or result.get("tokenization", {}).get("rendered_identity") != sha256_identity(rendered.encode())
    ):
        fail("InternalInvariant", "InvariantViolation")
    enforce_bound("rendered_utf8", len(rendered.encode()), limits)
    enforce_bound("generation_regions", len(result.get("generation_spans", [])), limits)
    spans = [(item["start_byte"], item["end_byte"]) for item in result.get("generation_spans", [])]
    validate_spans(rendered, spans)


def bounded_diagnostic(value: str, limits: dict[str, int]) -> str:
    enforce_bound("diagnostic_utf8", len(value.encode()), limits)
    return value


def operation_prefix(request: dict[str, Any], context_bytes: bytes, limits: dict[str, int],
                     *, native_eligible: bool, fallback_available: bool,
                     cancelled: bool = False) -> str:
    if cancelled:
        deadline_outcome(1, 0, cancelled=True)
    timeout = validate_operation_timeout(request, limits)
    if timeout == 0:
        deadline_outcome(0, 0)
    context = strict_decode(context_bytes, limits)
    validate_operation(request, limits, timeout_validated=True)
    source, _selected, mapping = select_template(request.get("template"), limits)
    project_context(context, request.get("chat_options", {}), limits)
    environment = make_environment(limits)
    preflight_environment(environment, source)
    if mapping:
        validate_literal_template_graph(mapping, limits)
    return resolve_backend(request.get("fallback_policy"), native_eligible=native_eligible,
                           fallback_available=fallback_available)
