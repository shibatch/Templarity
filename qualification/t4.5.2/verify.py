#!/usr/bin/env python3
"""Deterministic qualification for the ABI v0.2 logical contract."""

from __future__ import annotations

import argparse
import ast
import copy
import hashlib
import importlib.metadata
import json
import math
import os
from pathlib import Path
import subprocess
import sys
from typing import Any, Callable

from jsonschema import Draft202012Validator


ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools/t4_5_2"))
import contract_model as model  # noqa: E402

MANIFEST = ROOT / "contracts/t4.5.2/contract-manifest.json"
EXPECTED = ROOT / "qualification/t4.5.2/expected-report.json"
INVENTORY = ROOT / "fixtures/t4.5.2/cases.json"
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
        return json.loads(
            text,
            object_pairs_hook=pairs,
            parse_constant=lambda _token: (_ for _ in ()).throw(Failure("non-finite JSON artifact number")),
        )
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


def verify_artifact_list(
    manifest: dict[str, Any], overrides: dict[str, bytes], *, ordered: bool = False
) -> set[str]:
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
    require("tools/t4_5_1/candidate.py" in paths and "fixtures/t4.5.1/cases.json" in paths, "incomplete T4.5.1 evidence")
    roots = manifest.get("retained_roots")
    require(type(roots) is list and [item.get("name") for item in roots] == ["reference-profile", "t1.2-qualification-evidence"], "wrong T4.5.1 retained roots")
    for item in roots:
        data = artifact_bytes(item["path"], replacements)
        require(len(data) == item["bytes"] and digest(data) == item["sha256"], f"retained root mismatch: {item['name']}")

    profile = strict_json(artifact_bytes(roots[0]["path"], replacements))
    declared = profile["evidence"]["qualification_evidence_manifest"]
    profile_manifest_path = "qualification/hf-transformers-b3a36037-cpython314-jinja316-v1/evidence-manifest.json"
    profile_manifest_data = artifact_bytes(profile_manifest_path, replacements)
    require(len(profile_manifest_data) == declared["bytes"] and digest(profile_manifest_data) == declared["sha256"], "profile evidence correlation mismatch")
    verify_artifact_list(strict_json(profile_manifest_data), replacements)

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
        "doc/ABI_V0_2_LOGICAL_CONTRACT.md",
        "schemas/templarity.render-request.v2.schema.json",
        "schemas/templarity.render-result.v2.schema.json",
        "schemas/templarity.logical-error.v2.schema.json",
        "fixtures/t4.5.2/cases.json",
        "qualification/t4.5.2/expected-report.json",
        "qualification/t4.5.2/verify.py",
    }
    require(required <= paths, "manifest omits a required artifact class")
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


def limits() -> dict[str, int]:
    data = read_json("contracts/t4.5.2/bounds.json")
    result = {item["name"]: item["maximum"] for item in data["limits"]}
    require(len(result) == len(data["limits"]), "duplicate bound name")
    model.set_limits(result)
    return result


def expect_failure(function: Callable[[], Any], category: str, detail: str) -> None:
    try:
        function()
    except model.LogicalFailure as error:
        SEEN_LOGICAL_CATEGORIES.add(error.category)
        require((error.category, error.detail) == (category, detail), f"wrong failure: {error}")
    else:
        raise Failure(f"expected {category}/{detail}")


def qualify_strict_json(bound: dict[str, int]) -> None:
    decode = lambda value: model.strict_decode(value, bound)
    require(list(decode(b'{"b":1,"a":1.5}')) == ["b", "a"], "object order lost")
    require(decode(b'{"n":-9223372036854775808}')["n"] == -(1 << 63), "integer minimum")
    require(decode(b'{"n":9223372036854775807}')["n"] == (1 << 63) - 1, "integer maximum")
    require(decode(b'{"n":1.25}')["n"] == 1.25, "decimal conversion")
    failures = [
        (b"\xef\xbb\xbf{}", "BomNotPermitted"), (b'{"x":1,"x":2}', "DuplicateMember"),
        (b'{"x":{"y":1,"y":2}}', "DuplicateMember"), (b'{"x":"\\ud800"}', "InvalidUtf8"),
        (b'{"x":"\\u0000"}', "EmbeddedNul"), (b'{"x":-0}', "InvalidNumber"),
        (b'{"x":1.0}', "InvalidNumber"), (b'{"x":1.20}', "InvalidNumber"),
        (b'{"x":1e1}', "InvalidNumber"), (b'{"x":1e309}', "InvalidNumber"),
        (b'{"x":0.' + b"0" * 323 + b'1}', "InvalidNumber"),
        (b'{"x":9223372036854775808}', "InvalidNumber"), (b'{"x":NaN}', "InvalidNumber"),
    ]
    for data, detail in failures:
        expect_failure(lambda data=data: decode(data), "InvalidRequest", detail)
    expect_failure(lambda: decode(b"\xff"), "InvalidRequest", "InvalidUtf8")
    expect_failure(lambda: decode(b"[]"), "InvalidRequest", "SchemaViolation")
    expect_failure(lambda: decode(b'{"x":'), "InvalidRequest", "JsonSyntax")
    require(model.checked_add((1 << 64) - 2, 1) == (1 << 64) - 1, "checked exact fit")
    expect_failure(lambda: model.checked_add((1 << 64) - 1, 1), "ResourceLimit", "CheckedOverflow")
    expect_failure(lambda: model.validate_numeric_result(math.inf), "TemplateEvaluation", "NonFiniteResult")
    expect_failure(lambda: model.validate_numeric_result(-0.0), "TemplateEvaluation", "InvalidOperation")
    expect_failure(lambda: model.validate_numeric_result(1 << 63), "TemplateEvaluation", "InvalidOperation")


def qualify_schema() -> None:
    schemas = {}
    for name in ("render-request", "render-result", "logical-error"):
        relative = f"schemas/templarity.{name}.v2.schema.json"
        schema = read_json(relative)
        Draft202012Validator.check_schema(schema)
        schemas[name] = schema
    Draft202012Validator(schemas["render-request"]).validate(read_json("fixtures/t4.5.2/valid-request.json"))
    Draft202012Validator(schemas["render-result"]).validate(read_json("fixtures/t4.5.2/valid-result.json"))
    Draft202012Validator(schemas["logical-error"]).validate(read_json("fixtures/t4.5.2/valid-error.json"))


def qualify_exact_environment() -> str:
    observed = read_json("qualification/t4.5.2/environment.json")
    identity = observed.pop("environment_identity")
    require(identity == "sha256:" + digest(canonical(observed)), "qualification environment identity mismatch")
    require(observed["python_implementation"] == sys.implementation.name, "qualification Python implementation mismatch")
    require(observed["python_version"] == ".".join(map(str, sys.version_info[:3])), "qualification Python version mismatch")
    for name, version in observed["dependencies"].items():
        require(importlib.metadata.version(name) == version, f"qualification dependency mismatch: {name}")
    return identity


def qualify_template(bound: dict[str, int]) -> None:
    source, selected, mapping = model.select_template({"kind":"single","source":""}, bound)
    require((source, selected, mapping) == ("", None, {}), "single selection")
    bundle = {"kind":"bundle","members":[{"name":"../x","source":"X"},{"name":"main","source":"{% include '../x' %}"}],"selected":"main"}
    source, selected, mapping = model.select_template(bundle, bound)
    require(selected == "main" and mapping["../x"] == "X", "exact closed names")
    expect_failure(lambda: model.select_template({"kind":"bundle","members":[{"name":"a","source":""},{"name":"a","source":""}],"selected":"a"}, bound), "TemplateSelection", "DuplicateTemplateName")
    expect_failure(lambda: model.select_template({"kind":"bundle","members":[{"name":"a","source":""}],"selected":"b"}, bound), "TemplateSelection", "SelectedMemberMissing")
    import jinja2
    environment = model.make_environment(loader=jinja2.DictLoader(mapping))
    require(environment.get_template("main").render() == "X", "closed include failed")
    for text in ("{% import 'lib' as x %}{{ x.m() }}", "{% from 'lib' import m %}{{ m() }}", "{% extends 'base' %}{% block x %}Y{% endblock %}"):
        members = {"main":text,"lib":"{% macro m() %}M{% endmacro %}","base":"B{% block x %}{% endblock %}"}
        environment = model.make_environment(loader=jinja2.DictLoader(members))
        model.validate_literal_template_graph(members, bound)
        environment.get_template("main").render()
    expect_failure(lambda: model.validate_literal_template_graph({"a":"{% include 'b' %}","b":"{% include 'a' %}"}, bound), "ResourceLimit", "IncludeCycle")
    expect_failure(lambda: model.validate_literal_template_graph({"a":"{% include 'missing' %}"}, bound), "TemplateSelection", "SelectedMemberMissing")
    expect_failure(lambda: model.validate_literal_template_graph({"a":"{% if %}"}, bound), "TemplateSyntax", "InvalidSyntax")
    try:
        environment.get_template("/etc/passwd")
    except jinja2.TemplateNotFound:
        pass
    else:
        raise Failure("closed loader escaped")


def qualify_environment() -> str:
    specification = read_json("contracts/t4.5.2/environment.json")
    environment = model.make_environment("2026-08-14T12:34:56Z")
    require(type(environment).__mro__[1].__name__ == "ImmutableSandboxedEnvironment", "wrong sandbox")
    require(sorted(environment.globals) == sorted(specification["globals"]), "global inventory drift")
    require(sorted(environment.filters) == sorted(specification["filters"]), "filter inventory drift")
    require(sorted(environment.tests) == sorted(specification["tests"]), "test inventory drift")
    require("random" not in environment.filters and "lipsum" not in environment.globals, "nondeterminism exposed")
    expect_failure(lambda: model.preflight_environment("{{ [1]|random }}"), "UnsupportedEnvironment", "RandomUnavailable")
    expect_failure(lambda: model.preflight_environment("{{ lipsum() }}"), "UnsupportedEnvironment", "LipsumUnavailable")
    expect_failure(lambda: model.preflight_environment("{{ 1|not_a_filter }}"), "UnsupportedEnvironment", "UnsupportedFilter")
    expect_failure(lambda: model.render_public(environment, "{{ missing + 1 }}", {}), "UndefinedUse", "UndefinedOperation")
    require(environment.from_string("{{ missing }}|{{ missing is undefined }}").render() == "|True", "ordinary Undefined changed")
    require(environment.from_string("{{ {'x': 2}.x }}|{{ ' Ab '.strip() }}|{{ {'x':1}.get('x') }}").render() == "2|Ab|1", "safe lookup changed")
    require(environment.from_string("{{ '<b>' }}").render() == "<b>", "autoescape enabled")
    require(environment.from_string("A\n{% if true %}\n B\n{% endif %}\n").render() == "A\n B\n", "whitespace policy changed")
    require(environment.from_string("{% for x in range(5) %}{% if x == 1 %}{% continue %}{% endif %}{% if x == 3 %}{% break %}{% endif %}{{x}}{% endfor %}").render() == "02", "loop controls changed")
    require(environment.from_string("{% if 0 %}bad{% else %}ok{% endif %}|{{ 1.5 + 2 }}|{{ 2 > 1 }}|{{ [3,1]|sort|join(',') }}|{{ 3 is odd }}").render() == "ok|3.5|True|1,3|True", "value semantics changed")
    require(environment.from_string("{{ {'b':'é','a':'<'}|tojson }}").render() == '{"b": "é", "a": "<"}', "tojson contract changed")
    require(environment.from_string("{{ strftime_now('%F %T') }}").render() == "2026-08-14 12:34:56", "time helper changed")
    try:
        environment.from_string("{{ [1].append(2) }}").render()
    except Exception:
        pass
    else:
        raise Failure("mutable method was callable")
    expect_failure(lambda: environment.from_string("{{ raise_exception('x') }}").render(), "TemplateControlled", "RaisedByTemplate")
    return "sha256:" + digest(canonical({"globals":specification["globals"],"filters":specification["filters"],"tests":specification["tests"],"options":specification["options"]}))


def qualify_chat_and_spans() -> None:
    base = {"context":{"x":1},"chat":{}}
    projected = model.project_chat(base)
    require(projected == {"x":1,"messages":[],"tools":None,"documents":None,"add_generation_prompt":False}, "absent wrapper state")
    rich = {"context":{},"chat":{"messages":[],"tools":[],"documents":None,"special_tokens":{"bos_token":"<s>"},"add_generation_prompt":None}}
    require(model.project_chat(rich)["bos_token"] == "<s>" and model.project_chat(rich)["add_generation_prompt"] is None, "wrapper presence")
    expect_failure(lambda: model.project_chat({"context":{"messages":1},"chat":{}}), "InvalidRequest", "SemanticViolation")
    expect_failure(lambda: model.project_chat({"context":{},"chat":{"special_tokens":{"messages":"x"}}}), "InvalidRequest", "SemanticViolation")
    request = {"chat":{"messages":[{"role":"assistant","content":[{"text":"first"},{"image":1},{"text":"last  "},{"image":2}]}],"continue_final_message":True}}
    require(model.continuation_selection(request) == ("content", "last  "), "structured continuation selection")
    for value in ("", "雪  "):
        require(model.continuation_selection({"chat":{"messages":[{"content":value}],"continue_final_message":True}}) == ("content", value), "string continuation")
    require(model.continuation_selection({"chat":{"messages":[{"draft":"x"}],"continue_final_message":"draft"}}) == ("draft", "x"), "named continuation")
    expect_failure(lambda: model.continuation_selection({"chat":{"messages":[{"content":[]}],"continue_final_message":True}}), "ContinuationFailure", "StructuredTextMissing")
    expect_failure(lambda: model.continuation_selection({"chat":{"messages":[{"content":"x"}],"continue_final_message":True,"add_generation_prompt":True}}), "ContinuationFailure", "ConflictWithGenerationPrompt")
    model.validate_continuation_reference("content", ["{{ messages[-1].content }}"])
    expect_failure(lambda: model.validate_continuation_reference("draft", ["{{ messages[-1].content }}"]), "ContinuationFailure", "SelectedFieldNotReferenced")
    marker = "CONTINUE_FINAL_MESSAGE_TAG "
    require(model.finalize_continuation("x " + marker, "x") == "x ", "ordinary continuation finalization")
    require(model.finalize_continuation("x " + marker + "x " + marker, "x") == "x " + marker + "x ", "marker residue changed")
    expect_failure(lambda: model.finalize_continuation("transformed", "original"), "ContinuationFailure", "FinalValueNotRendered")
    environment = model.make_environment()
    rendered, spans = model.render_with_spans(environment.from_string("前{% generation %}雪😀{% endgeneration %}後{% generation %}{% endgeneration %}"), {})
    require(rendered == "前雪😀後" and spans == [(3, 10), (13, 13)], "UTF-8 generation spans")
    model.validate_spans(rendered, spans)
    expect_failure(lambda: model.validate_spans("雪", [(1, 2)]), "InternalInvariant", "InvariantViolation")
    rendered, spans = model.render_with_spans(environment.from_string("{% for x in [0,1,2] %}{% if x != 1 %}{% generation %}{{x}}{% endgeneration %}{% endif %}{% endfor %}"), {})
    require((rendered, spans) == ("02", [(0, 1), (1, 2)]), "control-flow generation spans")


def qualify_time_policy_correlation(bound: dict[str, int]) -> None:
    instant = model.parse_time_authority("2024-02-29T23:59:58Z")
    require(model.format_time(instant, "%F %T %%") == "2024-02-29 23:59:58 %", "time formatting")
    expect_failure(lambda: model.parse_time_authority(None), "UnsupportedEnvironment", "TimeAuthorityRequired")
    expect_failure(lambda: model.parse_time_authority("2023-02-29T00:00:00Z"), "UnsupportedEnvironment", "InvalidTimeAuthority")
    expect_failure(lambda: model.format_time(instant, "%c"), "UnsupportedEnvironment", "TimeFormatUnsupported")
    require(model.resolve_backend("NativeOnly", native_eligible=True, fallback_available=False) == "Native", "native-only")
    require(model.resolve_backend("AllowPython", native_eligible=False, fallback_available=True) == "PythonFallback", "fallback")
    require(model.resolve_backend("CompareWithPython", native_eligible=True, fallback_available=True) == "ComparedNativeAndPython", "comparison")
    expect_failure(lambda: model.resolve_backend("NativeOnly", native_eligible=False, fallback_available=True), "FallbackDisabled", "DisabledByPolicy")
    expect_failure(lambda: model.resolve_backend("AllowPython", native_eligible=False, fallback_available=False), "FallbackUnavailable", "QualifiedFallbackUnavailable")
    expect_failure(lambda: model.resolve_backend("CompareWithPython", native_eligible=False, fallback_available=True), "NativeIneligible", "ExactTemplateNotEligible")
    model.deadline_outcome(10, 9)
    expect_failure(lambda: model.deadline_outcome(0, 0), "DeadlineExpired", "AlreadyExpired")
    expect_failure(lambda: model.deadline_outcome(10, 10), "DeadlineExpired", "ExactBoundary")
    expect_failure(lambda: model.deadline_outcome(10, 11), "DeadlineExpired", "ExpiredDuringOperation")
    expect_failure(lambda: model.deadline_outcome(10, 1, cancelled=True), "Cancelled", "HostCancellation")
    request = read_json("fixtures/t4.5.2/valid-request.json")
    result = read_json("fixtures/t4.5.2/valid-result.json")
    model.correlate(request, result)
    for field in ("operation_id", "selected_source_identity", "template_selection", "tokenization"):
        mutated = copy.deepcopy(result)
        mutated[field] = "bad" if field != "tokenization" else {**mutated[field], "rendered_identity":"sha256:" + "0" * 64}
        expect_failure(lambda mutated=mutated: model.correlate(request, mutated), "InternalInvariant", "InvariantViolation")
    model.compare_observations(result, copy.deepcopy(result))
    mismatch = copy.deepcopy(result); mismatch["rendered_utf8"] = "other"
    expect_failure(lambda: model.compare_observations(result, mismatch), "ComparisonMismatch", "SuccessMismatch")
    left = {"error":{"category":"InvalidRequest","detail":"JsonSyntax","diagnostic":"a"}}
    right = {"error":{"category":"InvalidRequest","detail":"JsonSyntax","diagnostic":"b"}}
    model.compare_observations(left, right)


def qualify_bounds(bound: dict[str, int], bound_ids: list[str]) -> None:
    require(set(bound_ids) == set(bound), "bound inventory mismatch")
    for name in bound_ids:
        maximum = bound[name]
        require(maximum > 0, f"non-positive bound: {name}")
        model.enforce_bound(name, maximum, bound)
        detail = model.BOUND_DETAILS[name]
        expect_failure(lambda name=name, maximum=maximum: model.enforce_bound(name, maximum + 1, bound), "ResourceLimit", detail)
    near = dict(bound); near["string_value"] = 3
    model.validate_context({"x":"abc"}, near)
    expect_failure(lambda: model.validate_context({"x":"abcd"}, near), "ResourceLimit", "StringValue")
    near = dict(bound); near["json_depth"] = 2
    model.validate_context({"x":1}, near)
    expect_failure(lambda: model.validate_context({"x":{"y":1}}, near), "ResourceLimit", "JsonDepth")
    near = dict(bound); near["decoded_context"] = 12
    model.validate_context({"x":"abc"}, near)
    expect_failure(lambda: model.validate_context({"x":"abcd"}, near), "ResourceLimit", "DecodedContext")


def qualify_error_vocabulary() -> int:
    errors = read_json("contracts/t4.5.2/errors.json")
    require(errors["categories"] and all(errors["categories"].values()), "empty error vocabulary")
    schema = read_json("schemas/templarity.logical-error.v2.schema.json")
    require(set(errors["categories"]) == set(schema["properties"]["category"]["enum"]), "error schema drift")
    require({detail for details in errors["categories"].values() for detail in details} == set(schema["properties"]["detail"]["enum"]), "error-detail schema drift")
    require(len(errors["precedence"]) >= 10, "incomplete precedence")
    require(set(errors["categories"]) <= SEEN_LOGICAL_CATEGORIES, "an error category was not exercised")
    return len(errors["categories"])


def qualify_inventory(inventory: dict[str, Any]) -> dict[str, int]:
    categories = inventory.get("categories")
    require(type(categories) is dict and categories, "empty qualification inventory")
    counts: dict[str, int] = {}
    all_ids: set[str] = set()
    for category, cases in categories.items():
        require(type(cases) is list and cases, f"empty case category: {category}")
        require(len(cases) == len(set(cases)), f"duplicate case in {category}")
        require(not all_ids.intersection(cases), f"case ID reused in {category}")
        all_ids.update(cases)
        counts[category] = len(cases)
    return counts


def mutation_negatives(manifest: dict[str, Any]) -> None:
    first = manifest["artifacts"][0]["path"]
    data = (ROOT / first).read_bytes()
    try:
        verify_manifest({first:data + b" "})
    except Failure:
        pass
    else:
        raise Failure("new artifact mutation accepted")
    root = manifest["retained_roots"][0]["path"]
    data = (ROOT / root).read_bytes()
    try:
        verify_manifest({root:data + b" "})
    except Failure:
        pass
    else:
        raise Failure("retained root mutation accepted")
    nested = "fixtures/t1.2/oracles/mistral-7b-instruct-v0.1.json"
    data = (ROOT / nested).read_bytes()
    try:
        verify_t451({nested:data + b" "})
    except Failure:
        pass
    else:
        raise Failure("retained nested mutation accepted")


def build_report(mode: str) -> tuple[dict[str, Any], str]:
    manifest, identity = verify_manifest()
    bound = limits()
    inventory = read_json("fixtures/t4.5.2/cases.json")
    counts = qualify_inventory(inventory)
    qualify_schema()
    qualification_environment_identity = qualify_exact_environment()
    qualify_strict_json(bound)
    qualify_template(bound)
    environment_identity = qualify_environment()
    qualify_chat_and_spans()
    qualify_time_policy_correlation(bound)
    qualify_bounds(bound, inventory["categories"]["bounds"])
    error_categories = qualify_error_vocabulary()
    if mode == "full":
        mutation_negatives(manifest)
    observation = {
        "schema":"templarity.t4.5.2-qualification-report.v1",
        "result":"pass",
        "case_count":sum(counts.values()),
        "category_counts":counts,
        "bound_count":len(bound),
        "error_category_count":error_categories,
        "generation_span_unit":"half-open UTF-8 bytes",
        "time_authority":"host-owned UTC second",
        "nondeterministic_helpers":"random and lipsum excluded",
        "environment_inventory_identity":environment_identity,
        "qualification_environment_identity":qualification_environment_identity,
        "retained_t4_5_1_authenticated":True,
    }
    observation["observation_identity"] = "sha256:" + digest(canonical(observation))
    return observation, identity


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--mode", choices=("full", "reproducibility"), default="full")
    parser.add_argument("--print-report", action="store_true")
    args = parser.parse_args()
    try:
        report, contract_identity = build_report(args.mode)
        expected = read_json("qualification/t4.5.2/expected-report.json")
        require(report == expected, "qualification report differs from authenticated expectation")
        output = {**report, "contract_identity":contract_identity, "mode":args.mode}
        if args.print_report:
            sys.stdout.buffer.write(canonical(output))
        else:
            print(f"T4.5.2 {args.mode} qualification passed: {report['case_count']} cases; {contract_identity}")
        return 0
    except (Failure, model.LogicalFailure, OSError, ValueError) as error:
        print(f"T4.5.2 qualification failed: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
