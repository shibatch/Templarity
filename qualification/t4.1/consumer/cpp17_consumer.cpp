#include <templarity/templarity.h>

#include <cstdint>

#if defined(TEMPLARITY_EXPECT_SHARED_USE) && !defined(TEMPLARITY_SHARED_USE)
#error "shared C++ consumer did not receive TEMPLARITY_SHARED_USE"
#endif
#if defined(TEMPLARITY_EXPECT_STATIC_USE) && defined(TEMPLARITY_SHARED_USE)
#error "static C++ consumer unexpectedly received TEMPLARITY_SHARED_USE"
#endif

int main() {
  templarity_renderer *renderer = nullptr;
  templarity_error *error = reinterpret_cast<templarity_error *>(std::uintptr_t{1});
  const auto status = templarity_renderer_create(nullptr, &renderer, &error);
  if (status != TEMPLARITY_STATUS_INVALID_ARGUMENT || renderer != nullptr || error == nullptr) {
    return 1;
  }
  templarity_error_release(error);
  return TEMPLARITY_API_VERSION == 1 && TEMPLARITY_ABI_VERSION == 1 ? 0 : 1;
}
