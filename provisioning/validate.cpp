#include <templarity/templarity_v0_2.h>

#include <cstdint>
#include <cstring>
#include <iostream>
#include <string>

namespace {

templarity_v0_2_byte_view view(const char *value) {
  return {reinterpret_cast<const std::uint8_t *>(value), std::strlen(value)};
}

bool render_and_expect(templarity_v0_2_renderer *renderer, const char *operation,
                       const char *source, const char *context, const char *expected) {
  templarity_v0_2_render_request request{};
  request.struct_size = sizeof(request);
  request.abi_version = TEMPLARITY_V0_2_ABI_VERSION;
  request.operation_id = view(operation);
  request.template_kind = TEMPLARITY_V0_2_TEMPLATE_SINGLE;
  request.template_source = view(source);
  request.context_json = view(context);
  request.add_generation_prompt = TEMPLARITY_V0_2_NULLABLE_BOOL_ABSENT;
  request.continuation = TEMPLARITY_V0_2_CONTINUATION_ABSENT;
  request.track_generation = TEMPLARITY_V0_2_OPTIONAL_BOOL_FALSE;
  request.add_special_tokens = TEMPLARITY_V0_2_FALSE;
  request.fallback_policy = TEMPLARITY_V0_2_ALLOW_PYTHON;
  request.tokenizer_identity = view("tokenizer:t4.5.5-provisioning-validation");
  request.operation_timeout_ms = 10000;

  templarity_v0_2_result *result = nullptr;
  templarity_v0_2_logical_failure *failure = nullptr;
  if (templarity_v0_2_renderer_render(renderer, &request, &result, &failure) !=
          TEMPLARITY_V0_2_INVOKE_OK ||
      result == nullptr || failure != nullptr) {
    if (failure != nullptr)
      templarity_v0_2_logical_failure_release(failure);
    if (result != nullptr)
      templarity_v0_2_result_release(result);
    return false;
  }

  templarity_v0_2_result_info info{};
  info.struct_size = sizeof(info);
  info.abi_version = TEMPLARITY_V0_2_ABI_VERSION;
  const bool valid = templarity_v0_2_result_get_info(result, &info) == TEMPLARITY_V0_2_INVOKE_OK &&
                     info.backend == TEMPLARITY_V0_2_BACKEND_PYTHON_FALLBACK &&
                     std::string(reinterpret_cast<const char *>(info.rendered_utf8.data),
                                 info.rendered_utf8.size) == expected;
  templarity_v0_2_result_release(result);
  return valid;
}

} // namespace

int main(int argc, char **argv) {
  if (argc != 2 || argv[1][0] != '/') {
    std::cerr << "managed root must be one absolute path\n";
    return 2;
  }

  templarity_v0_2_renderer_config config{};
  config.struct_size = sizeof(config);
  config.abi_version = TEMPLARITY_V0_2_ABI_VERSION;
  config.managed_fallback_root.state = TEMPLARITY_V0_2_VIEW_PRESENT;
  config.managed_fallback_root.value = view(argv[1]);

  templarity_v0_2_renderer *renderer = nullptr;
  if (templarity_v0_2_renderer_create(&config, &renderer) != TEMPLARITY_V0_2_INVOKE_OK ||
      renderer == nullptr) {
    std::cerr << "renderer creation failed\n";
    return 1;
  }

  const bool first = render_and_expect(renderer, "t455-validation-1", "Hello {{ name }}!",
                                       "{\"name\":\"Templarity\"}", "Hello Templarity!");
  const bool second =
      render_and_expect(renderer, "t455-validation-2", "{{ value + 1 }}", "{\"value\":41}", "42");
  const bool released = templarity_v0_2_renderer_release(renderer) == TEMPLARITY_V0_2_INVOKE_OK;
  if (!first || !second || !released) {
    std::cerr << "private worker handshake, self-test, or render validation failed\n";
    return 1;
  }
  return 0;
}
