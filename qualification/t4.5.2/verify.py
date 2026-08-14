#!/usr/bin/env python3
"""Execution-backed qualification for the ABI v0.2 logical contract."""

from __future__ import annotations

import argparse
from contextlib import contextmanager
import copy
import hashlib
import importlib.metadata
import json
from pathlib import Path
import sys
from typing import Any, Callable, Iterator

from jsonschema import Draft202012Validator, ValidationError


ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools/t4_5_2"))
import contract_model as model  # noqa: E402

EXPECTED = ROOT / "qualification/t4.5.2/expected-report.json"
SEEN_LOGICAL_CATEGORIES: set[str] = set()


class Failure(Exception):
    pass


def require(condition: bool, message: str) -> None:
    if not condition:
        raise Failure(message)


def digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def canonical(value: Any) -> bytes:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False).encode() + b"\n"


def strict_json(data: bytes) -> Any:
    if data.startswith(b"\xef\xbb\xbf"):
        raise Failure("BOM in JSON artifact")
    try:
        text = data.decode("utf-8", "strict")
    except UnicodeDecodeError as error:
        raise Failure("invalid UTF-8 JSON artifact") from error
    if "\0" in text or any(0xD800 <= ord(character) <= 0xDFFF for character in text):
        raise Failure("invalid scalar in JSON artifact")

    def pairs(items: list[tuple[str, Any]]) -> dict[str, Any]:
        result: dict[str, Any] = {}
        for name, value in items:
            if name in result:
                raise Failure("duplicate JSON artifact member")
            result[name] = value
        return result

    try:
        return json.loads(text, object_pairs_hook=pairs,
                          parse_constant=lambda _token: (_ for _ in ()).throw(Failure("non-finite JSON artifact number")))
    except json.JSONDecodeError as error:
        raise Failure("malformed JSON artifact") from error


def read_json(relative: str, overrides: dict[str, bytes] | None = None) -> Any:
    data = (overrides or {}).get(relative)
    if data is None:
        data = (ROOT / relative).read_bytes()
    return strict_json(data)


def artifact_bytes(relative: str, overrides: dict[str, bytes]) -> bytes:
    if relative.startswith("/") or ".." in Path(relative).parts:
        raise Failure("non-canonical manifest path")
    try:
        return overrides.get(relative, (ROOT / relative).read_bytes())
    except OSError as error:
        raise Failure(f"missing artifact: {relative}") from error


def verify_artifact_list(manifest: dict[str, Any], overrides: dict[str, bytes], *, ordered: bool = False) -> set[str]:
    artifacts = manifest.get("artifacts")
    require(type(artifacts) is list and artifacts, "empty artifact inventory")
    paths: set[str] = set()
    previous = ""
    for item in artifacts:
        require(type(item) is dict and {"path", "bytes", "sha256"} <= set(item), "malformed artifact record")
        path = item["path"]
        require(type(path) is str and path not in paths, "invalid or duplicate artifact path")
        if ordered:
            require(path > previous, "unordered artifact path")
        data = artifact_bytes(path, overrides)
        require(len(data) == item["bytes"] and digest(data) == item["sha256"], f"artifact identity mismatch: {path}")
        paths.add(path)
        previous = path
    return paths


def verify_t451(overrides: dict[str, bytes] | None = None) -> None:
    replacements = overrides or {}
    root_path = "qualification/t4.5.1/evidence-manifest.json"
    manifest = strict_json(artifact_bytes(root_path, replacements))
    require(manifest.get("schema") == "templarity.t4.5.1.evidence-manifest.v1", "wrong retained T4.5.1 root")
    paths = verify_artifact_list(manifest, replacements)
    require({"tools/t4_5_1/candidate.py", "fixtures/t4.5.1/cases.json"} <= paths, "incomplete T4.5.1 evidence")
    roots = manifest.get("retained_roots")
    require(type(roots) is list and [item.get("name") for item in roots] == ["reference-profile", "t1.2-qualification-evidence"], "wrong T4.5.1 retained roots")
    for item in roots:
        data = artifact_bytes(item["path"], replacements)
        require(len(data) == item["bytes"] and digest(data) == item["sha256"], f"retained root mismatch: {item['name']}")

    profile = strict_json(artifact_bytes(roots[0]["path"], replacements))
    declared = profile["evidence"]["qualification_evidence_manifest"]
    profile_path = "qualification/hf-transformers-b3a36037-cpython314-jinja316-v1/evidence-manifest.json"
    profile_data = artifact_bytes(profile_path, replacements)
    require(len(profile_data) == declared["bytes"] and digest(profile_data) == declared["sha256"], "profile evidence correlation mismatch")
    verify_artifact_list(strict_json(profile_data), replacements)

    t12 = strict_json(artifact_bytes(roots[1]["path"], replacements))
    t12_paths = verify_artifact_list(t12, replacements)
    require({"contracts/t1.2/contract-manifest.json", "fixtures/t1.2/fixture-manifest.json"} <= t12_paths, "T1.2 evidence incomplete")
    contract = strict_json(artifact_bytes("contracts/t1.2/contract-manifest.json", replacements))
    contract_paths = verify_artifact_list(contract, replacements)
    require("contracts/t1.2/capture-plan.json" in contract_paths, "T1.2 capture plan unauthenticated")
    listing = "".join(f"{item['path']}\0{item['sha256']}\n" for item in contract["artifacts"]).encode()
    require(contract.get("contract_identity") == "sha256:" + digest(listing), "T1.2 contract identity mismatch")
    fixture = strict_json(artifact_bytes("fixtures/t1.2/fixture-manifest.json", replacements))
    fixture_paths = verify_artifact_list(fixture, replacements)
    require("fixtures/t1.2/oracles/mistral-7b-instruct-v0.1.json" in fixture_paths, "T1.2 oracle unauthenticated")


def verify_manifest(overrides: dict[str, bytes] | None = None) -> tuple[dict[str, Any], str]:
    replacements = overrides or {}
    manifest = strict_json(artifact_bytes("contracts/t4.5.2/contract-manifest.json", replacements))
    require(manifest.get("schema") == "templarity.abi-v0.2-contract-manifest.v1", "wrong contract manifest schema")
    paths = verify_artifact_list(manifest, replacements, ordered=True)
    required = {
        "contracts/t4.5.2/bounds.json", "contracts/t4.5.2/environment.json", "contracts/t4.5.2/errors.json",
        "doc/ABI_V0_2_LOGICAL_CONTRACT.md", "fixtures/t4.5.2/cases.json", "fixtures/t4.5.2/valid-errors.json",
        "qualification/t4.5.2/expected-report.json", "qualification/t4.5.2/verify.py",
        "schemas/templarity.render-request.v2.schema.json", "schemas/templarity.render-result.v2.schema.json",
        "schemas/templarity.logical-error.v2.schema.json", "tools/t4_5_2/contract_model.py",
    }
    require(required <= paths, "manifest omits a required artifact class")
    require("doc/ABI_V0_2_DIRECTION.md" not in paths, "evolving planning document entered frozen contract")
    roots = manifest.get("retained_roots")
    require(type(roots) is list and len(roots) == 1 and roots[0].get("path") == "qualification/t4.5.1/evidence-manifest.json", "wrong retained evidence root")
    root = roots[0]
    root_data = artifact_bytes(root["path"], replacements)
    require(len(root_data) == root["bytes"] and digest(root_data) == root["sha256"], "retained T4.5.1 root mismatch")
    lines = [f"artifact\0{item['path']}\0{item['bytes']}\0{item['sha256']}\n" for item in manifest["artifacts"]]
    lines.append(f"retained\0{root['name']}\0{root['path']}\0{root['bytes']}\0{root['sha256']}\n")
    identity = "sha256:" + digest("".join(lines).encode())
    require(identity == manifest.get("contract_identity"), "aggregate contract identity mismatch")
    verify_t451(replacements)
    return manifest, identity


def load_limits() -> dict[str, int]:
    data = read_json("contracts/t4.5.2/bounds.json")
    result = {item["name"]: item["maximum"] for item in data["limits"]}
    require(len(result) == len(data["limits"]) == len(model.BOUND_DETAILS), "bound inventory mismatch")
    require(set(result) == set(model.BOUND_DETAILS), "bound model drift")
    return result


def expect_failure(function: Callable[[], Any], category: str, detail: str) -> None:
    try:
        function()
    except model.LogicalFailure as error:
        SEEN_LOGICAL_CATEGORIES.add(error.category)
        require((error.category, error.detail) == (category, detail), f"wrong failure: {error}")
    else:
        raise Failure(f"expected {category}/{detail}")


def expect_schema_failure(validator: Draft202012Validator, value: Any) -> None:
    try:
        validator.validate(value)
    except ValidationError:
        return
    raise Failure("schema accepted invalid fixture")


class CaseRegistry:
    def __init__(self) -> None:
        self.functions: dict[str, Callable[[], None]] = {}
        self.positive: set[str] = set()
        self.executed: list[str] = []

    def add(self, category: str, case_id: str, function: Callable[[], None], *, positive: bool = False) -> None:
        key = f"{category}/{case_id}"
        require(key not in self.functions, f"duplicate registered case: {key}")
        self.functions[key] = function
        if positive:
            self.positive.add(key)

    def run(self, inventory: dict[str, Any], mode: str) -> dict[str, int]:
        categories = inventory.get("categories")
        require(type(categories) is dict and categories, "empty case inventory")
        declared_list = [f"{category}/{case_id}" for category, ids in categories.items() for case_id in ids]
        require(len(declared_list) == len(set(declared_list)), "duplicate declared case")
        require(set(declared_list) == set(self.functions), "declared and registered case sets differ")
        selected = declared_list if mode == "full" else inventory.get("reproducibility_cases")
        require(type(selected) is list and selected, "empty reproducibility inventory")
        require(len(selected) == len(set(selected)), "duplicate selected case")
        require(set(selected) <= set(declared_list), "unknown selected case")
        if mode == "reproducibility":
            require(set(selected) <= self.positive, "reproducibility includes a negative or mutation case")
        seen: set[str] = set()
        counts: dict[str, int] = {}
        for key in selected:
            require(key not in seen, f"case executed twice: {key}")
            seen.add(key)
            self.functions[key]()
            self.executed.append(key)
            category = key.split("/", 1)[0]
            counts[category] = counts.get(category, 0) + 1
        require(seen == set(selected), "declared and executed case sets differ")
        return counts


def base_request() -> dict[str, Any]:
    return copy.deepcopy(read_json("fixtures/t4.5.2/valid-request.json"))


def render(source: str, values: dict[str, Any], limits: dict[str, int]) -> tuple[str, list[tuple[int, int]]]:
    environment = model.make_environment(limits)
    model.preflight_environment(environment, source)
    return model.render_bounded(environment, environment.from_string(source), values, limits)


def schema_validators() -> dict[str, Draft202012Validator]:
    result: dict[str, Draft202012Validator] = {}
    for name in ("render-request", "render-result", "logical-error"):
        schema = read_json(f"schemas/templarity.{name}.v2.schema.json")
        Draft202012Validator.check_schema(schema)
        result[name] = Draft202012Validator(schema)
    return result


def exact_qualification_environment() -> str:
    observed = read_json("qualification/t4.5.2/environment.json")
    identity = observed.pop("environment_identity")
    require(identity == "sha256:" + digest(canonical(observed)), "qualification environment identity mismatch")
    require(observed["python_implementation"] == sys.implementation.name, "qualification Python implementation mismatch")
    require(observed["python_version"] == ".".join(map(str, sys.version_info[:3])), "qualification Python version mismatch")
    for name, version in observed["dependencies"].items():
        require(importlib.metadata.version(name) == version, f"qualification dependency mismatch: {name}")
    return identity


def utf8_text(byte_count: int) -> str:
    require(byte_count >= 0, "negative UTF-8 target")
    return "雪" * (byte_count // 3) + "x" * (byte_count % 3)


def expected_result_metadata_size(value: dict[str, Any]) -> int:
    stack: list[Any] = [value]
    logical = 0
    while stack:
        member = stack.pop()
        if type(member) is dict:
            logical += 8
            for name, child in member.items():
                logical += len(name.encode())
                if name != "rendered_utf8":
                    stack.append(child)
        elif type(member) is list:
            logical += 8
            stack.extend(member)
        elif type(member) is str:
            logical += len(member.encode())
        elif type(member) in {int, bool, type(None)}:
            logical += 8
        else:
            raise Failure("invalid independent metadata value")
    return logical


def result_with_metadata_size(target: int, limits: dict[str, int]) -> dict[str, Any]:
    for span_count in range(max(0, target // 42 - 32), target // 42 + 2):
        result = {
            "schema":"templarity.render-result.v2", "operation_id":"雪", "rendered_utf8":"",
            "template_selection":{"kind":"bundle", "name":"n"},
            "selected_source_identity":"sha256:" + "0" * 64, "backend":"Native",
            "generation_spans":[{"start_byte":0, "end_byte":0} for _ in range(span_count)],
            "tokenization":{"tokenizer_identity":"雪", "add_special_tokens":False,
                            "rendered_identity":"sha256:" + "0" * 64},
        }
        size = expected_result_metadata_size(result)
        capacities = ((result, "operation_id", 256),
                      (result["template_selection"], "name", 256),
                      (result["tokenization"], "tokenizer_identity", 512))
        if size <= target <= size + sum(maximum - len(container[field].encode()) for container, field, maximum in capacities):
            remaining = target - size
            for container, field, maximum in capacities:
                addition = min(remaining, maximum - len(container[field].encode()))
                container[field] += "x" * addition
                remaining -= addition
            require(remaining == 0, "metadata target construction failed")
            require(expected_result_metadata_size(result) == target, "independent metadata size mismatch")
            return result
    raise Failure(f"cannot construct schema-valid result metadata size {target}")


def bound_scenario(name: str, observed: int, limits: dict[str, int]) -> None:
    if name == "raw_context_json":
        require(observed >= 2, "raw target too small")
        model.strict_decode(b"{}" + b" " * (observed - 2), limits)
    elif name == "json_depth":
        value: Any = 0
        for _ in range(observed - 1):
            value = {"x":value}
        model.validate_context(value, limits)
    elif name == "json_nodes":
        leaves = observed - 3
        model.validate_context({"a":[0] * (leaves // 2), "b":[0] * (leaves - leaves // 2)}, limits)
    elif name == "object_members":
        model.validate_context({f"k{i}":0 for i in range(observed)}, limits)
    elif name == "object_members_total":
        remaining = observed - 1
        groups = []
        while remaining:
            count = min(remaining, limits["object_members"])
            groups.append({f"k{i}":0 for i in range(count)})
            remaining -= count
        model.validate_context({"g":groups}, limits)
    elif name == "array_items":
        model.validate_context({"x":[0] * observed}, limits)
    elif name == "array_items_total":
        outer_count = observed // 2
        inner_count = observed - outer_count
        model.validate_context({"x":[[0] * inner_count] + [0] * (outer_count - 1)}, limits)
    elif name == "object_key":
        model.validate_context({utf8_text(observed):0}, limits)
    elif name == "string_value":
        model.validate_context({"x":utf8_text(observed)}, limits)
    elif name == "number_token":
        token = b"0." + b"1" * (observed - 2)
        model.strict_decode(b'{"x":' + token + b'}', limits)
    elif name == "decoded_context":
        projected_default_cost = 75
        require(observed > projected_default_cost, "decoded target too small")
        remaining = observed - projected_default_cost - 8
        context: dict[str, Any] = {}
        index = 0
        while remaining:
            key = f"k{index}"
            require(remaining >= len(key), "decoded target construction failed")
            value_size = min(limits["string_value"], remaining - len(key))
            context[key] = utf8_text(value_size)
            remaining -= len(key) + value_size
            index += 1
        model.project_context(context, {}, limits)
    elif name in {"operation_id", "tokenizer_identity", "continuation_field_name", "operation_timeout"}:
        request = base_request()
        if name == "operation_id":
            request["operation_id"] = utf8_text(observed)
        elif name == "tokenizer_identity":
            request["tokenization"]["tokenizer_identity"] = utf8_text(observed)
        elif name == "continuation_field_name":
            request["chat_options"]["continue_final_message"] = utf8_text(observed)
        else:
            request["operation_timeout_ms"] = observed
        model.validate_operation(request, limits)
    elif name == "template_source":
        model.select_template({"kind":"single", "source":utf8_text(observed)}, limits)
    elif name == "template_member_name":
        member_name = utf8_text(observed)
        model.select_template({"kind":"bundle", "members":[{"name":member_name, "source":""}], "selected":member_name}, limits)
    elif name == "template_members":
        model.select_template({"kind":"bundle", "members":[{"name":str(i), "source":""} for i in range(observed)], "selected":"0"}, limits)
    elif name == "template_sources_total":
        remaining = observed
        members = []
        while remaining:
            size = min(remaining, limits["template_source"])
            members.append({"name":str(len(members)), "source":utf8_text(size)})
            remaining -= size
        model.select_template({"kind":"bundle", "members":members, "selected":"0"}, limits)
    elif name == "template_ast_nodes":
        require(observed >= 3, "AST target too small")
        source = "{{[" + ",".join("0" for _ in range(observed - 3)) + "]}}"
        model.validate_literal_template_graph({"a":source}, limits)
    elif name == "include_inheritance_depth":
        import jinja2
        mapping = {f"t{i}":("x" if i == observed - 1 else "{% include targets[" + str(i) + "] %}")
                   for i in range(observed)}
        environment = model.make_environment(limits, loader=jinja2.DictLoader(mapping))
        model.render_bounded(environment, environment.get_template("t0"),
                             {"targets":[f"t{i + 1}" for i in range(observed - 1)], "index":0}, limits)
    elif name == "loop_iterations":
        first = observed // 2
        render("{% for x in range(first) %}{% endfor %}{% for x in range(second) %}{% endfor %}",
               {"first":first, "second":observed - first}, limits)
    elif name == "range_items":
        render("{{ range(count)|list|length }}", {"count":observed}, limits)
    elif name == "macro_template_recursion":
        render("{% macro r(n) %}{% if n %}{{ r(n-1) }}{% endif %}{% endmacro %}{{ r(count) }}",
               {"count":observed - 1}, limits)
    elif name == "generation_regions":
        render("{% generation %}{% endgeneration %}" * observed, {}, limits)
    elif name == "rendered_utf8":
        chunk = utf8_text(limits["string_value"])
        repetitions, remainder = divmod(observed, len(chunk.encode()))
        render("{{ chunk * repetitions }}{{ suffix }}",
               {"chunk":chunk, "repetitions":repetitions, "suffix":utf8_text(remainder)}, limits)
    elif name == "result_metadata":
        result = result_with_metadata_size(observed, limits)
        Draft202012Validator(read_json("schemas/templarity.render-result.v2.schema.json")).validate(result)
        model.measure_result_metadata(result, limits)
    elif name == "diagnostic_utf8":
        model.bounded_diagnostic(utf8_text(observed), limits)
    else:
        raise Failure(f"no real bound path for {name}")


@contextmanager
def patched(obj: Any, name: str, replacement: Any) -> Iterator[None]:
    original = getattr(obj, name)
    setattr(obj, name, replacement)
    try:
        yield
    finally:
        setattr(obj, name, original)


def mutation_detected(function: Callable[[], None], label: str) -> None:
    try:
        function()
    except Failure:
        return
    raise Failure(f"mutation survived: {label}")


def register_cases(registry: CaseRegistry, limits: dict[str, int], validators: dict[str, Draft202012Validator],
                   manifest: dict[str, Any], contract_identity: str) -> str:
    add = registry.add
    decode = lambda data: model.strict_decode(data, limits)

    add("strict_json", "ordered-object", lambda: require(list(decode(b'{"b":1,"a":1.5}')) == ["b", "a"], "object order lost"), positive=True)
    add("strict_json", "integer-boundaries", lambda: require((decode(b'{"n":-9223372036854775808}')["n"], decode(b'{"n":9223372036854775807}')["n"]) == (-(1 << 63), (1 << 63) - 1), "integer boundaries"), positive=True)
    add("strict_json", "canonical-decimal", lambda: require(decode(b'{"n":1.25}')["n"] == 1.25, "decimal conversion"), positive=True)
    strict_failures = {
        "bom": (b"\xef\xbb\xbf{}", "BomNotPermitted"), "invalid-utf8": (b"\xff", "InvalidUtf8"),
        "embedded-nul": (b'{"x":"\\u0000"}', "EmbeddedNul"), "duplicate-root": (b'{"x":1,"x":2}', "DuplicateMember"),
        "duplicate-nested": (b'{"x":{"y":1,"y":2}}', "DuplicateMember"), "top-level-object": (b"[]", "SchemaViolation"),
        "syntax": (b'{"x":', "JsonSyntax"), "surrogate": (b'{"x":"\\ud800"}', "InvalidUtf8"),
        "integer-underflow": (b'{"x":-9223372036854775809}', "InvalidNumber"), "integer-overflow": (b'{"x":9223372036854775808}', "InvalidNumber"),
        "negative-zero": (b'{"x":-0}', "InvalidNumber"), "leading-zero": (b'{"x":01}', "JsonSyntax"),
        "decimal-trailing-zero": (b'{"x":1.20}', "InvalidNumber"), "decimal-integral": (b'{"x":1.0}', "InvalidNumber"),
        "exponent": (b'{"x":1e1}', "InvalidNumber"), "float-overflow": (b'{"x":' + b"9" * 309 + b'.1}', "InvalidNumber"),
        "float-underflow": (b'{"x":0.' + b"0" * 323 + b'1}', "InvalidNumber"), "nonfinite": (b'{"x":NaN}', "InvalidNumber"),
    }
    for case_id, (data, detail) in strict_failures.items():
        add("strict_json", case_id, lambda data=data, detail=detail: expect_failure(lambda: decode(data), "InvalidRequest", detail))
    add("strict_json", "checked-add-exact", lambda: require(model.checked_add((1 << 64) - 2, 1) == (1 << 64) - 1, "checked exact fit"), positive=True)
    add("strict_json", "checked-add-overflow", lambda: expect_failure(lambda: model.checked_add((1 << 64) - 1, 1), "ResourceLimit", "CheckedOverflow"))

    request = read_json("fixtures/t4.5.2/valid-request.json")
    result = read_json("fixtures/t4.5.2/valid-result.json")
    valid_errors = read_json("fixtures/t4.5.2/valid-errors.json")
    errors = read_json("contracts/t4.5.2/errors.json")["categories"]
    add("schemas", "valid-request", lambda: validators["render-request"].validate(request), positive=True)
    add("schemas", "valid-result", lambda: validators["render-result"].validate(result), positive=True)
    overflow_request = copy.deepcopy(request)
    overflow_request["context"] = {"overflow":1 << 63}
    add("schemas", "context-integer-overflow",
        lambda: expect_schema_failure(validators["render-request"], overflow_request))
    require(len(valid_errors) == len(errors), "valid error fixture/category count mismatch")
    by_category = {item["category"]: item for item in valid_errors}
    require(set(by_category) == set(errors), "valid error fixtures do not cover vocabulary")
    categories = list(errors)
    for index, category in enumerate(categories):
        add("schemas", f"valid-error-{category}", lambda category=category: validators["logical-error"].validate(by_category[category]), positive=True)
        other = categories[(index + 1) % len(categories)]
        invalid = {**by_category[category], "detail": errors[other][0]}
        add("schemas", f"cross-error-{category}", lambda invalid=invalid: expect_schema_failure(validators["logical-error"], invalid))
    add("schemas", "unknown-category", lambda: expect_schema_failure(validators["logical-error"], {**valid_errors[0], "category":"Unknown"}))
    add("schemas", "unknown-detail", lambda: expect_schema_failure(validators["logical-error"], {**valid_errors[0], "detail":"Unknown"}))

    import jinja2
    add("template_loader", "single-empty", lambda: require(model.select_template({"kind":"single", "source":""}, limits) == ("", None, {}), "single selection"), positive=True)
    bundle = {"kind":"bundle", "members":[{"name":"../x", "source":"X"}, {"name":"main", "source":"{% include '../x' %}"}], "selected":"main"}
    add("template_loader", "bundle-selected", lambda: require(model.select_template(bundle, limits)[1] == "main", "bundle selection"), positive=True)
    add("template_loader", "exact-relative-name", lambda: require(model.select_template(bundle, limits)[2]["../x"] == "X", "exact names"), positive=True)
    graph_cases = {
        "include": {"main":"{% include 'lib' %}", "lib":"I"},
        "import": {"main":"{% import 'lib' as x %}{{ x.m() }}", "lib":"{% macro m() %}M{% endmacro %}"},
        "from-import": {"main":"{% from 'lib' import m %}{{ m() }}", "lib":"{% macro m() %}F{% endmacro %}"},
        "inheritance": {"main":"{% extends 'base' %}{% block x %}Y{% endblock %}", "base":"B{% block x %}{% endblock %}"},
    }
    def graph_success(mapping: dict[str, str]) -> None:
        model.validate_literal_template_graph(mapping, limits)
        env = model.make_environment(limits, loader=jinja2.DictLoader(mapping))
        model.render_bounded(env, env.get_template("main"), {}, limits)
    for case_id, mapping in graph_cases.items():
        add("template_loader", case_id, lambda mapping=mapping: graph_success(mapping), positive=case_id == "include")
    def dynamic_import() -> None:
        mapping = {"main":"{% import library as lib %}{{ lib.m() }}",
                   "lib":"{% macro m() %}M{% endmacro %}"}
        model.validate_literal_template_graph(mapping, limits)
        environment = model.make_environment(limits, loader=jinja2.DictLoader(mapping))
        rendered, _spans = model.render_bounded(environment, environment.get_template("main"), {"library":"lib"}, limits)
        require(rendered == "M", "dynamic import changed")
    add("template_loader", "dynamic-import", dynamic_import)
    def dynamic_inheritance() -> None:
        mapping = {"main":"{% extends parent %}{% block x %}C{% endblock %}",
                   "base":"B{% block x %}{% endblock %}"}
        model.validate_literal_template_graph(mapping, limits)
        environment = model.make_environment(limits, loader=jinja2.DictLoader(mapping))
        rendered, _spans = model.render_bounded(environment, environment.get_template("main"), {"parent":"base"}, limits)
        require(rendered == "BC", "dynamic inheritance changed")
    add("template_loader", "dynamic-inheritance", dynamic_inheritance)
    add("template_loader", "dynamic-depth-exact",
        lambda: bound_scenario("include_inheritance_depth", limits["include_inheritance_depth"], limits),
        positive=True)
    add("template_loader", "dynamic-depth-over", lambda: expect_failure(
        lambda: bound_scenario("include_inheritance_depth", limits["include_inheritance_depth"] + 1, limits),
        "ResourceLimit", "IncludeInheritanceDepth"))
    def dynamic_cycle() -> None:
        environment = model.make_environment(limits, loader=jinja2.DictLoader({"a":"{% include target %}"}))
        expect_failure(lambda: model.render_bounded(environment, environment.get_template("a"), {"target":"a"}, limits),
                       "ResourceLimit", "IncludeCycle")
    add("template_loader", "dynamic-cycle", dynamic_cycle)
    add("template_loader", "duplicate-name", lambda: expect_failure(lambda: model.select_template({"kind":"bundle", "members":[{"name":"a","source":""},{"name":"a","source":""}], "selected":"a"}, limits), "TemplateSelection", "DuplicateTemplateName"))
    add("template_loader", "missing-selected", lambda: expect_failure(lambda: model.select_template({"kind":"bundle", "members":[{"name":"a","source":""}], "selected":"b"}, limits), "TemplateSelection", "SelectedMemberMissing"))
    add("template_loader", "missing-include", lambda: expect_failure(lambda: model.validate_literal_template_graph({"a":"{% include 'b' %}"}, limits), "TemplateSelection", "SelectedMemberMissing"))
    add("template_loader", "include-cycle", lambda: expect_failure(lambda: model.validate_literal_template_graph({"a":"{% include 'b' %}", "b":"{% include 'a' %}"}, limits), "ResourceLimit", "IncludeCycle"))
    add("template_loader", "syntax", lambda: expect_failure(lambda: model.validate_literal_template_graph({"a":"{% if %}"}, limits), "TemplateSyntax", "InvalidSyntax"))
    def closed_loader() -> None:
        env = model.make_environment(limits, loader=jinja2.DictLoader({"main":"x"}))
        try:
            env.get_template("/etc/passwd")
        except jinja2.TemplateNotFound:
            return
        raise Failure("closed loader escaped")
    add("template_loader", "closed-loader", closed_loader)

    specification = read_json("contracts/t4.5.2/environment.json")
    environment_spec_identity = "sha256:" + digest(canonical(specification))
    def exact_inventory() -> None:
        env = model.make_environment(limits)
        public_globals = set(env.globals) - set(specification["internal_names"])
        require(public_globals == set(specification["globals"]), "global inventory drift")
        require(set(env.filters) == set(specification["filters"]), "filter inventory drift")
        require(set(env.tests) == set(specification["tests"]), "test inventory drift")
        require(env.policies == specification["policies"], "policy inventory drift")
        extension_names = {"loopcontrols" if name.endswith("LoopControlExtension") else "templarity_generation" for name in env.extensions}
        require(extension_names == set(specification["extensions"]), "extension inventory drift")
    add("environment", "exact-inventory", exact_inventory, positive=True)
    add("environment", "exact-spec-identity", lambda: require(environment_spec_identity == "sha256:" + digest(canonical(read_json("contracts/t4.5.2/environment.json"))), "environment identity did not bind full specification"), positive=True)
    add("environment", "ordinary-undefined", lambda: require(render("{{ missing }}|{{ missing is undefined }}", {}, limits)[0] == "|True", "ordinary Undefined changed"), positive=True)
    add("environment", "undefined-operation", lambda: expect_failure(lambda: render("{{ missing + 1 }}", {}, limits), "UndefinedUse", "UndefinedOperation"))
    add("environment", "standard-lookup-order", lambda: require(render("{{ value.items is callable }}|{{ value['items'] }}", {"value":{"items":"mapped"}}, limits)[0] == "True|mapped", "standard lookup order"), positive=True)
    add("environment", "safe-string", lambda: require(render("{{ value.strip() }}", {"value":" Ab "}, limits)[0] == "Ab", "safe string"), positive=True)
    add("environment", "safe-mapping", lambda: require(render("{{ value.get('x') }}", {"value":{"x":1}}, limits)[0] == "1", "safe mapping"), positive=True)
    add("environment", "safe-array", lambda: require(render("{{ value.count(1) }}", {"value":[1,1]}, limits)[0] == "2", "safe array"), positive=True)
    blocked = {
        "blocked-private": ("{{ value.__class__ }}", {"value":"x"}), "blocked-mutation": ("{{ value.append(2) }}", {"value":[1]}),
        "blocked-integer-attribute": ("{{ value.bit_length() }}", {"value":1}), "blocked-float-attribute": ("{{ value.is_integer() }}", {"value":1.5}),
        "blocked-boolean-attribute": ("{{ value.numerator }}", {"value":True}), "blocked-null-attribute": ("{{ value.__class__ }}", {"value":None}),
    }
    for case_id, (source, values) in blocked.items():
        add("environment", case_id, lambda source=source, values=values: expect_failure(lambda: render(source, values, limits), "UnsupportedEnvironment", "UnsafeAccess"))
    add("environment", "autoescape-off", lambda: require(render("{{ '<b>' }}", {}, limits)[0] == "<b>", "autoescape enabled"), positive=True)
    add("environment", "whitespace", lambda: require(render("A\n{% if true %}\n B\n{% endif %}\n", {}, limits)[0] == "A\n B\n", "whitespace policy"), positive=True)
    add("environment", "loop-controls", lambda: require(render("{% for x in range(5) %}{% if x == 1 %}{% continue %}{% endif %}{% if x == 3 %}{% break %}{% endif %}{{x}}{% endfor %}", {}, limits)[0] == "02", "loop controls"), positive=True)
    add("environment", "value-semantics", lambda: require(render("{% if 0 %}bad{% else %}ok{% endif %}|{{ 1.5 + 2 }}|{{ 2 > 1 }}|{{ [3,1]|sort|join(',') }}", {}, limits)[0] == "ok|3.5|True|1,3", "value semantics"), positive=True)
    add("environment", "tojson-order", lambda: require(render("{{ value|tojson }}", {"value":{"b":"é", "a":"<"}}, limits)[0] == '{"b": "é", "a": "<"}', "tojson policy"), positive=True)
    add("environment", "tojson-nonfinite", lambda: expect_failure(lambda: render("{{ (value * value)|tojson }}", {"value":1e308}, limits), "TemplateEvaluation", "InvalidOperation"))
    add("environment", "raise-exception", lambda: expect_failure(lambda: render("{{ raise_exception('x') }}", {}, limits), "TemplateControlled", "RaisedByTemplate"))
    add("environment", "random-excluded", lambda: expect_failure(lambda: model.preflight_environment(model.make_environment(limits), "{{ [1]|random }}"), "UnsupportedEnvironment", "RandomUnavailable"))
    add("environment", "lipsum-excluded", lambda: expect_failure(lambda: model.preflight_environment(model.make_environment(limits), "{{ lipsum() }}"), "UnsupportedEnvironment", "LipsumUnavailable"))
    add("environment", "time-helper-excluded", lambda: expect_failure(lambda: model.preflight_environment(model.make_environment(limits), "{{ strftime_now('%F') }}"), "UnsupportedEnvironment", "TimeHelperUnavailable"))

    add("projection_continuation", "defaults-accounted", lambda: require(model.project_context({"x":1}, {}, limits) == {"x":1,"messages":[],"tools":None,"documents":None,"add_generation_prompt":False}, "projection defaults"), positive=True)
    add("projection_continuation", "explicit-values-accounted", lambda: require(model.project_context({"messages":[],"tools":[],"documents":{},"bos_token":"<s>"}, {"add_generation_prompt":None}, limits)["add_generation_prompt"] is None, "projection explicit state"), positive=True)
    add("projection_continuation", "reserved-collision", lambda: expect_failure(lambda: model.project_context({"add_generation_prompt":True}, {}, limits), "InvalidRequest", "SemanticViolation"))
    nested = {
        "nested-member-bound": ("object_members", {"messages":[{"a":1,"b":2}]}),
        "nested-total-member-bound": ("object_members_total", {"messages":[{"a":1},{"b":2}]}),
        "nested-array-bound": ("array_items", {"messages":[1,2]}),
        "nested-node-bound": ("json_nodes", {"messages":[{"a":[1]}]}),
        "nested-depth-bound": ("json_depth", {"messages":[{"a":[1]}]}),
    }
    for case_id, (name, context) in nested.items():
        def nested_failure(name: str = name, context: dict[str, Any] = context) -> None:
            trial = dict(limits)
            trial[name] = 1
            expect_failure(lambda: model.project_context(context, {}, trial), "ResourceLimit", model.BOUND_DETAILS[name])
        add("projection_continuation", case_id, nested_failure)
    add("projection_continuation", "continuation-string", lambda: require(model.continuation_selection({"messages":[{"content":"雪  "}]}, {"continue_final_message":True}) == ("content", "雪  "), "string continuation"), positive=True)
    add("projection_continuation", "continuation-empty", lambda: require(model.continuation_selection({"messages":[{"content":""}]}, {"continue_final_message":True}) == ("content", ""), "empty continuation"), positive=True)
    add("projection_continuation", "continuation-named", lambda: require(model.continuation_selection({"messages":[{"draft":"x"}]}, {"continue_final_message":"draft"}) == ("draft", "x"), "named continuation"), positive=True)
    add("projection_continuation", "continuation-structured-last-text", lambda: require(model.continuation_selection({"messages":[{"content":[{"text":"first"},{"image":1},{"text":"last"},{"image":2}]}]}, {"continue_final_message":True}) == ("content", "last"), "structured continuation"), positive=True)
    add("projection_continuation", "continuation-no-text", lambda: expect_failure(lambda: model.continuation_selection({"messages":[{"content":[]}]}, {"continue_final_message":True}), "ContinuationFailure", "StructuredTextMissing"))
    add("projection_continuation", "continuation-prompt-conflict", lambda: expect_failure(lambda: model.continuation_selection({"messages":[{"content":"x"}]}, {"continue_final_message":True,"add_generation_prompt":True}), "ContinuationFailure", "ConflictWithGenerationPrompt"))
    add("projection_continuation", "continuation-tracking-conflict", lambda: expect_failure(lambda: model.continuation_selection({"messages":[{"content":"x"}]}, {"continue_final_message":True,"track_generation":True}), "ContinuationFailure", "ConflictWithGenerationTracking"))
    add("projection_continuation", "continuation-reference", lambda: model.validate_continuation_reference("content", ["{{ messages[-1].content }}"]), positive=True)
    add("projection_continuation", "continuation-finalize", lambda: require(model.finalize_continuation("x CONTINUE_FINAL_MESSAGE_TAG ", "x") == "x ", "continuation finalization"), positive=True)
    add("projection_continuation", "continuation-transformed", lambda: expect_failure(lambda: model.finalize_continuation("transformed", "original"), "ContinuationFailure", "FinalValueNotRendered"))

    add("render", "ascii-output", lambda: require(render("abc", {}, limits)[0] == "abc", "ASCII render"), positive=True)
    add("render", "unicode-output", lambda: require(render("雪😀", {}, limits)[0] == "雪😀", "Unicode render"), positive=True)
    add("render", "generation-unicode-spans", lambda: require(render("前{% generation %}雪😀{% endgeneration %}後", {}, limits) == ("前雪😀後", [(3, 10)]), "UTF-8 spans"), positive=True)
    add("render", "generation-empty", lambda: require(render("{% generation %}{% endgeneration %}", {}, limits) == ("", [(0, 0)]), "empty region"), positive=True)
    add("render", "generation-multiple", lambda: require(render("{% generation %}a{% endgeneration %}{% generation %}b{% endgeneration %}", {}, limits) == ("ab", [(0,1),(1,2)]), "multiple spans"), positive=True)
    add("render", "generation-control-flow", lambda: require(render("{% for x in [0,1,2] %}{% if x != 1 %}{% generation %}{{x}}{% endgeneration %}{% endif %}{% endfor %}", {}, limits) == ("02", [(0,1),(1,2)]), "control-flow spans"), positive=True)
    add("render", "span-invalid-boundary", lambda: expect_failure(lambda: model.validate_spans("雪", [(1,2)]), "InternalInvariant", "InvariantViolation"))
    for case_id, name in (("loop-bound","loop_iterations"),("range-bound","range_items"),("macro-recursion-bound","macro_template_recursion"),("output-bound","rendered_utf8")):
        def render_bound(name: str = name) -> None:
            expect_failure(lambda: bound_scenario(name, limits[name] + 1, limits),
                           "ResourceLimit", model.BOUND_DETAILS[name])
        add("render", case_id, render_bound)
    add("render", "numeric-big-integer", lambda: require(render("{{ 9223372036854775807 + 1 }}", {}, limits)[0] == "9223372036854775808", "standard integer arithmetic"), positive=True)
    add("render", "numeric-infinity", lambda: require(render("{{ 1e308 * 1e308 }}", {}, limits)[0] == "inf", "standard infinity result"), positive=True)
    add("render", "numeric-negative-zero", lambda: require(render("{{ value * 0.0 }}", {"value":-1.0}, limits)[0] == "-0.0", "standard negative zero result"), positive=True)
    add("render", "explicit-date-data", lambda: require(render("{{ explicit_date }}", {"explicit_date":"2026-08-14"}, limits)[0] == "2026-08-14", "ordinary date data"), positive=True)

    policy_success = {
        "native-only-native": ("NativeOnly", True, False, "Native"), "allow-native": ("AllowPython", True, True, "Native"),
        "allow-fallback": ("AllowPython", False, True, "PythonFallback"), "compare-ready": ("CompareWithPython", True, True, "ComparedNativeAndPython"),
    }
    for case_id, (policy, native, fallback, expected) in policy_success.items():
        add("policy_deadline", case_id, lambda policy=policy, native=native, fallback=fallback, expected=expected: require(model.resolve_backend(policy, native_eligible=native, fallback_available=fallback) == expected, "backend resolution"), positive=case_id == "native-only-native")
    policy_fail = {
        "native-only-ineligible": ("NativeOnly", False, True, "FallbackDisabled", "DisabledByPolicy"),
        "allow-unavailable": ("AllowPython", False, False, "FallbackUnavailable", "QualifiedFallbackUnavailable"),
        "compare-native-ineligible": ("CompareWithPython", False, True, "NativeIneligible", "ExactTemplateNotEligible"),
        "compare-fallback-unavailable": ("CompareWithPython", True, False, "FallbackUnavailable", "QualifiedFallbackUnavailable"),
    }
    for case_id, (policy, native, fallback, category, detail) in policy_fail.items():
        add("policy_deadline", case_id, lambda policy=policy, native=native, fallback=fallback, category=category, detail=detail: expect_failure(lambda: model.resolve_backend(policy, native_eligible=native, fallback_available=fallback), category, detail))
    def no_retry(plan: list[str], failed: str) -> None:
        calls: list[str] = []
        error = model.LogicalFailure("TemplateEvaluation", "InvalidOperation")
        expect_failure(lambda: model.execute_plan(plan, {failed:error}, calls), "TemplateEvaluation", "InvalidOperation")
        require(calls == [failed], "backend failure was retried")
    add("policy_deadline", "no-retry-native-failure", lambda: no_retry(["Native"], "Native"))
    add("policy_deadline", "no-retry-fallback-failure", lambda: no_retry(["PythonFallback"], "PythonFallback"))
    def compare_after_left_failure() -> None:
        calls: list[str] = []
        left = model.LogicalFailure("TemplateEvaluation", "InvalidOperation")
        expect_failure(lambda: model.execute_plan(
            ["Native", "PythonFallback"], {"Native":left, "PythonFallback":{}}, calls),
            "ComparisonMismatch", "SuccessErrorMismatch")
        require(calls == ["Native", "PythonFallback"], "comparison did not execute both sides")
    add("policy_deadline", "compare-runs-both-after-left-failure", compare_after_left_failure)
    def compare_equal_failures() -> None:
        calls: list[str] = []
        failure = model.LogicalFailure("TemplateEvaluation", "InvalidOperation")
        expect_failure(lambda: model.execute_plan(
            ["Native", "PythonFallback"], {"Native":failure, "PythonFallback":failure}, calls),
            "TemplateEvaluation", "InvalidOperation")
        require(calls == ["Native", "PythonFallback"], "equal-failure comparison skipped one side")
    add("policy_deadline", "compare-equal-failures", compare_equal_failures)
    add("policy_deadline", "deadline-already-expired", lambda: expect_failure(lambda: model.deadline_outcome(0,0), "DeadlineExpired", "AlreadyExpired"))
    add("policy_deadline", "deadline-exact-boundary", lambda: expect_failure(lambda: model.deadline_outcome(10,10), "DeadlineExpired", "ExactBoundary"))
    add("policy_deadline", "deadline-during-operation", lambda: expect_failure(lambda: model.deadline_outcome(10,11), "DeadlineExpired", "ExpiredDuringOperation"))
    def deadline_pipeline_request() -> tuple[dict[str, Any], bytes]:
        pipeline_request = base_request()
        pipeline_request["operation_timeout_ms"] = 6
        return pipeline_request, b'{"messages":[{"role":"user","content":"hello"}]}'
    def non_reset_pipeline() -> None:
        pipeline_request, context = deadline_pipeline_request()
        costs = {"validation":1, "selection":1, "environment":1, "backend":1, "render":1, "result":2}
        expect_failure(lambda: model.execute_operation_model(
            pipeline_request, context, limits, costs, native_eligible=False, fallback_available=True),
            "DeadlineExpired", "ExpiredDuringOperation")
    add("policy_deadline", "deadline-non-reset-pipeline", non_reset_pipeline)
    def deadline_over_phase_failure() -> None:
        pipeline_request, context = deadline_pipeline_request()
        pipeline_request["template"] = {}
        costs = {"validation":4, "selection":3}
        expect_failure(lambda: model.execute_operation_model(
            pipeline_request, context, limits, costs, native_eligible=False, fallback_available=True),
            "DeadlineExpired", "ExpiredDuringOperation")
    add("policy_deadline", "deadline-wins-over-phase-failure", deadline_over_phase_failure)
    add("policy_deadline", "cancelled", lambda: expect_failure(lambda: model.deadline_outcome(10,1,cancelled=True), "Cancelled", "HostCancellation"))

    def prefix_failure(mutator: Callable[[dict[str, Any], dict[str, int]], bytes], category: str, detail: str, *, cancelled: bool = False) -> None:
        req = base_request(); trial = dict(limits)
        context_bytes = mutator(req, trial)
        expect_failure(lambda: model.operation_prefix(req, context_bytes, trial, native_eligible=False, fallback_available=False, cancelled=cancelled), category, detail)
    add("precedence", "cancel-before-expired", lambda: prefix_failure(lambda req, _lim: (req.__setitem__("operation_timeout_ms",0) or b"\xff"), "Cancelled", "HostCancellation", cancelled=True))
    add("precedence", "raw-before-utf8", lambda: prefix_failure(lambda _req, lim: (lim.__setitem__("raw_context_json",0) or b"\xff"), "ResourceLimit", "RawContextJson"))
    add("precedence", "utf8-before-json", lambda: prefix_failure(lambda _req, _lim: b"\xff", "InvalidRequest", "InvalidUtf8"))
    add("precedence", "json-before-operation-validation", lambda: prefix_failure(lambda req, _lim: (req.__setitem__("operation_id","") or b'{'), "InvalidRequest", "JsonSyntax"))
    add("precedence", "operation-before-selection", lambda: prefix_failure(lambda req, _lim: (req.__setitem__("operation_id","") or req.__setitem__("template",{}) or b'{}'), "InvalidRequest", "SemanticViolation"))
    add("precedence", "selection-before-syntax", lambda: prefix_failure(lambda req, _lim: (req.__setitem__("template", {"kind":"bundle","members":[{"name":"a","source":"{% if %}"},{"name":"a","source":""}],"selected":"a"}) or b'{}'), "TemplateSelection", "DuplicateTemplateName"))
    add("precedence", "syntax-before-static-environment", lambda: prefix_failure(lambda req, _lim: (req.__setitem__("template", {"kind":"single","source":"{{ lipsum("}) or b'{}'), "TemplateSyntax", "InvalidSyntax"))
    add("precedence", "static-environment-before-backend", lambda: prefix_failure(lambda req, _lim: (req.__setitem__("template", {"kind":"single","source":"{{ strftime_now('%F') }}"}) or b'{}'), "UnsupportedEnvironment", "TimeHelperUnavailable"))
    add("precedence", "deadline-before-context", lambda: prefix_failure(lambda req, _lim: (req.__setitem__("operation_timeout_ms",0) or b"\xff"), "DeadlineExpired", "AlreadyExpired"))

    for name in limits:
        def exact(name: str = name) -> None:
            bound_scenario(name, limits[name], limits)
        def over(name: str = name) -> None:
            expect_failure(lambda: bound_scenario(name, limits[name] + 1, limits),
                           "ResourceLimit", model.BOUND_DETAILS[name])
        add("bounds", f"{name}-exact", exact, positive=True)
        add("bounds", f"{name}-over", over)

    add("correlation", "valid", lambda: model.correlate(request, result, limits), positive=True)
    correlation_fields = {
        "operation-id": ("operation_id", "bad"), "selection": ("template_selection", {"kind":"bundle","name":"bad"}),
        "source-identity": ("selected_source_identity", "sha256:" + "0" * 64), "backend-policy": ("backend", "ComparedNativeAndPython"),
    }
    for case_id, (field, value) in correlation_fields.items():
        mutated = copy.deepcopy(result); mutated[field] = value
        add("correlation", case_id, lambda mutated=mutated: expect_failure(lambda: model.correlate(request, mutated, limits), "InternalInvariant", "InvariantViolation"))
    mutated = copy.deepcopy(result); mutated["generation_spans"] = [{"start_byte":1,"end_byte":2}]
    add("correlation", "span-boundary", lambda: expect_failure(lambda: model.correlate(request, mutated, limits), "InternalInvariant", "InvariantViolation"))
    token_mutations = {"tokenizer-identity": ("tokenizer_identity", "urn:templarity:tokenizer:sha256:" + "0" * 64), "add-special-tokens": ("add_special_tokens", True), "rendered-identity": ("rendered_identity", "sha256:" + "0" * 64)}
    for case_id, (field, value) in token_mutations.items():
        mutated = copy.deepcopy(result); mutated["tokenization"][field] = value
        add("correlation", case_id, lambda mutated=mutated: expect_failure(lambda: model.correlate(request, mutated, limits), "InternalInvariant", "InvariantViolation"))
    add("correlation", "comparison-success", lambda: model.compare_observations(result, copy.deepcopy(result)), positive=True)
    left_error = {"error":{"category":"InvalidRequest","detail":"JsonSyntax","diagnostic":"a"}}
    right_error = {"error":{"category":"InvalidRequest","detail":"JsonSyntax","diagnostic":"b"}}
    add("correlation", "comparison-error", lambda: model.compare_observations(left_error, right_error), positive=True)
    add("correlation", "comparison-error-mismatch", lambda: expect_failure(lambda: model.compare_observations(left_error, {"error":{"category":"InvalidRequest","detail":"InvalidNumber"}}), "ComparisonMismatch", "ErrorMismatch"))
    add("correlation", "comparison-success-error", lambda: expect_failure(lambda: model.compare_observations(result, left_error), "ComparisonMismatch", "SuccessErrorMismatch"))

    add("evidence", "aggregate-identity", lambda: require(verify_manifest()[1] == contract_identity, "contract identity unstable"), positive=True)
    add("evidence", "retained-root", lambda: verify_t451(), positive=True)
    add("evidence", "retained-nested", lambda: require("fixtures/t1.2/oracles/mistral-7b-instruct-v0.1.json" in verify_artifact_list(read_json("fixtures/t1.2/fixture-manifest.json"), {}), "nested evidence missing"), positive=True)
    first = manifest["artifacts"][0]["path"]
    add("evidence", "new-artifact-mutation", lambda: mutation_detected(lambda: verify_manifest({first:(ROOT / first).read_bytes() + b" "}), "new artifact"))
    retained = manifest["retained_roots"][0]["path"]
    add("evidence", "retained-root-mutation", lambda: mutation_detected(lambda: verify_manifest({retained:(ROOT / retained).read_bytes() + b" "}), "retained root"))
    nested_path = "fixtures/t1.2/oracles/mistral-7b-instruct-v0.1.json"
    add("evidence", "retained-nested-mutation", lambda: mutation_detected(lambda: verify_t451({nested_path:(ROOT / nested_path).read_bytes() + b" "}), "retained nested"))
    def planning_excluded() -> None:
        paths = {item["path"] for item in manifest["artifacts"]}
        require("doc/ABI_V0_2_DIRECTION.md" not in paths, "planning document authenticated")
        changed = (ROOT / "doc/ABI_V0_2_DIRECTION.md").read_bytes() + b"\nplanning edit\n"
        require(verify_manifest({"doc/ABI_V0_2_DIRECTION.md":changed})[1] == contract_identity, "planning edit invalidated qualification")
    add("evidence", "planning-document-excluded", planning_excluded, positive=True)

    inventory = read_json("fixtures/t4.5.2/cases.json")
    declared = {f"{category}/{case_id}" for category, ids in inventory["categories"].items() for case_id in ids}
    add("mutations", "inventory-missing", lambda: mutation_detected(lambda: require(declared - {next(iter(declared))} == set(registry.functions), "missing declaration survived"), "inventory missing"))
    add("mutations", "inventory-unexpected", lambda: mutation_detected(lambda: require(declared | {"x/y"} == set(registry.functions), "unexpected declaration survived"), "inventory unexpected"))
    add("mutations", "inventory-duplicate", lambda: mutation_detected(lambda: require(len(list(declared) + [next(iter(declared))]) == len(set(list(declared) + [next(iter(declared))])), "duplicate declaration survived"), "inventory duplicate"))
    def validation_mutation() -> None:
        with patched(model, "strict_decode", lambda _data, _limits: []):
            mutation_detected(lambda: require(type(model.strict_decode(b"[]", limits)) is dict, "top-level validation removed"), "validation removal")
    add("mutations", "validation-removal", validation_mutation)
    def bound_mutation() -> None:
        with patched(model, "enforce_bound", lambda _name, _observed, _limits: None):
            mutation_detected(lambda: expect_failure(
                lambda: bound_scenario("string_value", limits["string_value"] + 1, limits),
                "ResourceLimit", "StringValue"), "bound removal")
    add("mutations", "bound-removal", bound_mutation)
    def deadline_mutation() -> None:
        def resetting_advance(deadline: Any, duration_ms: int) -> None:
            model.deadline_outcome(deadline.timeout_ms, duration_ms)
            deadline.elapsed_ms = duration_ms
        with patched(model.OperationDeadline, "advance", resetting_advance):
            mutation_detected(lambda: non_reset_pipeline(), "deadline reset")
    add("mutations", "deadline-removal", deadline_mutation)
    def correlation_mutation() -> None:
        with patched(model, "correlate", lambda *_args, **_kwargs: None):
            bad = copy.deepcopy(result); bad["operation_id"] = "bad"
            mutation_detected(lambda: expect_failure(lambda: model.correlate(request, bad, limits), "InternalInvariant", "InvariantViolation"), "correlation removal")
    add("mutations", "correlation-removal", correlation_mutation)
    def precedence_mutation() -> None:
        with patched(model, "operation_prefix", lambda *_args, **_kwargs: "Native"):
            mutation_detected(lambda: expect_failure(lambda: model.operation_prefix(base_request(), b"\xff", limits, native_eligible=True, fallback_available=False), "InvalidRequest", "InvalidUtf8"), "precedence removal")
    add("mutations", "precedence-removal", precedence_mutation)
    return environment_spec_identity


def build_report(mode: str) -> tuple[dict[str, Any], str]:
    SEEN_LOGICAL_CATEGORIES.clear()
    manifest, contract_identity = verify_manifest()
    limits = load_limits()
    validators = schema_validators()
    qualification_environment_identity = exact_qualification_environment()
    registry = CaseRegistry()
    environment_spec_identity = register_cases(registry, limits, validators, manifest, contract_identity)
    inventory = read_json("fixtures/t4.5.2/cases.json")
    counts = registry.run(inventory, mode)
    errors = read_json("contracts/t4.5.2/errors.json")["categories"]
    if mode == "full":
        require(set(errors) <= SEEN_LOGICAL_CATEGORIES, "not every logical error category was executed")
    executed_identity = "sha256:" + digest(canonical(registry.executed))
    observation = {
        "schema":"templarity.t4.5.2-qualification-report.v2", "mode":mode, "result":"pass",
        "case_count":len(registry.executed), "category_counts":counts,
        "executed_case_identity":executed_identity, "bound_count":len(limits),
        "error_category_count":len(errors), "generation_span_unit":"half-open UTF-8 bytes",
        "time_helper":"excluded with static TimeHelperUnavailable",
        "nondeterministic_helpers":"random and lipsum excluded",
        "environment_spec_identity":environment_spec_identity,
        "qualification_environment_identity":qualification_environment_identity,
        "retained_t4_5_1_authenticated":True,
    }
    observation["observation_identity"] = "sha256:" + digest(canonical(observation))
    return observation, contract_identity


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--mode", choices=("full", "reproducibility"), default="full")
    parser.add_argument("--print-report", action="store_true")
    args = parser.parse_args()
    try:
        report, contract_identity = build_report(args.mode)
        expected = read_json("qualification/t4.5.2/expected-report.json")
        require(expected.get("schema") == "templarity.t4.5.2-expected-reports.v2", "wrong expected report schema")
        require(report == expected.get("reports", {}).get(args.mode), "qualification report differs from authenticated expectation")
        output = {**report, "contract_identity":contract_identity}
        if args.print_report:
            sys.stdout.buffer.write(canonical(output))
        else:
            print(f"T4.5.2 {args.mode} qualification passed: {report['case_count']} executed cases; {contract_identity}")
        return 0
    except (Failure, model.LogicalFailure, OSError, ValueError) as error:
        print(f"T4.5.2 qualification failed: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
