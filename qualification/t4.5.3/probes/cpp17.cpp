#include "templarity_v0_2_candidate.h"

#include <cstdint>
#include <type_traits>

static_assert(TEMPLARITY_V0_2_API_VERSION == UINT32_C(2));
static_assert(TEMPLARITY_V0_2_ABI_VERSION == UINT32_C(2));
static_assert(std::is_standard_layout_v<templarity_v0_2_renderer_config>);
static_assert(std::is_standard_layout_v<templarity_v0_2_render_request>);
static_assert(std::is_standard_layout_v<templarity_v0_2_result_info>);
static_assert(std::is_standard_layout_v<templarity_v0_2_logical_failure_info>);
static_assert(std::is_same_v<decltype(templarity_v0_2_logical_failure_info::operation_id_state),
                             templarity_v0_2_failure_operation_id_state>);
static_assert(std::is_same_v<decltype(&templarity_v0_2_renderer_create),
                             templarity_v0_2_invocation_status(TEMPLARITY_V0_2_CALL *)(
                                 const templarity_v0_2_renderer_config *,
                                 templarity_v0_2_renderer **)>);
static_assert(std::is_same_v<decltype(&templarity_v0_2_renderer_render),
                             templarity_v0_2_invocation_status(TEMPLARITY_V0_2_CALL *)(
                                 templarity_v0_2_renderer *,
                                 const templarity_v0_2_render_request *,
                                 templarity_v0_2_result **,
                                 templarity_v0_2_logical_failure **)>);
static_assert(std::is_same_v<decltype(&templarity_v0_2_renderer_cancel),
                             templarity_v0_2_invocation_status(TEMPLARITY_V0_2_CALL *)(
                                 templarity_v0_2_renderer *, templarity_v0_2_byte_view)>);
static_assert(std::is_same_v<decltype(&templarity_v0_2_renderer_close),
                             templarity_v0_2_invocation_status(TEMPLARITY_V0_2_CALL *)(
                                 templarity_v0_2_renderer *)>);
static_assert(std::is_same_v<decltype(&templarity_v0_2_renderer_release),
                             templarity_v0_2_invocation_status(TEMPLARITY_V0_2_CALL *)(
                                 templarity_v0_2_renderer *)>);
static_assert(std::is_same_v<decltype(&templarity_v0_2_result_get_info),
                             templarity_v0_2_invocation_status(TEMPLARITY_V0_2_CALL *)(
                                 const templarity_v0_2_result *,
                                 templarity_v0_2_result_info *)>);
static_assert(std::is_same_v<decltype(&templarity_v0_2_result_release),
                             void(TEMPLARITY_V0_2_CALL *)(templarity_v0_2_result *)>);
static_assert(std::is_same_v<decltype(&templarity_v0_2_logical_failure_get_info),
                             templarity_v0_2_invocation_status(TEMPLARITY_V0_2_CALL *)(
                                 const templarity_v0_2_logical_failure *,
                                 templarity_v0_2_logical_failure_info *)>);
static_assert(std::is_same_v<decltype(&templarity_v0_2_logical_failure_release),
                             void(TEMPLARITY_V0_2_CALL *)(
                                 templarity_v0_2_logical_failure *)>);

int templarity_v0_2_cpp17_probe() {
    templarity_v0_2_render_request request{};
    request.struct_size = sizeof(request);
    request.abi_version = TEMPLARITY_V0_2_ABI_VERSION;
    request.template_kind = TEMPLARITY_V0_2_TEMPLATE_BUNDLE;
    request.add_generation_prompt = TEMPLARITY_V0_2_NULLABLE_BOOL_ABSENT;
    request.continuation = TEMPLARITY_V0_2_CONTINUATION_TRUE;
    request.track_generation = TEMPLARITY_V0_2_OPTIONAL_BOOL_FALSE;
    request.add_special_tokens = TEMPLARITY_V0_2_TRUE;
    request.fallback_policy = TEMPLARITY_V0_2_COMPARE_WITH_PYTHON;
    return static_cast<int>(request.abi_version);
}
