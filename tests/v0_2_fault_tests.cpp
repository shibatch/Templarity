#include <templarity/templarity_v0_2.h>

#include <cassert>
#include <cstdint>
#include <cstring>
#include <thread>

extern "C" {
void templarity_v0_2_test_arm_allocation_failure();
void templarity_v0_2_test_wait_for_allocation_failure();
void templarity_v0_2_test_release_allocation_failure();
void templarity_v0_2_test_arm_completion_clock_relation(int relation);
void templarity_v0_2_test_arm_worker_publication_barrier();
void templarity_v0_2_test_wait_for_worker_publication_barrier();
void templarity_v0_2_test_release_worker_publication_barrier();
std::uint64_t templarity_v0_2_test_worker_generation(templarity_v0_2_renderer *renderer);
std::uint64_t templarity_v0_2_test_worker_request_id(templarity_v0_2_renderer *renderer);
std::int64_t templarity_v0_2_test_worker_pid(templarity_v0_2_renderer *renderer);
}

namespace {

templarity_v0_2_byte_view view(const char *value) {
  return {reinterpret_cast<const std::uint8_t *>(value), std::strlen(value)};
}

templarity_v0_2_renderer *make_renderer(const char *root = nullptr) {
  templarity_v0_2_renderer_config config{};
  config.struct_size = sizeof(config);
  config.abi_version = TEMPLARITY_V0_2_ABI_VERSION;
  if (root != nullptr) {
    config.managed_fallback_root.state = TEMPLARITY_V0_2_VIEW_PRESENT;
    config.managed_fallback_root.value = view(root);
  }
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
                                         templarity_v0_2_render_request &request, bool cancel,
                                         int completion_relation = 0) {
  Observation observed;
  templarity_v0_2_test_arm_allocation_failure();
  templarity_v0_2_test_arm_completion_clock_relation(completion_relation);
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

templarity_v0_2_logical_detail failure_detail(templarity_v0_2_logical_failure *failure) {
  templarity_v0_2_logical_failure_info info{};
  info.struct_size = sizeof(info);
  info.abi_version = TEMPLARITY_V0_2_ABI_VERSION;
  assert(templarity_v0_2_logical_failure_get_info(failure, &info) == TEMPLARITY_V0_2_INVOKE_OK);
  assert(info.category == TEMPLARITY_V0_2_CATEGORY_DEADLINE_EXPIRED);
  return info.detail;
}

void completion_relation_tests(templarity_v0_2_renderer *owner) {
  struct Case {
    int relation;
    templarity_v0_2_logical_category category;
    templarity_v0_2_logical_detail detail;
  };
  const Case cases[] = {
      {1, TEMPLARITY_V0_2_CATEGORY_FALLBACK_DISABLED, TEMPLARITY_V0_2_DETAIL_DISABLED_BY_POLICY},
      {2, TEMPLARITY_V0_2_CATEGORY_DEADLINE_EXPIRED, TEMPLARITY_V0_2_DETAIL_EXACT_BOUNDARY},
      {3, TEMPLARITY_V0_2_CATEGORY_DEADLINE_EXPIRED,
       TEMPLARITY_V0_2_DETAIL_EXPIRED_DURING_OPERATION},
  };
  for (const auto &item : cases) {
    auto input = make_request(item.relation == 1   ? "completion-before"
                              : item.relation == 2 ? "completion-exact"
                                                   : "completion-after");
    templarity_v0_2_result *result = nullptr;
    templarity_v0_2_logical_failure *failure = nullptr;
    templarity_v0_2_test_arm_completion_clock_relation(item.relation);
    assert(templarity_v0_2_renderer_render(owner, &input, &result, &failure) ==
           TEMPLARITY_V0_2_INVOKE_LOGICAL_FAILURE);
    assert(result == nullptr && failure != nullptr);
    templarity_v0_2_logical_failure_info info{};
    info.struct_size = sizeof(info);
    info.abi_version = TEMPLARITY_V0_2_ABI_VERSION;
    assert(templarity_v0_2_logical_failure_get_info(failure, &info) == TEMPLARITY_V0_2_INVOKE_OK);
    assert(info.category == item.category && info.detail == item.detail);
    templarity_v0_2_logical_failure_release(failure);
  }
}

} // namespace

int main() {
  auto *owner = make_renderer();

  completion_relation_tests(owner);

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

  auto exact_failure_request = make_request("exact-allocation");
  auto exact_failure = render_with_injected_failure(owner, exact_failure_request, false, 2);
  assert(exact_failure.status == TEMPLARITY_V0_2_INVOKE_LOGICAL_FAILURE);
  assert(exact_failure.result == nullptr && exact_failure.failure != nullptr);
  assert(failure_detail(exact_failure.failure) == TEMPLARITY_V0_2_DETAIL_EXACT_BOUNDARY);
  templarity_v0_2_logical_failure_release(exact_failure.failure);

  assert(templarity_v0_2_renderer_release(owner) == TEMPLARITY_V0_2_INVOKE_OK);

#if defined(TEMPLARITY_V0_2_TEST_MANAGED_ROOT)
  auto *fallback = make_renderer(TEMPLARITY_V0_2_TEST_MANAGED_ROOT);
  auto successful_request = make_request("exact-result");
  successful_request.template_source = view("ok");
  successful_request.fallback_policy = TEMPLARITY_V0_2_ALLOW_PYTHON;
  templarity_v0_2_result *result = nullptr;
  templarity_v0_2_logical_failure *failure = nullptr;
  templarity_v0_2_test_arm_completion_clock_relation(2);
  assert(templarity_v0_2_renderer_render(fallback, &successful_request, &result, &failure) ==
         TEMPLARITY_V0_2_INVOKE_LOGICAL_FAILURE);
  assert(result == nullptr && failure != nullptr);
  assert(failure_detail(failure) == TEMPLARITY_V0_2_DETAIL_EXACT_BOUNDARY);
  templarity_v0_2_logical_failure_release(failure);

  auto cancelled_after_response = make_request("cancel-after-response");
  cancelled_after_response.template_source = view("complete");
  cancelled_after_response.fallback_policy = TEMPLARITY_V0_2_ALLOW_PYTHON;
  result = nullptr;
  failure = nullptr;
  templarity_v0_2_invocation_status cancelled_status = TEMPLARITY_V0_2_INVOKE_INTERNAL_FAILURE;
  templarity_v0_2_test_arm_worker_publication_barrier();
  std::thread after_response([&] {
    cancelled_status = templarity_v0_2_renderer_render(
        fallback, &cancelled_after_response, &result, &failure);
  });
  templarity_v0_2_test_wait_for_worker_publication_barrier();
  const auto cancelled_generation = templarity_v0_2_test_worker_generation(fallback);
  const auto cancelled_pid = templarity_v0_2_test_worker_pid(fallback);
  assert(cancelled_generation == 1 && cancelled_pid > 0);
  assert(templarity_v0_2_renderer_cancel(fallback, cancelled_after_response.operation_id) ==
         TEMPLARITY_V0_2_INVOKE_OK);
  templarity_v0_2_test_release_worker_publication_barrier();
  after_response.join();
  assert(cancelled_status == TEMPLARITY_V0_2_INVOKE_LOGICAL_FAILURE);
  assert(result == nullptr && failure != nullptr);
  info = {};
  info.struct_size = sizeof(info);
  info.abi_version = TEMPLARITY_V0_2_ABI_VERSION;
  assert(templarity_v0_2_logical_failure_get_info(failure, &info) ==
         TEMPLARITY_V0_2_INVOKE_OK);
  assert(info.category == TEMPLARITY_V0_2_CATEGORY_CANCELLED &&
         info.detail == TEMPLARITY_V0_2_DETAIL_HOST_CANCELLATION);
  templarity_v0_2_logical_failure_release(failure);
  assert(templarity_v0_2_test_worker_pid(fallback) == -1);

  auto fresh_after_cancel = make_request("fresh-after-cancel");
  fresh_after_cancel.template_source = view("fresh");
  fresh_after_cancel.fallback_policy = TEMPLARITY_V0_2_ALLOW_PYTHON;
  result = nullptr;
  failure = nullptr;
  assert(templarity_v0_2_renderer_render(fallback, &fresh_after_cancel, &result, &failure) ==
         TEMPLARITY_V0_2_INVOKE_OK);
  assert(result != nullptr && failure == nullptr);
  assert(templarity_v0_2_test_worker_generation(fallback) == cancelled_generation + 1);
  assert(templarity_v0_2_test_worker_request_id(fallback) == 1);
  assert(templarity_v0_2_test_worker_pid(fallback) > 0 &&
         templarity_v0_2_test_worker_pid(fallback) != cancelled_pid);
  templarity_v0_2_result_release(result);
  assert(templarity_v0_2_renderer_release(fallback) == TEMPLARITY_V0_2_INVOKE_OK);
#endif
  return 0;
}
