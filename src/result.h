#ifndef TEMPLARITY_SRC_RESULT_H_INCLUDED
#define TEMPLARITY_SRC_RESULT_H_INCLUDED

#include "request.h"

#include <templarity/templarity.h>

#include <cstdint>
#include <optional>
#include <string>

namespace templarity::core {

struct ValidatedWorkerResult {
  std::string rendered_utf8;
  std::optional<std::string> selected_template_name;
  std::string raw_hash;
  std::string compatibility_profile;
  std::string render_input_normalizer_identity;
  std::optional<std::string> response_contract_identity;
  std::uint64_t required_capability_bits = 0;
  std::uint64_t exercised_capability_bits = 0;
  std::string tokenization_contract_json;
};

Status validate_worker_result(std::string_view result_json, const ValidatedRequest &request,
                              const templarity_limits_v1 &limits,
                              ValidatedWorkerResult &output) noexcept;

} // namespace templarity::core

#endif
