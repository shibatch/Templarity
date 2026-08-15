#include <templarity/templarity_v0_2.h>

#include <cstdint>
#include <cstring>
#include <filesystem>
#include <iostream>
#include <string>

namespace {

templarity_v0_2_byte_view view(const char *value) {
  return {reinterpret_cast<const std::uint8_t *>(value), std::strlen(value)};
}

bool render(templarity_v0_2_renderer *renderer) {
  templarity_v0_2_render_request request{};
  request.struct_size = sizeof(request);
  request.abi_version = TEMPLARITY_V0_2_ABI_VERSION;
  request.operation_id = view("embedded-parent-render");
  request.template_kind = TEMPLARITY_V0_2_TEMPLATE_SINGLE;
  request.template_source = view("Embedded {{ value }}");
  request.context_json = view("{\"value\":\"ready\"}");
  request.add_generation_prompt = TEMPLARITY_V0_2_NULLABLE_BOOL_ABSENT;
  request.continuation = TEMPLARITY_V0_2_CONTINUATION_ABSENT;
  request.track_generation = TEMPLARITY_V0_2_OPTIONAL_BOOL_FALSE;
  request.add_special_tokens = TEMPLARITY_V0_2_FALSE;
  request.fallback_policy = TEMPLARITY_V0_2_ALLOW_PYTHON;
  request.tokenizer_identity = view("tokenizer:t4.5.8-embedded-parent");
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
  const bool valid =
      templarity_v0_2_result_get_info(result, &info) == TEMPLARITY_V0_2_INVOKE_OK &&
      info.backend == TEMPLARITY_V0_2_BACKEND_PYTHON_FALLBACK &&
      std::string(reinterpret_cast<const char *>(info.rendered_utf8.data),
                  info.rendered_utf8.size) == "Embedded ready";
  templarity_v0_2_result_release(result);
  return valid;
}

} // namespace

int main(int argc, char **argv) {
  static_assert(TEMPLARITY_V0_2_API_VERSION == 2);
  static_assert(TEMPLARITY_V0_2_ABI_VERSION == 2);

  if (argc == 2 && std::strcmp(argv[1], "--print-managed-root-relative") == 0) {
    std::cout << TEMPLARITY_EMBEDDED_MANAGED_ROOT_RELATIVE << '\n';
    return 0;
  }

  std::string root;
  if (argc == 3 && std::strcmp(argv[1], "--render-prefix") == 0) {
    root = (std::filesystem::path(argv[2]) /
            TEMPLARITY_EMBEDDED_MANAGED_ROOT_RELATIVE)
               .lexically_normal()
               .string();
  } else if (argc != 1) {
    return 2;
  }

  templarity_v0_2_renderer_config config{};
  config.struct_size = sizeof(config);
  config.abi_version = TEMPLARITY_V0_2_ABI_VERSION;
  if (!root.empty()) {
    config.managed_fallback_root.state = TEMPLARITY_V0_2_VIEW_PRESENT;
    config.managed_fallback_root.value = view(root.c_str());
  }

  templarity_v0_2_renderer *renderer = nullptr;
  if (templarity_v0_2_renderer_create(&config, &renderer) !=
          TEMPLARITY_V0_2_INVOKE_OK ||
      renderer == nullptr) {
    return 1;
  }
  const bool valid = root.empty() || render(renderer);
  const auto released = templarity_v0_2_renderer_release(renderer);
  return valid && released == TEMPLARITY_V0_2_INVOKE_OK ? 0 : 1;
}
