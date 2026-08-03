#include <templarity/templarity.h>

#if defined(TEMPLARITY_EXPECT_SHARED_USE) && !defined(TEMPLARITY_SHARED_USE)
#error "shared C++ consumer did not receive TEMPLARITY_SHARED_USE"
#endif

int main() {
  templarity_error *error = nullptr;
  const auto status = templarity_renderer_close(nullptr, &error);
  if (status != TEMPLARITY_STATUS_INVALID_ARGUMENT || error == nullptr) {
    return 1;
  }
  templarity_error_release(error);
  return 0;
}
