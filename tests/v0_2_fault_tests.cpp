#include <templarity/templarity_v0_2.h>

#include "native_formatter.h"

#include <cassert>
#include <cstdint>
#include <cstring>
#include <fstream>
#include <iterator>
#include <thread>

extern "C" {
void templarity_v0_2_test_arm_allocation_failure();
void templarity_v0_2_test_wait_for_allocation_failure();
void templarity_v0_2_test_release_allocation_failure();
void templarity_v0_2_test_arm_completion_clock_relation(int relation);
void templarity_v0_2_test_arm_worker_exception(int point);
void templarity_v0_2_test_arm_blocking_worker_exception(int point);
void templarity_v0_2_test_wait_for_worker_exception();
void templarity_v0_2_test_release_worker_exception();
void templarity_v0_2_test_arm_close_join();
void templarity_v0_2_test_wait_for_close_join();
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

#if defined(TEMPLARITY_V0_2_TEST_MANAGED_ROOT)
void assert_fresh_generation(templarity_v0_2_renderer *owner, std::uint64_t prior_generation,
                             const char *operation) {
  auto request = make_request(operation);
  request.template_source = view("fresh");
  request.fallback_policy = TEMPLARITY_V0_2_ALLOW_PYTHON;
  templarity_v0_2_result *result = nullptr;
  templarity_v0_2_logical_failure *failure = nullptr;
  assert(templarity_v0_2_renderer_render(owner, &request, &result, &failure) ==
         TEMPLARITY_V0_2_INVOKE_OK);
  assert(result != nullptr && failure == nullptr);
  assert(templarity_v0_2_test_worker_generation(owner) == prior_generation + 1);
  assert(templarity_v0_2_test_worker_request_id(owner) == 1);
  assert(templarity_v0_2_test_worker_pid(owner) > 0);
  templarity_v0_2_result_release(result);
}
#endif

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

void native_tests() {
  using namespace std::string_view_literals;
  std::ifstream file(TEMPLARITY_TEST_FIXTURES "/t6/gemma4/standard.jinja", std::ios::binary);
  assert(file);
  const std::string source(std::istreambuf_iterator<char>{file}, {});
  assert(!source.empty());
  auto *owner = make_renderer("/nonexistent/templarity-test-root");
  auto input = make_request("gemma-native");
  input.template_source = view(source.c_str());
  input.context_json = view(R"({"bos_token":"<bos>","messages":[{"role":"user","content":" Hi! "}]})");
  input.add_generation_prompt = TEMPLARITY_V0_2_NULLABLE_BOOL_TRUE;
  input.fallback_policy = TEMPLARITY_V0_2_ALLOW_PYTHON;
  const auto invoke = [&](const auto &request) {
    Observation observation;
    observation.status =
        templarity_v0_2_renderer_render(owner, &request, &observation.result, &observation.failure);
    return observation;
  };
  const auto success = [&](const Observation &observation) {
    assert(observation.status == TEMPLARITY_V0_2_INVOKE_OK &&
           observation.result && !observation.failure);
    templarity_v0_2_result_info info{};
    info.struct_size = sizeof(info);
    info.abi_version = TEMPLARITY_V0_2_ABI_VERSION;
    assert(templarity_v0_2_result_get_info(observation.result, &info) == TEMPLARITY_V0_2_INVOKE_OK);
    const std::string_view bytes(reinterpret_cast<const char *>(info.rendered_utf8.data),
                                 info.rendered_utf8.size);
    assert(bytes == "<bos><|turn>user\nHi!<turn|>\n<|turn>model\n<|channel>thought\n<channel|>"sv);
    assert(info.backend == TEMPLARITY_V0_2_BACKEND_NATIVE && info.generation_spans.count == 0);
    templarity_v0_2_result_release(observation.result);
  };
  const auto failure = [](const Observation &observation, templarity_v0_2_logical_category category,
                          templarity_v0_2_logical_detail detail) {
    assert(observation.status == TEMPLARITY_V0_2_INVOKE_LOGICAL_FAILURE &&
           observation.failure && !observation.result);
    templarity_v0_2_logical_failure_info info{};
    info.struct_size = sizeof(info);
    info.abi_version = TEMPLARITY_V0_2_ABI_VERSION;
    assert(templarity_v0_2_logical_failure_get_info(observation.failure, &info) ==
           TEMPLARITY_V0_2_INVOKE_OK);
    assert(info.category == category && info.detail == detail);
    templarity_v0_2_logical_failure_release(observation.failure);
  };

  success(invoke(input));
  auto other = input;
  other.operation_id = view("gemma-concurrent");
  other.fallback_policy = TEMPLARITY_V0_2_NATIVE_ONLY;
  templarity_v0_2_test_arm_worker_publication_barrier();
  Observation cancelled;
  std::thread native([&] { cancelled = invoke(input); });
  templarity_v0_2_test_wait_for_worker_publication_barrier();
  success(invoke(other));
  assert(templarity_v0_2_renderer_cancel(owner, input.operation_id) == TEMPLARITY_V0_2_INVOKE_OK);
  templarity_v0_2_test_release_worker_publication_barrier();
  native.join();
  failure(cancelled, TEMPLARITY_V0_2_CATEGORY_CANCELLED, TEMPLARITY_V0_2_DETAIL_HOST_CANCELLATION);

  templarity_v0_2_test_arm_completion_clock_relation(2);
  failure(invoke(input), TEMPLARITY_V0_2_CATEGORY_DEADLINE_EXPIRED, TEMPLARITY_V0_2_DETAIL_EXACT_BOUNDARY);
  auto changed_source = source;
  changed_source[0] = '[';
  other.template_source = view(changed_source.c_str());
  failure(invoke(other), TEMPLARITY_V0_2_CATEGORY_FALLBACK_DISABLED, TEMPLARITY_V0_2_DETAIL_DISABLED_BY_POLICY);
  other.template_source = input.template_source;
  other.context_json = view(R"({"messages":[{"role":"other","content":"unqualified"}]})");
  failure(invoke(other), TEMPLARITY_V0_2_CATEGORY_FALLBACK_DISABLED, TEMPLARITY_V0_2_DETAIL_DISABLED_BY_POLICY);
  auto rejected = input;
  rejected.context_json = view(R"({"messages":[{"role":"assistant","tool_calls":[{"function":{"name":"test","arguments":"{}"}}]}]})");
  failure(invoke(rejected), TEMPLARITY_V0_2_CATEGORY_TEMPLATE_CONTROLLED,
          TEMPLARITY_V0_2_DETAIL_RAISED_BY_TEMPLATE);
  assert(templarity_v0_2_test_worker_generation(owner) == 0);
  assert(templarity_v0_2_renderer_release(owner) == TEMPLARITY_V0_2_INVOKE_OK);

  templarity::native::RenderBuffer buffer;
  buffer.append(std::string(templarity::native::kRenderedMaximum, 'x'));
  try {
    buffer.append("y");
    assert(false);
  } catch (const templarity::native::Error &error) {
    assert(error.category == TEMPLARITY_V0_2_CATEGORY_RESOURCE_LIMIT &&
           error.detail == TEMPLARITY_V0_2_DETAIL_RENDERED_UTF8);
    assert(buffer.size() == templarity::native::kRenderedMaximum);
  }
}

void native_text_tests() {
  constexpr auto user = R"({"messages":[{"role":"user","content":"Café"}]})";
  constexpr auto smol = R"({"messages":[{"role":"system","content":"fixed /system_override"},
    {"role":"user","content":"Café"},{"role":"assistant","content":"\nOkay"}]})";
  struct Case {
    const char *relative;
    const char *context;
    std::string_view expected;
    std::string_view generation;
  };
  constexpr Case cases[]{
      {"/t6/derived/qwen25/chat_template.jinja", user,
       "<|im_start|>system\nYou are Qwen, created by Alibaba Cloud. You are a helpful assistant."
       "<|im_end|>\n<|im_start|>user\nCafé<|im_end|>\n<|im_start|>assistant\n", {}},
      {"/t6/derived/smollm3/chat_template.jinja", smol,
       "<|im_start|>system\nfixed<|im_end|>\n<|im_start|>user\nCafé<|im_end|>\n"
       "<|im_start|>assistant\nOkay<|im_end|>\n<|im_start|>assistant\n",
       "<|im_start|>assistant\nOkay<|im_end|>\n"},
  };
  auto *owner = make_renderer();
  for (const auto &item : cases) {
    std::ifstream file(std::string(TEMPLARITY_TEST_FIXTURES) + item.relative, std::ios::binary);
    assert(file);
    const std::string source(std::istreambuf_iterator<char>{file}, {});
    auto request = make_request("text-native");
    request.template_source = view(source.c_str());
    request.context_json = view(item.context);
    request.add_generation_prompt = TEMPLARITY_V0_2_NULLABLE_BOOL_TRUE;
    request.track_generation = TEMPLARITY_V0_2_OPTIONAL_BOOL_TRUE;
    templarity_v0_2_result *result = nullptr;
    templarity_v0_2_logical_failure *failure = nullptr;
    assert(templarity_v0_2_renderer_render(owner, &request, &result, &failure) ==
           TEMPLARITY_V0_2_INVOKE_OK);
    assert(result && !failure);
    templarity_v0_2_result_info info{};
    info.struct_size = sizeof(info);
    info.abi_version = TEMPLARITY_V0_2_ABI_VERSION;
    assert(templarity_v0_2_result_get_info(result, &info) == TEMPLARITY_V0_2_INVOKE_OK);
    const std::string_view rendered(reinterpret_cast<const char *>(info.rendered_utf8.data),
                                    info.rendered_utf8.size);
    assert(info.backend == TEMPLARITY_V0_2_BACKEND_NATIVE && rendered == item.expected);
    assert(info.generation_spans.count == (item.generation.empty() ? 0U : 1U));
    if (!item.generation.empty()) {
      const auto &span = info.generation_spans.data[0];
      assert(span.start_byte == item.expected.find(item.generation));
      assert(span.end_byte == span.start_byte + item.generation.size());
    }
    templarity_v0_2_result_release(result);
  }
  assert(templarity_v0_2_test_worker_generation(owner) == 0);
  assert(templarity_v0_2_renderer_release(owner) == TEMPLARITY_V0_2_INVOKE_OK);
}

} // namespace

int main() {
  native_tests();
  native_text_tests();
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
  struct DeadlineCase {
    int relation;
    templarity_v0_2_logical_detail detail;
    const char *operation;
  };
  const DeadlineCase deadline_cases[] = {
      {2, TEMPLARITY_V0_2_DETAIL_EXACT_BOUNDARY, "worker-deadline-exact"},
      {3, TEMPLARITY_V0_2_DETAIL_EXPIRED_DURING_OPERATION, "worker-deadline-after"},
  };
  for (const auto &deadline_case : deadline_cases) {
    auto *deadline_owner = make_renderer(TEMPLARITY_V0_2_TEST_MANAGED_ROOT);
    auto deadline_request = make_request(deadline_case.operation);
    deadline_request.template_source = view("complete");
    deadline_request.fallback_policy = TEMPLARITY_V0_2_ALLOW_PYTHON;
    templarity_v0_2_result *result = nullptr;
    templarity_v0_2_logical_failure *failure = nullptr;
    templarity_v0_2_test_arm_completion_clock_relation(deadline_case.relation);
    assert(templarity_v0_2_renderer_render(
               deadline_owner, &deadline_request, &result, &failure) ==
           TEMPLARITY_V0_2_INVOKE_LOGICAL_FAILURE);
    assert(result == nullptr && failure != nullptr);
    assert(failure_detail(failure) == deadline_case.detail);
    templarity_v0_2_logical_failure_release(failure);
    const auto deadline_generation = templarity_v0_2_test_worker_generation(deadline_owner);
    assert(deadline_generation == 1);
    assert(templarity_v0_2_test_worker_pid(deadline_owner) == -1);
    assert_fresh_generation(deadline_owner, deadline_generation, "fresh-after-deadline");
    assert(templarity_v0_2_renderer_release(deadline_owner) == TEMPLARITY_V0_2_INVOKE_OK);
  }

  auto *startup_owner = make_renderer(TEMPLARITY_V0_2_TEST_MANAGED_ROOT);
  auto startup_request = make_request("startup-exception");
  startup_request.template_source = view("startup");
  startup_request.fallback_policy = TEMPLARITY_V0_2_ALLOW_PYTHON;
  templarity_v0_2_result *result = nullptr;
  templarity_v0_2_logical_failure *failure = nullptr;
  templarity_v0_2_test_arm_worker_exception(1);
  assert(templarity_v0_2_renderer_render(startup_owner, &startup_request, &result, &failure) ==
         TEMPLARITY_V0_2_INVOKE_OUT_OF_MEMORY);
  assert(result == nullptr && failure == nullptr);
  const auto startup_generation = templarity_v0_2_test_worker_generation(startup_owner);
  assert(startup_generation == 1);
  assert(templarity_v0_2_test_worker_pid(startup_owner) == -1);
  assert_fresh_generation(startup_owner, startup_generation, "fresh-after-startup-exception");
  assert(templarity_v0_2_renderer_release(startup_owner) == TEMPLARITY_V0_2_INVOKE_OK);

  auto *frame_owner = make_renderer(TEMPLARITY_V0_2_TEST_MANAGED_ROOT);
  assert_fresh_generation(frame_owner, 0, "frame-worker-warmup");
  auto frame_request = make_request("frame-prefix-exception");
  frame_request.template_source = view("frame");
  frame_request.fallback_policy = TEMPLARITY_V0_2_ALLOW_PYTHON;
  result = nullptr;
  failure = nullptr;
  templarity_v0_2_test_arm_worker_exception(2);
  assert(templarity_v0_2_renderer_render(frame_owner, &frame_request, &result, &failure) ==
         TEMPLARITY_V0_2_INVOKE_OUT_OF_MEMORY);
  assert(result == nullptr && failure == nullptr);
  const auto frame_generation = templarity_v0_2_test_worker_generation(frame_owner);
  assert(frame_generation == 1);
  assert(templarity_v0_2_test_worker_pid(frame_owner) == -1);
  assert_fresh_generation(frame_owner, frame_generation, "fresh-after-frame-exception");
  assert(templarity_v0_2_renderer_release(frame_owner) == TEMPLARITY_V0_2_INVOKE_OK);

  auto *shutdown_owner = make_renderer(TEMPLARITY_V0_2_TEST_MANAGED_ROOT);
  assert_fresh_generation(shutdown_owner, 0, "shutdown-worker-warmup");
  templarity_v0_2_invocation_status shutdown_status[2]{TEMPLARITY_V0_2_INVOKE_OK,
                                                       TEMPLARITY_V0_2_INVOKE_OK};
  templarity_v0_2_test_arm_blocking_worker_exception(2);
  std::thread first_close(
      [&] { shutdown_status[0] = templarity_v0_2_renderer_close(shutdown_owner); });
  templarity_v0_2_test_wait_for_worker_exception();
  templarity_v0_2_test_arm_close_join();
  std::thread joined_close(
      [&] { shutdown_status[1] = templarity_v0_2_renderer_close(shutdown_owner); });
  templarity_v0_2_test_wait_for_close_join();
  templarity_v0_2_test_release_worker_exception();
  first_close.join();
  joined_close.join();
  assert(shutdown_status[0] == TEMPLARITY_V0_2_INVOKE_INTERNAL_FAILURE);
  assert(shutdown_status[1] == shutdown_status[0]);
  assert(templarity_v0_2_test_worker_pid(shutdown_owner) == -1);
  auto closed_request = make_request("render-after-failed-shutdown");
  result = nullptr;
  failure = nullptr;
  assert(templarity_v0_2_renderer_render(
             shutdown_owner, &closed_request, &result, &failure) ==
         TEMPLARITY_V0_2_INVOKE_RENDERER_CLOSED);
  assert(result == nullptr && failure == nullptr);
  assert(templarity_v0_2_renderer_close(shutdown_owner) == TEMPLARITY_V0_2_INVOKE_OK);
  assert(templarity_v0_2_renderer_release(shutdown_owner) == TEMPLARITY_V0_2_INVOKE_OK);

  auto *fallback = make_renderer(TEMPLARITY_V0_2_TEST_MANAGED_ROOT);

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
  assert(cancelled_generation == 1 && templarity_v0_2_test_worker_pid(fallback) > 0);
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
  assert_fresh_generation(fallback, cancelled_generation, "fresh-after-cancel");
  assert(templarity_v0_2_renderer_release(fallback) == TEMPLARITY_V0_2_INVOKE_OK);
#endif
  return 0;
}
