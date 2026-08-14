#include "templarity_v0_2_candidate.h"

#include <stddef.h>
#include <stdint.h>

_Static_assert(TEMPLARITY_V0_2_API_VERSION == UINT32_C(2), "API identity");
_Static_assert(TEMPLARITY_V0_2_ABI_VERSION == UINT32_C(2), "ABI identity");
_Static_assert(sizeof(templarity_v0_2_boolean) == sizeof(int32_t), "Boolean width");
_Static_assert(sizeof(templarity_v0_2_invocation_status) == sizeof(int32_t), "status width");
_Static_assert(sizeof(templarity_v0_2_failure_operation_id_state) == sizeof(int32_t),
               "failure operation-ID state width");
_Static_assert(sizeof(templarity_v0_2_logical_category) == sizeof(int32_t), "category width");
_Static_assert(sizeof(templarity_v0_2_logical_detail) == sizeof(int32_t), "detail width");
_Static_assert(sizeof(((templarity_v0_2_generation_span *)0)->start_byte) == sizeof(uint64_t),
               "span start width");
_Static_assert(sizeof(((templarity_v0_2_generation_span *)0)->end_byte) == sizeof(uint64_t),
               "span end width");
_Static_assert(offsetof(templarity_v0_2_render_request, operation_timeout_ms) >
                   offsetof(templarity_v0_2_render_request, tokenizer_identity),
               "request field order");

typedef templarity_v0_2_invocation_status(TEMPLARITY_V0_2_CALL *create_fn)(
    const templarity_v0_2_renderer_config *, templarity_v0_2_renderer **);
typedef templarity_v0_2_invocation_status(TEMPLARITY_V0_2_CALL *render_fn)(
    templarity_v0_2_renderer *, const templarity_v0_2_render_request *,
    templarity_v0_2_result **, templarity_v0_2_logical_failure **);
typedef templarity_v0_2_invocation_status(TEMPLARITY_V0_2_CALL *cancel_fn)(
    templarity_v0_2_renderer *, templarity_v0_2_byte_view);
typedef templarity_v0_2_invocation_status(TEMPLARITY_V0_2_CALL *renderer_fn)(
    templarity_v0_2_renderer *);
typedef templarity_v0_2_invocation_status(TEMPLARITY_V0_2_CALL *result_info_fn)(
    const templarity_v0_2_result *, templarity_v0_2_result_info *);
typedef void(TEMPLARITY_V0_2_CALL *result_release_fn)(templarity_v0_2_result *);
typedef templarity_v0_2_invocation_status(TEMPLARITY_V0_2_CALL *failure_info_fn)(
    const templarity_v0_2_logical_failure *, templarity_v0_2_logical_failure_info *);
typedef void(TEMPLARITY_V0_2_CALL *failure_release_fn)(templarity_v0_2_logical_failure *);

int templarity_v0_2_c11_probe(void) {
    templarity_v0_2_renderer_config config = {0};
    templarity_v0_2_render_request request = {0};
    templarity_v0_2_result_info result = {0};
    templarity_v0_2_logical_failure_info failure = {0};
    create_fn create = templarity_v0_2_renderer_create;
    render_fn render = templarity_v0_2_renderer_render;
    cancel_fn cancel = templarity_v0_2_renderer_cancel;
    renderer_fn close = templarity_v0_2_renderer_close;
    renderer_fn release = templarity_v0_2_renderer_release;
    result_info_fn get_result = templarity_v0_2_result_get_info;
    result_release_fn release_result = templarity_v0_2_result_release;
    failure_info_fn get_failure = templarity_v0_2_logical_failure_get_info;
    failure_release_fn release_failure = templarity_v0_2_logical_failure_release;

    config.struct_size = sizeof(config);
    config.abi_version = TEMPLARITY_V0_2_ABI_VERSION;
    config.managed_fallback_root.state = TEMPLARITY_V0_2_VIEW_ABSENT;
    request.struct_size = sizeof(request);
    request.abi_version = TEMPLARITY_V0_2_ABI_VERSION;
    request.template_kind = TEMPLARITY_V0_2_TEMPLATE_SINGLE;
    request.add_generation_prompt = TEMPLARITY_V0_2_NULLABLE_BOOL_NULL;
    request.continuation = TEMPLARITY_V0_2_CONTINUATION_FIELD;
    request.track_generation = TEMPLARITY_V0_2_OPTIONAL_BOOL_TRUE;
    request.add_special_tokens = TEMPLARITY_V0_2_FALSE;
    request.fallback_policy = TEMPLARITY_V0_2_NATIVE_ONLY;
    result.struct_size = sizeof(result);
    result.abi_version = TEMPLARITY_V0_2_ABI_VERSION;
    failure.struct_size = sizeof(failure);
    failure.abi_version = TEMPLARITY_V0_2_ABI_VERSION;
    failure.operation_id_state = TEMPLARITY_V0_2_FAILURE_OPERATION_ID_REJECTED;

    (void)create;
    (void)render;
    (void)cancel;
    (void)close;
    (void)release;
    (void)get_result;
    (void)release_result;
    (void)get_failure;
    (void)release_failure;
    return (int)(config.abi_version + request.abi_version + result.abi_version +
                 failure.abi_version);
}
