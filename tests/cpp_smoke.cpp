#include <templarity/templarity.h>

int main() {
  templarity_error *error = nullptr;
  const auto status = templarity_renderer_close(nullptr, &error);
  if (status != TEMPLARITY_STATUS_INVALID_ARGUMENT || error == nullptr) {
    return 1;
  }
  templarity_error_release(error);
  return 0;
}
