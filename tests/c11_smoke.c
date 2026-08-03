#include <templarity/templarity.h>

int main(void) {
  templarity_renderer *renderer = (templarity_renderer *)(uintptr_t)1;
  templarity_error *error = (templarity_error *)(uintptr_t)1;
  templarity_status_code status = templarity_renderer_create(NULL, &renderer, &error);
  if (status != TEMPLARITY_STATUS_INVALID_ARGUMENT || renderer != NULL || error == NULL) {
    return 1;
  }
  templarity_error_release(error);
  return TEMPLARITY_API_VERSION == 1 && TEMPLARITY_ABI_VERSION == 1 ? 0 : 1;
}
