#include "bounded_output.h"
#include "checked_arithmetic.h"
#include "formatter.h"
#include "json.h"
#include "request.h"
#include "result.h"
#include "status.h"
#include "utf8.h"

#include <cstddef>
#include <cmath>
#include <cstdint>
#include <fstream>
#include <iostream>
#include <iterator>
#include <limits>
#include <string>

namespace {

int failures = 0;

void check(bool condition, const char *message) {
  if (!condition) {
    std::cerr << "FAIL: " << message << '\n';
    ++failures;
  }
}

templarity::core::Status validate(const std::string &bytes, templarity::core::NullPolicy policy,
                                  templarity::core::ValidatedUtf8View &output) {
  return templarity::core::validate_utf8(bytes.data(), bytes.size(), policy, output);
}

class EchoFormatter final : public templarity::core::Formatter {
public:
  templarity::core::Status format(const templarity::core::ValidatedRenderInput &input,
                                  templarity::core::BoundedOutput &output) const noexcept override {
    if (input.message_count != 3 || input.special_token_count != 3 ||
        input.messages[0].content.presence() != templarity::core::Presence::kAbsent ||
        input.messages[1].content.presence() != templarity::core::Presence::kNull ||
        input.messages[2].content.presence() != templarity::core::Presence::kValue ||
        input.special_tokens[0].value.presence() != templarity::core::Presence::kAbsent ||
        input.special_tokens[1].value.presence() != templarity::core::Presence::kNull ||
        input.special_tokens[2].value.presence() != templarity::core::Presence::kValue) {
      return {TEMPLARITY_STATUS_INTERNAL_FAILURE, TEMPLARITY_DETAIL_INTERNAL_INVARIANT};
    }
    return output.append(input.messages[2].content.value());
  }
};

void arithmetic_tests() {
  std::size_t result = 99;
  std::uint64_t product = 0;
  check(templarity::core::checked_add<std::size_t>(4, 5, result) && result == 9,
        "checked add accepts exact arithmetic");
  check(templarity::core::checked_add<std::size_t>(std::numeric_limits<std::size_t>::max() - 1, 1,
                                                   result) &&
            result == std::numeric_limits<std::size_t>::max(),
        "checked add accepts maximum exact fit");
  check(!templarity::core::checked_add<std::size_t>(std::numeric_limits<std::size_t>::max(), 1,
                                                    result),
        "checked add rejects overflow");
  check(templarity::core::checked_multiply<std::uint64_t>(7, 6, product) && product == 42,
        "checked multiply accepts exact arithmetic");
  check(templarity::core::checked_multiply<std::uint64_t>(std::numeric_limits<std::uint64_t>::max(),
                                                          1, product) &&
            product == std::numeric_limits<std::uint64_t>::max(),
        "checked multiply accepts maximum exact fit");
  check(!templarity::core::checked_multiply<std::uint64_t>(
            std::numeric_limits<std::uint64_t>::max(), 2, product),
        "checked multiply rejects overflow");
}

void utf8_tests() {
  templarity::core::ValidatedUtf8View output;
  check(validate("plain", templarity::core::NullPolicy::kReject, output).ok(),
        "ASCII is valid UTF-8");
  check(validate("\xC2\xA2\xE2\x82\xAC\xF0\x90\x8D\x88", templarity::core::NullPolicy::kReject,
                 output)
            .ok(),
        "valid multi-byte scalar values are accepted");
  for (const std::string invalid :
       {std::string("\xC2", 1), std::string("\xC0\x80", 2), std::string("\xED\xA0\x80", 3),
        std::string("\xF4\x90\x80\x80", 4), std::string("\x80", 1),
        std::string("\xE2\x28\xA1", 3)}) {
    check(validate(invalid, templarity::core::NullPolicy::kReject, output).code ==
              TEMPLARITY_STATUS_INVALID_UTF8,
          "malformed UTF-8 is rejected");
  }
  const std::string embedded_nul("a\0b", 3);
  check(validate(embedded_nul, templarity::core::NullPolicy::kAllow, output).ok() &&
            output.bytes().size() == 3,
        "embedded NUL remains a byte when allowed");
  check(validate(embedded_nul, templarity::core::NullPolicy::kReject, output).code ==
            TEMPLARITY_STATUS_INVALID_UTF8,
        "embedded NUL is rejected at a field boundary that prohibits it");
  check(templarity::core::validate_utf8(nullptr, 1, templarity::core::NullPolicy::kAllow, output)
                .detail == TEMPLARITY_DETAIL_INVALID_STRING_VIEW,
        "invalid null string view has stable detail");
}

void output_tests() {
  templarity::core::ValidatedUtf8View three;
  templarity::core::ValidatedUtf8View one;
  const std::string three_bytes = "abc";
  const std::string one_byte = "d";
  check(validate(three_bytes, templarity::core::NullPolicy::kAllow, three).ok(),
        "test input valid");
  check(validate(one_byte, templarity::core::NullPolicy::kAllow, one).ok(), "test input valid");
  templarity::core::BoundedOutput output(3);
  check(output.append(three).ok() && output.bytes() == "abc", "bounded output exact fit succeeds");
  check(output.append(one).detail == TEMPLARITY_DETAIL_LIMIT_RENDERED_UTF8,
        "bounded output one-over has stable limit detail");
  check(output.bytes() == "abc", "failed append publishes no partial bytes");

  templarity::core::ValidatedUtf8View role;
  templarity::core::ValidatedUtf8View content;
  templarity::core::ValidatedUtf8View token_name;
  templarity::core::ValidatedUtf8View empty_token;
  check(
      templarity::core::validate_utf8("user", 4, templarity::core::NullPolicy::kReject, role).ok(),
      "synthetic role validates once at ingress");
  const std::string synthetic("tool-like:\0data", 15);
  check(templarity::core::validate_utf8(synthetic.data(), synthetic.size(),
                                        templarity::core::NullPolicy::kAllow, content)
            .ok(),
        "synthetic content validates once at ingress");
  check(
      templarity::core::validate_utf8("token", 5, templarity::core::NullPolicy::kReject, token_name)
          .ok(),
      "synthetic token name validates once at ingress");
  check(templarity::core::validate_utf8("", 0, templarity::core::NullPolicy::kAllow, empty_token)
            .ok(),
        "empty special-token value remains a validated value");
  using Optional = templarity::core::ValidatedOptionalUtf8;
  const templarity::core::ValidatedTextMessage messages[] = {
      {role, Optional::absent()}, {role, Optional::null()}, {role, Optional::value(content)}};
  const templarity::core::ValidatedSpecialToken special_tokens[] = {
      {token_name, Optional::absent()},
      {token_name, Optional::null()},
      {token_name, Optional::value(empty_token)}};
  const templarity::core::ValidatedRenderInput input{messages, 3, special_tokens, 3, false, false};
  templarity::core::BoundedOutput formatter_output(32);
  check(EchoFormatter().format(input, formatter_output).ok(),
        "formatter consumes already typed synthetic message facts");
  check(formatter_output.bytes() == messages[2].content.value().bytes(),
        "formatter preserves presence and synthetic untrusted bytes without hidden ingress");
}

void v0_2_number_tests() {
  using templarity::core::json::Type;
  using templarity::core::json::Value;
  Value value;
  const auto parse = [&value](std::string_view source, bool allow = true) {
    return templarity::core::json::parse(source, {16, 64, false, allow}, value);
  };
  const bool parsed =
      parse("{\"one\":1.0,\"negative_zero\":-0.0,\"small\":1e-7,\"large\":1E+2}").ok();
  check(parsed,
        "ABI v0.2 successor accepts finite JSON decimal and exponent syntax");
  if (parsed) {
    check(value.find("one")->type == Type::kFloat && value.find("one")->floating == 1.0 &&
              value.find("negative_zero")->type == Type::kFloat &&
              value.find("negative_zero")->floating == 0.0 &&
              std::signbit(value.find("negative_zero")->floating) &&
              value.find("small")->floating == 1e-7 && value.find("large")->floating == 100.0,
          "ABI v0.2 successor publishes the expected finite binary64 values");
  }
  check(parse("{\"zero\":-0.000e+999}").ok() &&
            std::signbit(value.find("zero")->floating),
        "zero significand remains signed zero independently of exponent magnitude");
  check(parse("{\"x\":1.0}", false).detail == TEMPLARITY_DETAIL_JSON_LEXICAL_NUMBER,
        "historical integer-only parser mode still rejects a decimal");
  check(parse("{\"x\":-0}").detail == TEMPLARITY_DETAIL_JSON_LEXICAL_NUMBER,
        "ABI v0.2 successor retains the noncanonical integer negative-zero rejection");
  for (const char *source : {"{\"x\":1e309}", "{\"x\":1e-4000}"})
    check(parse(source).detail == TEMPLARITY_DETAIL_JSON_NUMBER_RANGE,
          "ABI v0.2 successor rejects an out-of-range binary64 conversion");
  for (const char *source : {"{\"x\":01}", "{\"x\":1.}", "{\"x\":1e}"}) {
    check(!parse(source).ok(), "ABI v0.2 successor rejects malformed JSON number syntax");
  }
  const auto bounded = [&value](std::string_view token) {
    return templarity::core::json::parse(token, {16, 64, false, true, 768}, value);
  };
  const std::string exact = "1." + std::string(765, '0') + "1";
  check(exact.size() == 768 && bounded(exact).ok(),
        "number-token limit accepts exactly 768 bytes");
  const auto over = bounded(exact + "1");
  check(over.code == TEMPLARITY_STATUS_RESOURCE_LIMIT &&
            over.detail == templarity::core::json::kNumberTokenLimit.detail,
        "number-token limit rejects 769 bytes in the parser");
  check(bounded(std::string(768, '9')).detail == TEMPLARITY_DETAIL_JSON_NUMBER_RANGE &&
            bounded(std::string(769, '9')).code == TEMPLARITY_STATUS_RESOURCE_LIMIT,
        "integer token bound precedes integer range conversion");
  check(bounded("1e" + std::string(766, '9')).detail == TEMPLARITY_DETAIL_JSON_NUMBER_RANGE &&
            bounded("1e" + std::string(767, '9')).code == TEMPLARITY_STATUS_RESOURCE_LIMIT,
        "exponent token bound precedes binary64 range conversion");
}

templarity_limits_v1 request_limits() {
  templarity_limits_v1 value{};
  value.request_json = 16777216;
  value.json_nesting = 64;
  value.json_nodes = 1000000;
  value.templates = 64;
  value.template_name = 256;
  value.template_source = 4194304;
  value.template_sources_total = 8388608;
  value.messages = 4096;
  value.role = 32;
  value.content_blocks_per_message = 1024;
  value.content_blocks_total = 16384;
  value.text_or_reasoning_value = 4194304;
  value.text_values_total = 12582912;
  value.reasoning_values_total = 8388608;
  value.tool_definitions = 1024;
  value.tool_calls = 4096;
  value.tool_results = 4096;
  value.tool_or_function_name = 256;
  value.tool_call_id = 512;
  value.tool_definitions_and_arguments = 8388608;
  value.documents = 1024;
  value.documents_raw_slice = 8388608;
  value.ordered_object_members = 65536;
  value.ordered_object_key = 256;
  value.media_blocks = 16384;
  value.media_id = 512;
  value.media_metadata = 8388608;
  value.special_tokens = 1024;
  value.special_token_name = 256;
  value.special_token_value = 1048576;
  value.special_token_values_total = 4194304;
  value.built_in_tools = 256;
  value.option_non_identity_string = 256;
  value.profile_or_authenticated_identity = 512;
  value.rendered_utf8 = 67108864;
  value.media_annotations = 16384;
  value.emitted_media_literal = 1048576;
  value.media_required_metadata_names = 256;
  value.media_required_metadata_name = 256;
  value.fixed_media_expansion_count = 16777216;
  value.media_count_validation_rule = 512;
  value.tokenizer_mode = 256;
  value.logical_capability_set = 22;
  value.canonicalizer_version = 256;
  value.result_metadata = 8388608;
  value.concurrent_renders = 64;
  value.queued_worker_requests = 64;
  value.worker_startup_timeout_ms = 10000;
  value.worker_handshake_timeout_ms = 10000;
  value.worker_render_timeout_ms = 120000;
  value.worker_shutdown_timeout_ms = 10000;
  value.worker_frame_payload_bytes = 453050368;
  value.diagnostic_bytes = 4096;
  value.retained_availability_observations = 256;
  return value;
}

std::string read_fixture(const char *name) {
  std::ifstream input(std::string(TEMPLARITY_SOURCE_DIR) + "/fixtures/t0.2/valid/" + name,
                      std::ios::binary);
  return {std::istreambuf_iterator<char>(input), std::istreambuf_iterator<char>()};
}

std::string read_invalid_json(const char *name) {
  std::ifstream input(std::string(TEMPLARITY_SOURCE_DIR) + "/fixtures/t0.2/invalid-json/" + name,
                      std::ios::binary);
  return {std::istreambuf_iterator<char>(input), std::istreambuf_iterator<char>()};
}

void request_frontend_tests() {
  static constexpr const char *profile = "hf-transformers-b3a36037-cpython314-jinja316-v1";
  auto limits = request_limits();
  std::uint64_t union_bits = 0;
  for (const char *name :
       {"minimal-single-string-request.json", "named-bundle-multiturn-request.json",
        "structured-reasoning-tools-documents-request.json", "media-processor-request.json",
        "continue-final-message-request.json", "presence-states-request.json",
        "exact-fit-template-name-request.json"}) {
    templarity::core::ValidatedRequest request;
    const auto status =
        templarity::core::validate_render_request(read_fixture(name), profile, limits, request);
    check(status.ok(), name);
    if (status.ok())
      union_bits |= request.requirements.required_capability_bits;
  }
  check(union_bits == TEMPLARITY_CAPABILITY_ALL_KNOWN,
        "frozen valid requests derive every closed capability bit");

  templarity::core::ValidatedRequest selected;
  check(templarity::core::validate_render_request(
            read_fixture("minimal-single-string-request.json"), profile, limits, selected)
                .ok() &&
            !selected.selected_template.name.has_value() &&
            selected.selected_template.source == "{{ messages[0].content }}" &&
            selected.selected_template.raw_hash ==
                "sha256:21b1d9c74a217211f93d54eca585c322017b9008d86619712ec946b10cf156f1",
        "single-template selection retains exact source and raw identity");
  check(templarity::core::validate_render_request(
            read_fixture("named-bundle-multiturn-request.json"), profile, limits, selected)
                .ok() &&
            selected.selected_template.name.has_value(),
        "named bundle selection retains selected template name");

  const std::string valid = read_fixture("minimal-single-string-request.json");
  templarity::core::ValidatedRequest output;
  std::string invalid = valid;
  invalid.insert(invalid.find('{') + 1, "\"schema\":\"duplicate\",");
  check(templarity::core::validate_render_request(invalid, profile, limits, output).detail ==
            TEMPLARITY_DETAIL_JSON_DUPLICATE_KEY,
        "duplicate request key is rejected by production parser");
  invalid = valid;
  invalid.insert(invalid.find('{') + 1, "\"unknown\":null,");
  check(templarity::core::validate_render_request(invalid, profile, limits, output).detail ==
            TEMPLARITY_DETAIL_REQUEST_SCHEMA,
        "unknown request member is rejected by closed schema");
  invalid = valid;
  invalid.replace(invalid.find("\"options\": {}"), 13,
                  "\"options\":{\"add_generation_prompt\":1.0}");
  check(templarity::core::validate_render_request(invalid, profile, limits, output).detail ==
            TEMPLARITY_DETAIL_JSON_LEXICAL_NUMBER,
        "fractional JSON number is rejected lexically before schema validation");
  invalid = valid;
  invalid.replace(invalid.find("Hello"), 5, "\\ud800");
  check(templarity::core::validate_render_request(invalid, profile, limits, output).code ==
            TEMPLARITY_STATUS_INVALID_UTF8,
        "decoded lone surrogate is rejected");
  invalid = valid;
  invalid.replace(invalid.find("\"options\": {}"), 13,
                  "\"options\":{\"add_generation_prompt\":-0}");
  check(templarity::core::validate_render_request(invalid, profile, limits, output).detail ==
            TEMPLARITY_DETAIL_JSON_LEXICAL_NUMBER,
        "negative zero is rejected lexically");
  invalid = std::string("\xef\xbb\xbf", 3) + valid;
  check(templarity::core::validate_render_request(invalid, profile, limits, output).code ==
            TEMPLARITY_STATUS_INVALID_UTF8,
        "UTF-8 BOM is rejected");
  for (const char *name :
       {"exponent-number.json", "fractional-number.json", "negative-zero.json"}) {
    check(
        templarity::core::validate_render_request(read_invalid_json(name), profile, limits, output)
                .detail == TEMPLARITY_DETAIL_JSON_LEXICAL_NUMBER,
        name);
  }
  for (const char *name : {"infinity.json", "nan.json"}) {
    check(
        templarity::core::validate_render_request(read_invalid_json(name), profile, limits, output)
                .detail == TEMPLARITY_DETAIL_JSON_SYNTAX,
        name);
  }
  check(templarity::core::validate_render_request(read_invalid_json("integer-overflow.json"),
                                                  profile, limits, output)
                .detail == TEMPLARITY_DETAIL_JSON_NUMBER_RANGE,
        "integer-overflow.json");
  for (const char *name : {"lone-surrogate.json", "malformed-utf8.json.bin"}) {
    check(
        templarity::core::validate_render_request(read_invalid_json(name), profile, limits, output)
                .code == TEMPLARITY_STATUS_INVALID_UTF8,
        name);
  }
  limits.request_json = valid.size();
  check(templarity::core::validate_render_request(valid, profile, limits, output).ok(),
        "raw request limit accepts exact fit");
  limits.request_json = valid.size() - 1;
  check(templarity::core::validate_render_request(valid, profile, limits, output).detail ==
            TEMPLARITY_DETAIL_LIMIT_REQUEST_JSON,
        "raw request limit rejects one over before decode");
  limits = request_limits();
  limits.template_name = 255;
  check(templarity::core::validate_render_request(
            read_fixture("exact-fit-template-name-request.json"), profile, limits, output)
                .detail == TEMPLARITY_DETAIL_LIMIT_TEMPLATE_NAME,
        "decoded template-name limit rejects one over through actual frontend");
}

void worker_result_tests() {
  static constexpr const char *profile = "hf-transformers-b3a36037-cpython314-jinja316-v1";
  auto limits = request_limits();
  templarity::core::ValidatedRequest request;
  check(templarity::core::validate_render_request(
            read_fixture("minimal-single-string-request.json"), profile, limits, request)
            .ok(),
        "result correlation request validates");
  templarity::core::ValidatedWorkerResult result;
  std::string json = read_fixture("minimal-python-result.json");
  check(templarity::core::validate_worker_result(json, request, limits, result).ok() &&
            result.rendered_utf8 == "Hello" && !result.tokenization_contract_json.empty(),
        "frozen Python result passes independent production correlation validation");
  json.replace(json.find("sha256:21b1"), 11, "sha256:ffff");
  check(templarity::core::validate_worker_result(json, request, limits, result).detail ==
            TEMPLARITY_DETAIL_WORKER_INVALID_RESPONSE,
        "worker result with substituted selected-source identity is rejected");

  json = read_fixture("minimal-python-result.json");
  const std::string mode_field = "\"tokenizer_mode\": null";
  json.replace(json.find(mode_field), mode_field.size(), "\"tokenizer_mode\": \"x\"");
  check(templarity::core::validate_worker_result(json, request, limits, result).detail ==
            TEMPLARITY_DETAIL_WORKER_INVALID_RESPONSE,
        "non-null tokenizer mode is rejected by result validation");
  json = read_fixture("minimal-python-result.json");
  json.replace(json.find(mode_field), mode_field.size(),
               "\"tokenizer_mode\": \"" + std::string(limits.tokenizer_mode + 1, 'x') + "\"");
  check(templarity::core::validate_worker_result(json, request, limits, result).detail ==
            TEMPLARITY_DETAIL_WORKER_INVALID_RESPONSE,
        "one-over tokenizer mode is rejected by result validation");
}

} // namespace

int main() {
  arithmetic_tests();
  utf8_tests();
  output_tests();
  v0_2_number_tests();
  request_frontend_tests();
  worker_result_tests();
  if (failures != 0) {
    return 1;
  }
  std::cout << "PASS: core tests\n";
  return 0;
}
