#include <templarity/templarity.h>
#include <templarity/templarity_v0_2.h>

#include <cstdint>
#include <cstring>
#include <iostream>

namespace {
templarity_v0_2_byte_view view(const char *text) {
  return {reinterpret_cast<const std::uint8_t *>(text), std::strlen(text)};
}
} // namespace

int main() {
  // Check that the same installed target still links the legacy generation.
  templarity_error *legacy = nullptr;
  const auto legacy_status = templarity_renderer_close(nullptr, &legacy);
  const bool legacy_ok = legacy_status == TEMPLARITY_STATUS_INVALID_ARGUMENT && legacy;
  templarity_error_release(legacy);
  if (!legacy_ok)
    return 1;

  templarity_v0_2_renderer_config config{};
  config.struct_size = sizeof(config);
  config.abi_version = TEMPLARITY_V0_2_ABI_VERSION;
  templarity_v0_2_renderer *renderer = nullptr;
  if (templarity_v0_2_renderer_create(&config, &renderer) != TEMPLARITY_V0_2_INVOKE_OK)
    return 1;

  templarity_v0_2_render_request request{};
  request.struct_size = sizeof(request);
  request.abi_version = TEMPLARITY_V0_2_ABI_VERSION;
  request.operation_id = view("native-only-example");
  request.template_kind = TEMPLARITY_V0_2_TEMPLATE_SINGLE;
  request.template_source = view("Hello!");
  request.context_json = view("{}");
  request.fallback_policy = TEMPLARITY_V0_2_NATIVE_ONLY;
  request.tokenizer_identity = view("tokenizer:example");
  request.operation_timeout_ms = 5000;

  templarity_v0_2_result *result = nullptr;
  templarity_v0_2_logical_failure *failure = nullptr;
  const auto status = templarity_v0_2_renderer_render(renderer, &request, &result, &failure);
  templarity_v0_2_logical_failure_info info{};
  info.struct_size = sizeof(info);
  info.abi_version = TEMPLARITY_V0_2_ABI_VERSION;
  const bool expected =
      status == TEMPLARITY_V0_2_INVOKE_LOGICAL_FAILURE && !result && failure &&
      templarity_v0_2_logical_failure_get_info(failure, &info) == TEMPLARITY_V0_2_INVOKE_OK &&
      info.category == TEMPLARITY_V0_2_CATEGORY_FALLBACK_DISABLED &&
      info.detail == TEMPLARITY_V0_2_DETAIL_DISABLED_BY_POLICY;
  templarity_v0_2_result_release(result);
  templarity_v0_2_logical_failure_release(failure);
  const auto closed = templarity_v0_2_renderer_close(renderer);
  const auto released = templarity_v0_2_renderer_release(renderer);
  if (!expected || closed != TEMPLARITY_V0_2_INVOKE_OK || released != TEMPLARITY_V0_2_INVOKE_OK)
    return 1;
  std::cout << "FallbackDisabled/DisabledByPolicy\n";
}
