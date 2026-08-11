#include "result.h"

#include "checked_arithmetic.h"
#include "json.h"

#include <array>
#include <new>

namespace templarity::core {
namespace {

constexpr Status kInvalid{TEMPLARITY_STATUS_WORKER_FAILURE,
                          TEMPLARITY_DETAIL_WORKER_INVALID_RESPONSE};

bool exact(const json::Value &value, std::initializer_list<std::string_view> fields) {
  if (value.type != json::Type::kObject || value.object.size() != fields.size())
    return false;
  for (auto field : fields)
    if (value.find(field) == nullptr)
      return false;
  return true;
}

bool string(const json::Value *value, std::string_view expected) {
  return value != nullptr && value->type == json::Type::kString && value->string == expected;
}

bool nullable_string(const json::Value *value, std::optional<std::string> &output) {
  if (value == nullptr)
    return false;
  if (value->type == json::Type::kNull) {
    output.reset();
    return true;
  }
  if (value->type != json::Type::kString || value->string.empty() ||
      value->string.find('\0') != std::string::npos)
    return false;
  output = value->string;
  return true;
}

std::uint64_t capability(std::string_view name) noexcept {
  static constexpr std::array<std::pair<std::string_view, std::uint64_t>, 22> values{{
      {"StringContent", TEMPLARITY_CAPABILITY_STRING_CONTENT},
      {"NullContent", TEMPLARITY_CAPABILITY_NULL_CONTENT},
      {"StructuredContent", TEMPLARITY_CAPABILITY_STRUCTURED_CONTENT},
      {"System", TEMPLARITY_CAPABILITY_SYSTEM},
      {"Developer", TEMPLARITY_CAPABILITY_DEVELOPER},
      {"GenerationPrompt", TEMPLARITY_CAPABILITY_GENERATION_PROMPT},
      {"ContinueFinalMessage", TEMPLARITY_CAPABILITY_CONTINUE_FINAL_MESSAGE},
      {"ThinkingInput", TEMPLARITY_CAPABILITY_THINKING_INPUT},
      {"ThinkingOption", TEMPLARITY_CAPABILITY_THINKING_OPTION},
      {"ReasoningEffort", TEMPLARITY_CAPABILITY_REASONING_EFFORT},
      {"ModelIdentity", TEMPLARITY_CAPABILITY_MODEL_IDENTITY},
      {"ToolDefinitions", TEMPLARITY_CAPABILITY_TOOL_DEFINITIONS},
      {"ToolCalls", TEMPLARITY_CAPABILITY_TOOL_CALLS},
      {"ToolResults", TEMPLARITY_CAPABILITY_TOOL_RESULTS},
      {"Documents", TEMPLARITY_CAPABILITY_DOCUMENTS},
      {"ImagePlaceholder", TEMPLARITY_CAPABILITY_IMAGE_PLACEHOLDER},
      {"VideoPlaceholder", TEMPLARITY_CAPABILITY_VIDEO_PLACEHOLDER},
      {"AudioPlaceholder", TEMPLARITY_CAPABILITY_AUDIO_PLACEHOLDER},
      {"EnvironmentDate", TEMPLARITY_CAPABILITY_ENVIRONMENT_DATE},
      {"OrderedObjectObservation", TEMPLARITY_CAPABILITY_ORDERED_OBJECT_OBSERVATION},
      {"ResponseContract", TEMPLARITY_CAPABILITY_RESPONSE_CONTRACT},
      {"BuiltInTools", TEMPLARITY_CAPABILITY_BUILT_IN_TOOLS},
  }};
  for (const auto &item : values)
    if (item.first == name)
      return item.second;
  return 0;
}

bool capability_set(const json::Value *value, std::uint64_t &bits,
                    std::uint64_t maximum_names) noexcept {
  if (value == nullptr || value->type != json::Type::kArray || value->array.size() > maximum_names)
    return false;
  bits = 0;
  for (const auto &item : value->array) {
    if (item.type != json::Type::kString)
      return false;
    const auto bit = capability(item.string);
    if (bit == 0 || (bits & bit) != 0)
      return false;
    bits |= bit;
  }
  return true;
}

bool metadata_size(const json::Value &value, std::uint64_t &total) noexcept {
  std::uint64_t addition = 0;
  switch (value.type) {
  case json::Type::kString:
    addition = value.string.size();
    break;
  case json::Type::kArray:
    addition = 8;
    for (const auto &item : value.array)
      if (!metadata_size(item, addition))
        return false;
    break;
  case json::Type::kObject:
    addition = 8;
    for (const auto &member : value.object) {
      if (!checked_add(addition, static_cast<std::uint64_t>(member.first.size()), addition) ||
          !metadata_size(member.second, addition))
        return false;
    }
    break;
  default:
    addition = 8;
    break;
  }
  return checked_add(total, addition, total);
}

bool result_metadata_size(const json::Value &root, std::uint64_t &total) noexcept {
  total = 8;
  for (const auto &member : root.object) {
    if (!checked_add(total, static_cast<std::uint64_t>(member.first.size()), total))
      return false;
    if (member.first != "rendered_utf8" && !metadata_size(member.second, total))
      return false;
  }
  return true;
}

} // namespace

Status validate_worker_result(std::string_view result_json, const ValidatedRequest &request,
                              const templarity_limits_v1 &limits,
                              ValidatedWorkerResult &output) noexcept {
  try {
    json::Value root;
    Status status = json::parse(result_json,
                                {static_cast<std::size_t>(limits.json_nesting),
                                 static_cast<std::size_t>(limits.json_nodes)},
                                root);
    if (!status.ok() ||
        !exact(root, {"schema", "rendered_utf8", "backend", "selected_template_name", "raw_hash",
                      "canonical_hash", "canonicalizer_version", "compatibility_profile",
                      "render_input_normalizer_identity", "registry_semantic_identity",
                      "registry_entry_identity", "native_formatter_identity",
                      "response_contract_identity", "required_capabilities",
                      "exercised_capabilities", "tokenization_contract"}))
      return kInvalid;
    const auto *rendered = root.find("rendered_utf8");
    const auto *raw_hash = root.find("raw_hash");
    const auto *tokenization = root.find("tokenization_contract");
    std::uint64_t metadata_bytes = 0;
    if (!result_metadata_size(root, metadata_bytes) || metadata_bytes > limits.result_metadata ||
        !string(root.find("schema"), "templarity.render-result.v1") ||
        !string(root.find("backend"), "python") || rendered == nullptr ||
        rendered->type != json::Type::kString || rendered->string.size() > limits.rendered_utf8 ||
        rendered->string.find('\0') != std::string::npos || raw_hash == nullptr ||
        raw_hash->type != json::Type::kString ||
        raw_hash->string != request.selected_template.raw_hash ||
        !string(root.find("compatibility_profile"), request.requirements.compatibility_profile) ||
        !string(root.find("render_input_normalizer_identity"),
                request.requirements.render_input_normalizer_identity) ||
        root.find("canonical_hash")->type != json::Type::kNull ||
        root.find("canonicalizer_version")->type != json::Type::kNull ||
        root.find("registry_semantic_identity")->type != json::Type::kNull ||
        root.find("registry_entry_identity")->type != json::Type::kNull ||
        root.find("native_formatter_identity")->type != json::Type::kNull ||
        tokenization == nullptr ||
        !exact(*tokenization,
               {"schema", "tokenizer_identity", "add_special_tokens", "template_owns_bos",
                "template_owns_eos", "generation_prompt_applied", "required_special_tokens",
                "tokenizer_mode", "media_annotations"}) ||
        !string(tokenization->find("schema"), "templarity.tokenization-contract.v1") ||
        !string(tokenization->find("tokenizer_identity"), request.tokenizer_identity))
      return kInvalid;
    std::optional<std::string> selected;
    std::optional<std::string> response;
    if (!nullable_string(root.find("selected_template_name"), selected) ||
        selected != request.selected_template.name ||
        !nullable_string(root.find("response_contract_identity"), response) ||
        response != request.response_contract_identity)
      return kInvalid;
    std::uint64_t required = 0;
    std::uint64_t exercised = 0;
    if (!capability_set(root.find("required_capabilities"), required,
                        limits.logical_capability_set) ||
        !capability_set(root.find("exercised_capabilities"), exercised,
                        limits.logical_capability_set) ||
        required != request.requirements.required_capability_bits || exercised != required)
      return kInvalid;
    for (std::string_view name : {"add_special_tokens", "template_owns_bos", "template_owns_eos",
                                  "generation_prompt_applied"}) {
      const auto *value = tokenization->find(name);
      if (value == nullptr || value->type != json::Type::kBoolean)
        return kInvalid;
    }
    const auto *required_tokens = tokenization->find("required_special_tokens");
    const auto *media = tokenization->find("media_annotations");
    const auto *mode = tokenization->find("tokenizer_mode");
    if (required_tokens == nullptr || required_tokens->type != json::Type::kArray ||
        required_tokens->array.size() > limits.special_tokens || media == nullptr ||
        media->type != json::Type::kArray || !media->array.empty() || mode == nullptr ||
        (mode->type == json::Type::kString && mode->string.size() > limits.tokenizer_mode) ||
        mode->type != json::Type::kNull)
      return kInvalid;
    std::vector<std::pair<std::string, std::string>> expected_tokens;
    bool owns_bos = false;
    bool owns_eos = false;
    for (const auto &token : request.special_tokens) {
      if (!token.second)
        continue;
      expected_tokens.emplace_back(token.first, *token.second);
      if (token.first == "bos_token")
        owns_bos = true;
      if (token.first == "eos_token")
        owns_eos = true;
    }
    if (required_tokens->array.size() != expected_tokens.size() ||
        tokenization->find("add_special_tokens")->boolean ||
        tokenization->find("generation_prompt_applied")->boolean ||
        tokenization->find("template_owns_bos")->boolean != owns_bos ||
        tokenization->find("template_owns_eos")->boolean != owns_eos)
      return kInvalid;
    std::uint64_t token_value_bytes = 0;
    for (std::size_t index = 0; index < expected_tokens.size(); ++index) {
      const auto &token = required_tokens->array[index];
      if (!exact(token, {"name", "value", "atomic"}) ||
          !string(token.find("name"), expected_tokens[index].first) ||
          !string(token.find("value"), expected_tokens[index].second) ||
          token.find("name")->string.size() > limits.special_token_name ||
          token.find("value")->string.size() > limits.special_token_value ||
          token.find("atomic")->type != json::Type::kBoolean || !token.find("atomic")->boolean)
        return kInvalid;
      if (!checked_add(token_value_bytes,
                       static_cast<std::uint64_t>(token.find("value")->string.size()),
                       token_value_bytes) ||
          token_value_bytes > limits.special_token_values_total)
        return kInvalid;
    }
    ValidatedWorkerResult value;
    value.rendered_utf8 = rendered->string;
    value.selected_template_name = std::move(selected);
    value.raw_hash = raw_hash->string;
    value.compatibility_profile = request.requirements.compatibility_profile;
    value.render_input_normalizer_identity = request.requirements.render_input_normalizer_identity;
    value.response_contract_identity = std::move(response);
    value.required_capability_bits = required;
    value.exercised_capability_bits = exercised;
    value.tokenization_contract_json = result_json.substr(
        tokenization->source_begin, tokenization->source_end - tokenization->source_begin);
    output = std::move(value);
    return kOk;
  } catch (const std::bad_alloc &) {
    return {TEMPLARITY_STATUS_OUT_OF_MEMORY, TEMPLARITY_DETAIL_OUT_OF_MEMORY};
  }
}

} // namespace templarity::core
