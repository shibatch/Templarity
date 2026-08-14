#include <templarity/templarity_v0_2.h>

#include <cassert>
#include <cstdint>
#include <cstring>
#include <thread>

extern "C" {
void templarity_v0_2_test_arm_allocation_failure();
void templarity_v0_2_test_wait_for_allocation_failure();
void templarity_v0_2_test_release_allocation_failure();
}

namespace {

templarity_v0_2_byte_view view(const char *value) {
  return {reinterpret_cast<const std::uint8_t *>(value), std::strlen(value)};
}

templarity_v0_2_renderer *make_renderer() {
  templarity_v0_2_renderer_config config{};
  config.struct_size = sizeof(config);
  config.abi_version = TEMPLARITY_V0_2_ABI_VERSION;
  templarity_v0_2_renderer *owner = nullptr;
  assert(templarity_v0_2_renderer_create(&config, &owner) == TEMPLARITY_V0_2_INVOKE_OK);
  return owner;
}

templarity_v0_2_render_request make_request(const char *operation) {
  templarity_v0_2_render_request request{};
  request.struct_size = sizeof(request);
  request.abi_version = TEMPLARITY_V0_2_ABI_VERSION;
  request.operation_id = view(operation);
  request.template_kind = TEMPLARITY_V0_2_TEMPLATE_SINGLE;
  request.template_source = view("unused");
  request.context_json = view("{}");
  request.add_generation_prompt = TEMPLARITY_V0_2_NULLABLE_BOOL_ABSENT;
  request.continuation = TEMPLARITY_V0_2_CONTINUATION_ABSENT;
  request.track_generation = TEMPLARITY_V0_2_OPTIONAL_BOOL_FALSE;
  request.add_special_tokens = TEMPLARITY_V0_2_FALSE;
  request.fallback_policy = TEMPLARITY_V0_2_NATIVE_ONLY;
  request.tokenizer_identity = view("tokenizer:test");
  request.operation_timeout_ms = 5000;
  return request;
}

struct Observation {
  templarity_v0_2_invocation_status status = TEMPLARITY_V0_2_INVOKE_INTERNAL_FAILURE;
  templarity_v0_2_result *result = nullptr;
  templarity_v0_2_logical_failure *failure = nullptr;
};

Observation render_with_injected_failure(templarity_v0_2_renderer *owner,
                                         templarity_v0_2_render_request &request,
                                         bool cancel) {
  Observation observed;
  templarity_v0_2_test_arm_allocation_failure();
  std::thread render([&] {
    observed.status =
        templarity_v0_2_renderer_render(owner, &request, &observed.result, &observed.failure);
  });
  templarity_v0_2_test_wait_for_allocation_failure();
  if (cancel) {
    assert(templarity_v0_2_renderer_cancel(owner, request.operation_id) ==
           TEMPLARITY_V0_2_INVOKE_OK);
  }
  templarity_v0_2_test_release_allocation_failure();
  render.join();
  return observed;
}

} // namespace

int main() {
  auto *owner = make_renderer();

  auto cancelled_request = make_request("cancelled-allocation");
  auto cancelled = render_with_injected_failure(owner, cancelled_request, true);
  assert(cancelled.status == TEMPLARITY_V0_2_INVOKE_LOGICAL_FAILURE);
  assert(cancelled.result == nullptr && cancelled.failure != nullptr);
  templarity_v0_2_logical_failure_info info{};
  info.struct_size = sizeof(info);
  info.abi_version = TEMPLARITY_V0_2_ABI_VERSION;
  assert(templarity_v0_2_logical_failure_get_info(cancelled.failure, &info) ==
         TEMPLARITY_V0_2_INVOKE_OK);
  assert(info.category == TEMPLARITY_V0_2_CATEGORY_CANCELLED);
  assert(info.detail == TEMPLARITY_V0_2_DETAIL_HOST_CANCELLATION);
  templarity_v0_2_logical_failure_release(cancelled.failure);

  auto failed_request = make_request("failed-allocation");
  auto failed = render_with_injected_failure(owner, failed_request, false);
  assert(failed.status == TEMPLARITY_V0_2_INVOKE_OUT_OF_MEMORY);
  assert(failed.result == nullptr && failed.failure == nullptr);
  assert(templarity_v0_2_renderer_cancel(owner, failed_request.operation_id) ==
         TEMPLARITY_V0_2_INVOKE_OPERATION_NOT_FOUND);

  assert(templarity_v0_2_renderer_release(owner) == TEMPLARITY_V0_2_INVOKE_OK);
  return 0;
}
