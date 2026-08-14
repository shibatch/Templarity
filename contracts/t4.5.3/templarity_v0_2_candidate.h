#ifndef TEMPLARITY_V0_2_CANDIDATE_H_INCLUDED
#define TEMPLARITY_V0_2_CANDIDATE_H_INCLUDED

/* Definition-only T4.5.3 candidate. No shipped library implements this header. */

#include <stddef.h>
#include <stdint.h>

#if defined(_WIN32)
#  if defined(TEMPLARITY_V0_2_SHARED_BUILD)
#    define TEMPLARITY_V0_2_API __declspec(dllexport)
#  elif defined(TEMPLARITY_V0_2_SHARED_USE)
#    define TEMPLARITY_V0_2_API __declspec(dllimport)
#  else
#    define TEMPLARITY_V0_2_API
#  endif
#  define TEMPLARITY_V0_2_CALL __cdecl
#elif defined(__GNUC__) && defined(TEMPLARITY_V0_2_SHARED_BUILD)
#  define TEMPLARITY_V0_2_API __attribute__((visibility("default")))
#  define TEMPLARITY_V0_2_CALL
#else
#  define TEMPLARITY_V0_2_API
#  define TEMPLARITY_V0_2_CALL
#endif

#ifdef __cplusplus
extern "C" {
#endif

#define TEMPLARITY_V0_2_API_VERSION UINT32_C(2)
#define TEMPLARITY_V0_2_ABI_VERSION UINT32_C(2)
#define TEMPLARITY_V0_2_MANAGED_FALLBACK_ROOT_MAX UINT64_C(4096)

typedef struct templarity_v0_2_renderer templarity_v0_2_renderer;
typedef struct templarity_v0_2_result templarity_v0_2_result;
typedef struct templarity_v0_2_logical_failure templarity_v0_2_logical_failure;

typedef struct templarity_v0_2_byte_view {
    const uint8_t *data;
    size_t size;
} templarity_v0_2_byte_view;

typedef struct templarity_v0_2_sha256 {
    uint8_t bytes[32];
} templarity_v0_2_sha256;

typedef int32_t templarity_v0_2_boolean;
enum {
    TEMPLARITY_V0_2_FALSE = 0,
    TEMPLARITY_V0_2_TRUE = 1
};

typedef int32_t templarity_v0_2_optional_view_state;
enum {
    TEMPLARITY_V0_2_VIEW_ABSENT = 0,
    TEMPLARITY_V0_2_VIEW_PRESENT = 1
};

typedef struct templarity_v0_2_optional_byte_view {
    templarity_v0_2_optional_view_state state;
    uint32_t reserved_zero;
    templarity_v0_2_byte_view value;
} templarity_v0_2_optional_byte_view;

typedef int32_t templarity_v0_2_template_kind;
enum {
    TEMPLARITY_V0_2_TEMPLATE_SINGLE = 1,
    TEMPLARITY_V0_2_TEMPLATE_BUNDLE = 2
};

typedef struct templarity_v0_2_template_member {
    templarity_v0_2_byte_view name;
    templarity_v0_2_byte_view source;
} templarity_v0_2_template_member;

typedef struct templarity_v0_2_template_member_view {
    const templarity_v0_2_template_member *data;
    size_t count;
} templarity_v0_2_template_member_view;

typedef int32_t templarity_v0_2_nullable_boolean;
enum {
    TEMPLARITY_V0_2_NULLABLE_BOOL_ABSENT = 0,
    TEMPLARITY_V0_2_NULLABLE_BOOL_NULL = 1,
    TEMPLARITY_V0_2_NULLABLE_BOOL_FALSE = 2,
    TEMPLARITY_V0_2_NULLABLE_BOOL_TRUE = 3
};

typedef int32_t templarity_v0_2_continuation_kind;
enum {
    TEMPLARITY_V0_2_CONTINUATION_ABSENT = 0,
    TEMPLARITY_V0_2_CONTINUATION_NULL = 1,
    TEMPLARITY_V0_2_CONTINUATION_FALSE = 2,
    TEMPLARITY_V0_2_CONTINUATION_TRUE = 3,
    TEMPLARITY_V0_2_CONTINUATION_FIELD = 4
};

typedef int32_t templarity_v0_2_optional_boolean;
enum {
    TEMPLARITY_V0_2_OPTIONAL_BOOL_ABSENT = 0,
    TEMPLARITY_V0_2_OPTIONAL_BOOL_FALSE = 1,
    TEMPLARITY_V0_2_OPTIONAL_BOOL_TRUE = 2
};

typedef int32_t templarity_v0_2_fallback_policy;
enum {
    TEMPLARITY_V0_2_NATIVE_ONLY = 1,
    TEMPLARITY_V0_2_ALLOW_PYTHON = 2,
    TEMPLARITY_V0_2_COMPARE_WITH_PYTHON = 3
};

typedef int32_t templarity_v0_2_backend;
enum {
    TEMPLARITY_V0_2_BACKEND_NATIVE = 1,
    TEMPLARITY_V0_2_BACKEND_PYTHON_FALLBACK = 2,
    TEMPLARITY_V0_2_BACKEND_COMPARED_NATIVE_AND_PYTHON = 3
};

typedef int32_t templarity_v0_2_failure_operation_id_state;
enum {
    TEMPLARITY_V0_2_FAILURE_OPERATION_ID_REJECTED = 0,
    TEMPLARITY_V0_2_FAILURE_OPERATION_ID_AVAILABLE = 1
};

typedef int32_t templarity_v0_2_invocation_status;
enum {
    TEMPLARITY_V0_2_INVOKE_OK = 0,
    TEMPLARITY_V0_2_INVOKE_LOGICAL_FAILURE = 1,
    TEMPLARITY_V0_2_INVOKE_NULL_POINTER = 2,
    TEMPLARITY_V0_2_INVOKE_INVALID_BYTE_VIEW = 3,
    TEMPLARITY_V0_2_INVOKE_INVALID_ARRAY_VIEW = 4,
    TEMPLARITY_V0_2_INVOKE_STRUCT_TOO_SMALL = 5,
    TEMPLARITY_V0_2_INVOKE_UNSUPPORTED_ABI_VERSION = 6,
    TEMPLARITY_V0_2_INVOKE_RESERVED_NONZERO = 7,
    TEMPLARITY_V0_2_INVOKE_UNKNOWN_ENUM = 8,
    TEMPLARITY_V0_2_INVOKE_OUT_OF_MEMORY = 9,
    TEMPLARITY_V0_2_INVOKE_RENDERER_CLOSING = 10,
    TEMPLARITY_V0_2_INVOKE_RENDERER_CLOSED = 11,
    TEMPLARITY_V0_2_INVOKE_OPERATION_ID_IN_USE = 12,
    TEMPLARITY_V0_2_INVOKE_OPERATION_NOT_FOUND = 13,
    TEMPLARITY_V0_2_INVOKE_INTERNAL_FAILURE = 14,
    TEMPLARITY_V0_2_INVOKE_INVALID_CONFIGURATION = 15,
    TEMPLARITY_V0_2_INVOKE_INVALID_OUTPUT_LOCATIONS = 16
};

typedef int32_t templarity_v0_2_logical_category;
enum {
    TEMPLARITY_V0_2_CATEGORY_INVALID_REQUEST = 0x0201,
    TEMPLARITY_V0_2_CATEGORY_TEMPLATE_SELECTION = 0x0202,
    TEMPLARITY_V0_2_CATEGORY_RESOURCE_LIMIT = 0x0203,
    TEMPLARITY_V0_2_CATEGORY_UNSUPPORTED_ENVIRONMENT = 0x0204,
    TEMPLARITY_V0_2_CATEGORY_TEMPLATE_SYNTAX = 0x0205,
    TEMPLARITY_V0_2_CATEGORY_UNDEFINED_USE = 0x0206,
    TEMPLARITY_V0_2_CATEGORY_TEMPLATE_CONTROLLED = 0x0207,
    TEMPLARITY_V0_2_CATEGORY_TEMPLATE_EVALUATION = 0x0208,
    TEMPLARITY_V0_2_CATEGORY_CONTINUATION_FAILURE = 0x0209,
    TEMPLARITY_V0_2_CATEGORY_DEADLINE_EXPIRED = 0x020a,
    TEMPLARITY_V0_2_CATEGORY_CANCELLED = 0x020b,
    TEMPLARITY_V0_2_CATEGORY_NATIVE_INELIGIBLE = 0x020c,
    TEMPLARITY_V0_2_CATEGORY_FALLBACK_DISABLED = 0x020d,
    TEMPLARITY_V0_2_CATEGORY_FALLBACK_UNAVAILABLE = 0x020e,
    TEMPLARITY_V0_2_CATEGORY_COMPARISON_MISMATCH = 0x020f,
    TEMPLARITY_V0_2_CATEGORY_INTERNAL_INVARIANT = 0x0210
};

typedef int32_t templarity_v0_2_logical_detail;
enum {
    TEMPLARITY_V0_2_DETAIL_INVALID_UTF8 = 0x1001,
    TEMPLARITY_V0_2_DETAIL_BOM_NOT_PERMITTED = 0x1002,
    TEMPLARITY_V0_2_DETAIL_EMBEDDED_NUL = 0x1003,
    TEMPLARITY_V0_2_DETAIL_JSON_SYNTAX = 0x1004,
    TEMPLARITY_V0_2_DETAIL_DUPLICATE_MEMBER = 0x1005,
    TEMPLARITY_V0_2_DETAIL_INVALID_NUMBER = 0x1006,
    TEMPLARITY_V0_2_DETAIL_SCHEMA_VIOLATION = 0x1007,
    TEMPLARITY_V0_2_DETAIL_SEMANTIC_VIOLATION = 0x1008,
    TEMPLARITY_V0_2_DETAIL_INVALID_BUNDLE = 0x1101,
    TEMPLARITY_V0_2_DETAIL_DUPLICATE_TEMPLATE_NAME = 0x1102,
    TEMPLARITY_V0_2_DETAIL_SELECTED_MEMBER_MISSING = 0x1103,
    TEMPLARITY_V0_2_DETAIL_CHECKED_OVERFLOW = 0x1201,
    TEMPLARITY_V0_2_DETAIL_RAW_CONTEXT_JSON = 0x1202,
    TEMPLARITY_V0_2_DETAIL_JSON_DEPTH = 0x1203,
    TEMPLARITY_V0_2_DETAIL_JSON_NODES = 0x1204,
    TEMPLARITY_V0_2_DETAIL_OBJECT_MEMBERS = 0x1205,
    TEMPLARITY_V0_2_DETAIL_OBJECT_MEMBERS_TOTAL = 0x1206,
    TEMPLARITY_V0_2_DETAIL_ARRAY_ITEMS = 0x1207,
    TEMPLARITY_V0_2_DETAIL_ARRAY_ITEMS_TOTAL = 0x1208,
    TEMPLARITY_V0_2_DETAIL_OBJECT_KEY = 0x1209,
    TEMPLARITY_V0_2_DETAIL_STRING_VALUE = 0x120a,
    TEMPLARITY_V0_2_DETAIL_NUMBER_TOKEN = 0x120b,
    TEMPLARITY_V0_2_DETAIL_OPERATION_ID = 0x120c,
    TEMPLARITY_V0_2_DETAIL_TOKENIZER_IDENTITY = 0x120d,
    TEMPLARITY_V0_2_DETAIL_CONTINUATION_FIELD_NAME = 0x120e,
    TEMPLARITY_V0_2_DETAIL_TEMPLATE_SOURCE = 0x120f,
    TEMPLARITY_V0_2_DETAIL_TEMPLATE_MEMBER_NAME = 0x1210,
    TEMPLARITY_V0_2_DETAIL_TEMPLATE_MEMBERS = 0x1211,
    TEMPLARITY_V0_2_DETAIL_TEMPLATE_SOURCES_TOTAL = 0x1212,
    TEMPLARITY_V0_2_DETAIL_TEMPLATE_AST_NODES = 0x1213,
    TEMPLARITY_V0_2_DETAIL_INCLUDE_INHERITANCE_DEPTH = 0x1214,
    TEMPLARITY_V0_2_DETAIL_INCLUDE_CYCLE = 0x1215,
    TEMPLARITY_V0_2_DETAIL_LOOP_ITERATIONS = 0x1216,
    TEMPLARITY_V0_2_DETAIL_RANGE_ITEMS = 0x1217,
    TEMPLARITY_V0_2_DETAIL_MACRO_TEMPLATE_RECURSION = 0x1218,
    TEMPLARITY_V0_2_DETAIL_GENERATION_REGIONS = 0x1219,
    TEMPLARITY_V0_2_DETAIL_RENDERED_UTF8 = 0x121a,
    TEMPLARITY_V0_2_DETAIL_DIAGNOSTIC_UTF8 = 0x121b,
    TEMPLARITY_V0_2_DETAIL_OPERATION_TIMEOUT_MAXIMUM = 0x121c,
    TEMPLARITY_V0_2_DETAIL_UNSUPPORTED_GLOBAL = 0x1301,
    TEMPLARITY_V0_2_DETAIL_UNSUPPORTED_FILTER = 0x1302,
    TEMPLARITY_V0_2_DETAIL_UNSUPPORTED_TEST = 0x1303,
    TEMPLARITY_V0_2_DETAIL_UNSUPPORTED_EXTENSION = 0x1304,
    TEMPLARITY_V0_2_DETAIL_RANDOM_UNAVAILABLE = 0x1305,
    TEMPLARITY_V0_2_DETAIL_LIPSUM_UNAVAILABLE = 0x1306,
    TEMPLARITY_V0_2_DETAIL_TIME_HELPER_UNAVAILABLE = 0x1307,
    TEMPLARITY_V0_2_DETAIL_UNSAFE_ACCESS = 0x1308,
    TEMPLARITY_V0_2_DETAIL_INVALID_SYNTAX = 0x1401,
    TEMPLARITY_V0_2_DETAIL_UNDEFINED_OPERATION = 0x1501,
    TEMPLARITY_V0_2_DETAIL_RAISED_BY_TEMPLATE = 0x1601,
    TEMPLARITY_V0_2_DETAIL_INVALID_OPERATION = 0x1701,
    TEMPLARITY_V0_2_DETAIL_CONFLICT_WITH_GENERATION_PROMPT = 0x1801,
    TEMPLARITY_V0_2_DETAIL_CONFLICT_WITH_GENERATION_TRACKING = 0x1802,
    TEMPLARITY_V0_2_DETAIL_FINAL_MESSAGE_MISSING = 0x1803,
    TEMPLARITY_V0_2_DETAIL_SELECTED_FIELD_MISSING = 0x1804,
    TEMPLARITY_V0_2_DETAIL_SELECTED_FIELD_NOT_REFERENCED = 0x1805,
    TEMPLARITY_V0_2_DETAIL_STRUCTURED_TEXT_MISSING = 0x1806,
    TEMPLARITY_V0_2_DETAIL_FINAL_VALUE_NOT_RENDERED = 0x1807,
    TEMPLARITY_V0_2_DETAIL_ALREADY_EXPIRED = 0x1901,
    TEMPLARITY_V0_2_DETAIL_EXPIRED_DURING_OPERATION = 0x1902,
    TEMPLARITY_V0_2_DETAIL_EXACT_BOUNDARY = 0x1903,
    TEMPLARITY_V0_2_DETAIL_HOST_CANCELLATION = 0x1a01,
    TEMPLARITY_V0_2_DETAIL_EXACT_TEMPLATE_NOT_ELIGIBLE = 0x1b01,
    TEMPLARITY_V0_2_DETAIL_DISABLED_BY_POLICY = 0x1c01,
    TEMPLARITY_V0_2_DETAIL_QUALIFIED_FALLBACK_UNAVAILABLE = 0x1d01,
    TEMPLARITY_V0_2_DETAIL_SUCCESS_MISMATCH = 0x1e01,
    TEMPLARITY_V0_2_DETAIL_ERROR_MISMATCH = 0x1e02,
    TEMPLARITY_V0_2_DETAIL_SUCCESS_ERROR_MISMATCH = 0x1e03,
    TEMPLARITY_V0_2_DETAIL_INVARIANT_VIOLATION = 0x1f01
};

typedef struct templarity_v0_2_renderer_config {
    size_t struct_size;
    uint32_t abi_version;
    uint32_t reserved_zero;
    templarity_v0_2_optional_byte_view managed_fallback_root;
    uint64_t reserved_zero_2[4];
} templarity_v0_2_renderer_config;

typedef struct templarity_v0_2_render_request {
    size_t struct_size;
    uint32_t abi_version;
    uint32_t reserved_zero;
    templarity_v0_2_byte_view operation_id;
    templarity_v0_2_template_kind template_kind;
    uint32_t reserved_zero_2;
    templarity_v0_2_byte_view template_source;
    templarity_v0_2_template_member_view template_members;
    templarity_v0_2_byte_view selected_template_name;
    templarity_v0_2_byte_view context_json;
    templarity_v0_2_nullable_boolean add_generation_prompt;
    templarity_v0_2_continuation_kind continuation;
    templarity_v0_2_optional_boolean track_generation;
    templarity_v0_2_boolean add_special_tokens;
    templarity_v0_2_fallback_policy fallback_policy;
    uint32_t reserved_zero_3;
    templarity_v0_2_byte_view continuation_field_name;
    templarity_v0_2_byte_view tokenizer_identity;
    uint64_t operation_timeout_ms;
    uint64_t reserved_zero_4[4];
} templarity_v0_2_render_request;

typedef struct templarity_v0_2_generation_span {
    uint64_t start_byte;
    uint64_t end_byte;
} templarity_v0_2_generation_span;

typedef struct templarity_v0_2_generation_span_view {
    const templarity_v0_2_generation_span *data;
    size_t count;
} templarity_v0_2_generation_span_view;

typedef struct templarity_v0_2_result_info {
    size_t struct_size;
    uint32_t abi_version;
    uint32_t reserved_zero;
    templarity_v0_2_byte_view operation_id;
    templarity_v0_2_byte_view rendered_utf8;
    templarity_v0_2_template_kind template_kind;
    templarity_v0_2_backend backend;
    templarity_v0_2_optional_byte_view selected_template_name;
    templarity_v0_2_sha256 selected_source_sha256;
    templarity_v0_2_generation_span_view generation_spans;
    templarity_v0_2_byte_view tokenizer_identity;
    templarity_v0_2_boolean add_special_tokens;
    uint32_t reserved_zero_2;
    templarity_v0_2_sha256 rendered_sha256;
    uint64_t reserved_zero_3[4];
} templarity_v0_2_result_info;

typedef struct templarity_v0_2_logical_failure_info {
    size_t struct_size;
    uint32_t abi_version;
    uint32_t reserved_zero;
    templarity_v0_2_failure_operation_id_state operation_id_state;
    uint32_t reserved_zero_2;
    templarity_v0_2_byte_view operation_id;
    templarity_v0_2_logical_category category;
    templarity_v0_2_logical_detail detail;
    templarity_v0_2_optional_byte_view diagnostic;
    uint64_t reserved_zero_3[4];
} templarity_v0_2_logical_failure_info;

TEMPLARITY_V0_2_API templarity_v0_2_invocation_status TEMPLARITY_V0_2_CALL
templarity_v0_2_renderer_create(const templarity_v0_2_renderer_config *config,
                                templarity_v0_2_renderer **out_renderer);

TEMPLARITY_V0_2_API templarity_v0_2_invocation_status TEMPLARITY_V0_2_CALL
templarity_v0_2_renderer_render(templarity_v0_2_renderer *renderer,
                                const templarity_v0_2_render_request *request,
                                templarity_v0_2_result **out_result,
                                templarity_v0_2_logical_failure **out_failure);

TEMPLARITY_V0_2_API templarity_v0_2_invocation_status TEMPLARITY_V0_2_CALL
templarity_v0_2_renderer_cancel(templarity_v0_2_renderer *renderer,
                                templarity_v0_2_byte_view operation_id);

TEMPLARITY_V0_2_API templarity_v0_2_invocation_status TEMPLARITY_V0_2_CALL
templarity_v0_2_renderer_close(templarity_v0_2_renderer *renderer);

TEMPLARITY_V0_2_API templarity_v0_2_invocation_status TEMPLARITY_V0_2_CALL
templarity_v0_2_renderer_release(templarity_v0_2_renderer *renderer);

TEMPLARITY_V0_2_API templarity_v0_2_invocation_status TEMPLARITY_V0_2_CALL
templarity_v0_2_result_get_info(const templarity_v0_2_result *result,
                                templarity_v0_2_result_info *out_info);

TEMPLARITY_V0_2_API void TEMPLARITY_V0_2_CALL
templarity_v0_2_result_release(templarity_v0_2_result *result);

TEMPLARITY_V0_2_API templarity_v0_2_invocation_status TEMPLARITY_V0_2_CALL
templarity_v0_2_logical_failure_get_info(
    const templarity_v0_2_logical_failure *failure,
    templarity_v0_2_logical_failure_info *out_info);

TEMPLARITY_V0_2_API void TEMPLARITY_V0_2_CALL
templarity_v0_2_logical_failure_release(templarity_v0_2_logical_failure *failure);

#ifdef __cplusplus
}
#endif

#endif
