#ifndef TEMPLARITY_SRC_REQUEST_H_INCLUDED
#define TEMPLARITY_SRC_REQUEST_H_INCLUDED

#include "json.h"

#include <templarity/templarity.h>

#include <cstdint>
#include <optional>
#include <string>
#include <string_view>
#include <utility>
#include <vector>

namespace templarity::core {

struct RequirementsFacts {
  std::string compatibility_profile;
  std::string render_input_normalizer_identity;
  std::optional<std::string> processor_identity;
  std::uint64_t required_capability_bits = 0;
};

struct SelectedTemplateFacts {
  std::optional<std::string> name;
  std::string source;
  std::string raw_hash;
};

struct ValidatedRequest {
  std::string request_json;
  json::Value root;
  RequirementsFacts requirements;
  SelectedTemplateFacts selected_template;
  std::string tokenizer_identity;
  std::optional<std::string> response_contract_identity;
  std::vector<std::pair<std::string, std::optional<std::string>>> special_tokens;
};

Status validate_render_request(std::string_view request_json,
                               std::string_view compatibility_profile,
                               const templarity_limits_v1 &limits,
                               ValidatedRequest &output) noexcept;

} // namespace templarity::core

#endif
