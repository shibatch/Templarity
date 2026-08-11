#include <templarity/templarity.h>

#include <cstdint>
#include <cstring>

namespace {

constexpr char kRegistryIdentity[] =
    "urn:templarity:registry:sha256:"
    "ce33a8757671c2146cb41e8471d317de5a8ae2b6d208a5b0fbf5db0bf9ca769a";

bool equals(templarity_string_view view, const char *expected) {
  const auto size = std::strlen(expected);
  return view.data != nullptr && view.size == size && std::memcmp(view.data, expected, size) == 0;
}

} // namespace

int main() {
  static_assert(TEMPLARITY_API_VERSION == 1);
  static_assert(TEMPLARITY_ABI_VERSION == 1);

  templarity_renderer_config config{};
  config.struct_size = sizeof(config);
  config.abi_version = TEMPLARITY_ABI_VERSION;
  config.worker_discovery = TEMPLARITY_WORKER_DISABLED;
  config.registry_source = TEMPLARITY_REGISTRY_PROJECT_DEFAULT;
  config.limits.struct_size = sizeof(config.limits);
  config.limits.abi_version = TEMPLARITY_ABI_VERSION;

  templarity_renderer *renderer = nullptr;
  templarity_error *error = reinterpret_cast<templarity_error *>(std::uintptr_t{1});
  if (templarity_renderer_create(&config, &renderer, &error) != TEMPLARITY_STATUS_OK ||
      renderer == nullptr || error != nullptr) {
    return 1;
  }

  templarity_render_result *result =
      reinterpret_cast<templarity_render_result *>(std::uintptr_t{1});
  error = reinterpret_cast<templarity_error *>(std::uintptr_t{1});
  if (templarity_renderer_render(renderer, nullptr, &result, &error) !=
          TEMPLARITY_STATUS_INVALID_ARGUMENT ||
      result != nullptr || error == nullptr) {
    return 2;
  }
  templarity_error_info info{};
  info.struct_size = sizeof(info);
  info.abi_version = TEMPLARITY_ABI_VERSION;
  if (templarity_error_get_info(error, &info) != TEMPLARITY_STATUS_OK ||
      info.status != TEMPLARITY_STATUS_INVALID_ARGUMENT ||
      info.registry_semantic_identity.state != TEMPLARITY_INFORMATION_NOT_APPLICABLE) {
    return 3;
  }
  templarity_error_release(error);

  error = reinterpret_cast<templarity_error *>(std::uintptr_t{1});
  if (templarity_renderer_close(renderer, &error) != TEMPLARITY_STATUS_OK || error != nullptr ||
      templarity_renderer_release(renderer) != TEMPLARITY_STATUS_OK) {
    return 4;
  }

  renderer = nullptr;
  error = nullptr;
  if (templarity_renderer_create(&config, &renderer, &error) != TEMPLARITY_STATUS_OK ||
      renderer == nullptr || error != nullptr) {
    return 5;
  }
  result = nullptr;
  error = nullptr;
  templarity_render_request invalid{};
  invalid.struct_size = sizeof(invalid);
  invalid.abi_version = TEMPLARITY_ABI_VERSION;
  if (templarity_renderer_render(renderer, &invalid, &result, &error) !=
          TEMPLARITY_STATUS_INVALID_ARGUMENT ||
      result != nullptr || error == nullptr) {
    return 6;
  }
  info = {};
  info.struct_size = sizeof(info);
  info.abi_version = TEMPLARITY_ABI_VERSION;
  if (templarity_error_get_info(error, &info) != TEMPLARITY_STATUS_OK ||
      info.registry_semantic_identity.state != TEMPLARITY_INFORMATION_AVAILABLE ||
      !equals(info.registry_semantic_identity.value, kRegistryIdentity)) {
    return 7;
  }
  templarity_error_release(error);
  return templarity_renderer_release(renderer) == TEMPLARITY_STATUS_OK ? 0 : 8;
}
