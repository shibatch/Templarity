#ifndef TEMPLARITY_TEMPLARITY_H_INCLUDED
#define TEMPLARITY_TEMPLARITY_H_INCLUDED

#include <stddef.h>
#include <stdint.h>

#if defined(_WIN32)
#  if defined(TEMPLARITY_SHARED_BUILD)
#    define TEMPLARITY_API __declspec(dllexport)
#  elif defined(TEMPLARITY_SHARED_USE)
#    define TEMPLARITY_API __declspec(dllimport)
#  else
#    define TEMPLARITY_API
#  endif
#  define TEMPLARITY_CALL __cdecl
#elif defined(__GNUC__) && defined(TEMPLARITY_SHARED_BUILD)
#  define TEMPLARITY_API __attribute__((visibility("default")))
#  define TEMPLARITY_CALL
#else
#  define TEMPLARITY_API
#  define TEMPLARITY_CALL
#endif

#ifdef __cplusplus
extern "C" {
#endif

#define TEMPLARITY_API_VERSION UINT32_C(1)
#define TEMPLARITY_ABI_VERSION UINT32_C(1)
#define TEMPLARITY_CAPABILITY_ALL_KNOWN UINT64_C(0x003fffff)

typedef struct templarity_renderer templarity_renderer;
typedef struct templarity_render_result templarity_render_result;
typedef struct templarity_error templarity_error;
typedef struct templarity_fallback_requirements templarity_fallback_requirements;
typedef struct templarity_fallback_snapshot templarity_fallback_snapshot;

typedef struct templarity_string_view {
    const char *data;
    size_t size;
} templarity_string_view;

typedef int32_t templarity_presence;
enum {
    TEMPLARITY_PRESENCE_ABSENT = 0,
    TEMPLARITY_PRESENCE_NULL = 1,
    TEMPLARITY_PRESENCE_VALUE = 2
};

typedef struct templarity_optional_string {
    templarity_presence presence;
    uint32_t reserved_zero;
    templarity_string_view value;
} templarity_optional_string;

typedef int32_t templarity_information_state;
enum {
    TEMPLARITY_INFORMATION_NOT_APPLICABLE = 0,
    TEMPLARITY_INFORMATION_UNKNOWN = 1,
    TEMPLARITY_INFORMATION_AVAILABLE = 2
};

typedef struct templarity_information_string {
    templarity_information_state state;
    uint32_t reserved_zero;
    templarity_string_view value;
} templarity_information_string;

typedef int32_t templarity_status_code;
enum {
    TEMPLARITY_STATUS_OK = 0,
    TEMPLARITY_STATUS_INVALID_ARGUMENT = 1,
    TEMPLARITY_STATUS_INVALID_UTF8 = 2,
    TEMPLARITY_STATUS_INVALID_REQUEST = 3,
    TEMPLARITY_STATUS_RESOURCE_LIMIT = 4,
    TEMPLARITY_STATUS_UNSUPPORTED_PROFILE = 5,
    TEMPLARITY_STATUS_UNSUPPORTED_TEMPLATE = 6,
    TEMPLARITY_STATUS_UNSUPPORTED_NORMALIZER = 7,
    TEMPLARITY_STATUS_UNSUPPORTED_PROCESSOR = 8,
    TEMPLARITY_STATUS_UNSUPPORTED_CAPABILITY = 9,
    TEMPLARITY_STATUS_MISSING_TEMPLATE = 10,
    TEMPLARITY_STATUS_AMBIGUOUS_TEMPLATE = 11,
    TEMPLARITY_STATUS_MISSING_VARIABLE = 12,
    TEMPLARITY_STATUS_NATIVE_FORMATTER_FAILURE = 13,
    TEMPLARITY_STATUS_FALLBACK_DISABLED = 14,
    TEMPLARITY_STATUS_FALLBACK_UNAVAILABLE = 15,
    TEMPLARITY_STATUS_TEMPLATE_FAILURE = 16,
    TEMPLARITY_STATUS_WORKER_FAILURE = 17,
    TEMPLARITY_STATUS_INCOMPATIBLE_REGISTRY = 18,
    TEMPLARITY_STATUS_QUEUE_SATURATED = 19,
    TEMPLARITY_STATUS_RENDERER_CLOSED = 20,
    TEMPLARITY_STATUS_CONFORMANCE_MISMATCH = 21,
    TEMPLARITY_STATUS_OUT_OF_MEMORY = 22,
    TEMPLARITY_STATUS_INTERNAL_FAILURE = 23
};

typedef int32_t templarity_detail_code;
enum {
    TEMPLARITY_DETAIL_NONE = 0,
    TEMPLARITY_DETAIL_NULL_POINTER = 1,
    TEMPLARITY_DETAIL_STRUCT_TOO_SMALL = 2,
    TEMPLARITY_DETAIL_UNSUPPORTED_ABI_VERSION = 3,
    TEMPLARITY_DETAIL_UNKNOWN_ENUM = 4,
    TEMPLARITY_DETAIL_RESERVED_NONZERO = 5,
    TEMPLARITY_DETAIL_INVALID_STRING_VIEW = 6,
    TEMPLARITY_DETAIL_UNKNOWN_CAPABILITY_BITS = 7,
    TEMPLARITY_DETAIL_INVALID_LIMIT_CONFIGURATION = 8,
    TEMPLARITY_DETAIL_INVALID_UTF8 = 19,
    TEMPLARITY_DETAIL_JSON_SYNTAX = 20,
    TEMPLARITY_DETAIL_JSON_DUPLICATE_KEY = 21,
    TEMPLARITY_DETAIL_JSON_LEXICAL_NUMBER = 22,
    TEMPLARITY_DETAIL_JSON_NUMBER_RANGE = 23,
    TEMPLARITY_DETAIL_REQUEST_SCHEMA = 24,
    TEMPLARITY_DETAIL_REQUEST_SEMANTIC = 25,
    TEMPLARITY_DETAIL_TEMPLATE_MISSING_DEFAULT = 40,
    TEMPLARITY_DETAIL_TEMPLATE_MISSING_NAMED = 41,
    TEMPLARITY_DETAIL_TEMPLATE_AMBIGUOUS = 42,
    TEMPLARITY_DETAIL_TEMPLATE_UNSUPPORTED_SYNTAX = 43,
    TEMPLARITY_DETAIL_TEMPLATE_MISSING_VARIABLE = 44,
    TEMPLARITY_DETAIL_NATIVE_INVARIANT = 45,
    TEMPLARITY_DETAIL_UNSUPPORTED_PROFILE = 60,
    TEMPLARITY_DETAIL_UNSUPPORTED_TEMPLATE = 61,
    TEMPLARITY_DETAIL_UNSUPPORTED_NORMALIZER = 62,
    TEMPLARITY_DETAIL_UNSUPPORTED_PROCESSOR = 63,
    TEMPLARITY_DETAIL_UNSUPPORTED_CAPABILITIES = 64,
    TEMPLARITY_DETAIL_FALLBACK_DISABLED = 80,
    TEMPLARITY_DETAIL_WORKER_NOT_CONFIGURED = 81,
    TEMPLARITY_DETAIL_WORKER_NOT_INSTALLED = 82,
    TEMPLARITY_DETAIL_WORKER_START_FAILED = 83,
    TEMPLARITY_DETAIL_WORKER_HANDSHAKE_FAILED = 84,
    TEMPLARITY_DETAIL_WORKER_INCOMPATIBLE_PROTOCOL = 85,
    TEMPLARITY_DETAIL_WORKER_LOST = 86,
    TEMPLARITY_DETAIL_WORKER_INVALID_RESPONSE = 87,
    TEMPLARITY_DETAIL_WORKER_TIMEOUT = 88,
    TEMPLARITY_DETAIL_WORKER_GENERAL_FAILURE = 89,
    TEMPLARITY_DETAIL_WORKER_QUEUE_SATURATED = 90,
    TEMPLARITY_DETAIL_RENDER_CONCURRENCY_SATURATED = 91,
    TEMPLARITY_DETAIL_RENDERER_CLOSING = 100,
    TEMPLARITY_DETAIL_RENDERER_CLOSED = 101,
    TEMPLARITY_DETAIL_REGISTRY_SOURCE = 110,
    TEMPLARITY_DETAIL_REGISTRY_DIGEST = 111,
    TEMPLARITY_DETAIL_REGISTRY_SEMANTICS = 112,
    TEMPLARITY_DETAIL_COMPARE_RESULT_MISMATCH = 120,
    TEMPLARITY_DETAIL_COMPARE_ERROR_MISMATCH = 121,
    TEMPLARITY_DETAIL_OUT_OF_MEMORY = 130,
    TEMPLARITY_DETAIL_INTERNAL_INVARIANT = 140,
    TEMPLARITY_DETAIL_LIMIT_REQUEST_JSON = 1000,
    TEMPLARITY_DETAIL_LIMIT_JSON_NESTING = 1001,
    TEMPLARITY_DETAIL_LIMIT_JSON_NODES = 1002,
    TEMPLARITY_DETAIL_LIMIT_TEMPLATES = 1003,
    TEMPLARITY_DETAIL_LIMIT_TEMPLATE_NAME = 1004,
    TEMPLARITY_DETAIL_LIMIT_TEMPLATE_SOURCE = 1005,
    TEMPLARITY_DETAIL_LIMIT_TEMPLATE_SOURCES_TOTAL = 1006,
    TEMPLARITY_DETAIL_LIMIT_MESSAGES = 1007,
    TEMPLARITY_DETAIL_LIMIT_ROLE = 1008,
    TEMPLARITY_DETAIL_LIMIT_CONTENT_BLOCKS_PER_MESSAGE = 1009,
    TEMPLARITY_DETAIL_LIMIT_CONTENT_BLOCKS_TOTAL = 1010,
    TEMPLARITY_DETAIL_LIMIT_TEXT_OR_REASONING_VALUE = 1011,
    TEMPLARITY_DETAIL_LIMIT_TEXT_VALUES_TOTAL = 1012,
    TEMPLARITY_DETAIL_LIMIT_REASONING_VALUES_TOTAL = 1013,
    TEMPLARITY_DETAIL_LIMIT_TOOL_DEFINITIONS = 1014,
    TEMPLARITY_DETAIL_LIMIT_TOOL_CALLS = 1015,
    TEMPLARITY_DETAIL_LIMIT_TOOL_RESULTS = 1016,
    TEMPLARITY_DETAIL_LIMIT_TOOL_OR_FUNCTION_NAME = 1017,
    TEMPLARITY_DETAIL_LIMIT_TOOL_CALL_ID = 1018,
    TEMPLARITY_DETAIL_LIMIT_TOOL_DEFINITIONS_AND_ARGUMENTS = 1019,
    TEMPLARITY_DETAIL_LIMIT_DOCUMENTS = 1020,
    TEMPLARITY_DETAIL_LIMIT_DOCUMENTS_RAW_SLICE = 1021,
    TEMPLARITY_DETAIL_LIMIT_ORDERED_OBJECT_MEMBERS = 1022,
    TEMPLARITY_DETAIL_LIMIT_ORDERED_OBJECT_KEY = 1023,
    TEMPLARITY_DETAIL_LIMIT_MEDIA_BLOCKS = 1024,
    TEMPLARITY_DETAIL_LIMIT_MEDIA_ID = 1025,
    TEMPLARITY_DETAIL_LIMIT_MEDIA_METADATA = 1026,
    TEMPLARITY_DETAIL_LIMIT_SPECIAL_TOKENS = 1027,
    TEMPLARITY_DETAIL_LIMIT_SPECIAL_TOKEN_NAME = 1028,
    TEMPLARITY_DETAIL_LIMIT_SPECIAL_TOKEN_VALUE = 1029,
    TEMPLARITY_DETAIL_LIMIT_SPECIAL_TOKEN_VALUES_TOTAL = 1030,
    TEMPLARITY_DETAIL_LIMIT_BUILT_IN_TOOLS = 1031,
    TEMPLARITY_DETAIL_LIMIT_OPTION_NON_IDENTITY_STRING = 1032,
    TEMPLARITY_DETAIL_LIMIT_PROFILE_OR_AUTHENTICATED_IDENTITY = 1033,
    TEMPLARITY_DETAIL_LIMIT_RENDERED_UTF8 = 1034,
    TEMPLARITY_DETAIL_LIMIT_MEDIA_ANNOTATIONS = 1035,
    TEMPLARITY_DETAIL_LIMIT_EMITTED_MEDIA_LITERAL = 1036,
    TEMPLARITY_DETAIL_LIMIT_MEDIA_REQUIRED_METADATA_NAMES = 1037,
    TEMPLARITY_DETAIL_LIMIT_MEDIA_REQUIRED_METADATA_NAME = 1038,
    TEMPLARITY_DETAIL_LIMIT_FIXED_MEDIA_EXPANSION_COUNT = 1039,
    TEMPLARITY_DETAIL_LIMIT_MEDIA_COUNT_VALIDATION_RULE = 1040,
    TEMPLARITY_DETAIL_LIMIT_TOKENIZER_MODE = 1041,
    TEMPLARITY_DETAIL_LIMIT_LOGICAL_CAPABILITY_SET = 1042,
    TEMPLARITY_DETAIL_LIMIT_CANONICALIZER_VERSION = 1043,
    TEMPLARITY_DETAIL_LIMIT_RESULT_METADATA = 1044,
    TEMPLARITY_DETAIL_LIMIT_CONCURRENT_RENDERS = 1045,
    TEMPLARITY_DETAIL_LIMIT_QUEUED_WORKER_REQUESTS = 1046
};

typedef int32_t templarity_fallback_policy;
enum {
    TEMPLARITY_FALLBACK_NATIVE_ONLY = 1,
    TEMPLARITY_FALLBACK_ALLOW_PYTHON = 2,
    TEMPLARITY_FALLBACK_COMPARE_WITH_PYTHON = 3
};

typedef int32_t templarity_backend;
enum {
    TEMPLARITY_BACKEND_NONE = 0,
    TEMPLARITY_BACKEND_NATIVE = 1,
    TEMPLARITY_BACKEND_PYTHON = 2
};

typedef int32_t templarity_worker_discovery;
enum {
    TEMPLARITY_WORKER_DISABLED = 0,
    TEMPLARITY_WORKER_PACKAGE_RELATIVE = 1,
    TEMPLARITY_WORKER_EXPLICIT_EXECUTABLE = 2
};

typedef int32_t templarity_registry_source;
enum {
    TEMPLARITY_REGISTRY_PROJECT_DEFAULT = 0,
    TEMPLARITY_REGISTRY_EMBEDDED = 1,
    TEMPLARITY_REGISTRY_EXTERNAL = 2
};

typedef int32_t templarity_renderer_state;
enum {
    TEMPLARITY_RENDERER_OPEN = 0,
    TEMPLARITY_RENDERER_CLOSING = 1,
    TEMPLARITY_RENDERER_CLOSED = 2
};

typedef int32_t templarity_fallback_state;
enum {
    TEMPLARITY_FALLBACK_STATE_UNKNOWN = 0,
    TEMPLARITY_FALLBACK_STATE_DISABLED = 1,
    TEMPLARITY_FALLBACK_STATE_NOT_CONFIGURED = 2,
    TEMPLARITY_FALLBACK_STATE_NOT_INSTALLED = 3,
    TEMPLARITY_FALLBACK_STATE_START_FAILED = 4,
    TEMPLARITY_FALLBACK_STATE_HANDSHAKE_FAILED = 5,
    TEMPLARITY_FALLBACK_STATE_INCOMPATIBLE_PROTOCOL = 6,
    TEMPLARITY_FALLBACK_STATE_UNSUPPORTED_PROFILE = 7,
    TEMPLARITY_FALLBACK_STATE_UNSUPPORTED_NORMALIZER = 8,
    TEMPLARITY_FALLBACK_STATE_UNSUPPORTED_PROCESSOR = 9,
    TEMPLARITY_FALLBACK_STATE_UNSUPPORTED_CAPABILITIES = 10,
    TEMPLARITY_FALLBACK_STATE_READY = 11,
    TEMPLARITY_FALLBACK_STATE_WORKER_LOST = 12
};

#define TEMPLARITY_CAPABILITY_STRING_CONTENT             (UINT64_C(1) << 0)
#define TEMPLARITY_CAPABILITY_NULL_CONTENT               (UINT64_C(1) << 1)
#define TEMPLARITY_CAPABILITY_STRUCTURED_CONTENT         (UINT64_C(1) << 2)
#define TEMPLARITY_CAPABILITY_SYSTEM                     (UINT64_C(1) << 3)
#define TEMPLARITY_CAPABILITY_DEVELOPER                  (UINT64_C(1) << 4)
#define TEMPLARITY_CAPABILITY_GENERATION_PROMPT          (UINT64_C(1) << 5)
#define TEMPLARITY_CAPABILITY_CONTINUE_FINAL_MESSAGE     (UINT64_C(1) << 6)
#define TEMPLARITY_CAPABILITY_THINKING_INPUT             (UINT64_C(1) << 7)
#define TEMPLARITY_CAPABILITY_THINKING_OPTION            (UINT64_C(1) << 8)
#define TEMPLARITY_CAPABILITY_REASONING_EFFORT           (UINT64_C(1) << 9)
#define TEMPLARITY_CAPABILITY_MODEL_IDENTITY             (UINT64_C(1) << 10)
#define TEMPLARITY_CAPABILITY_TOOL_DEFINITIONS           (UINT64_C(1) << 11)
#define TEMPLARITY_CAPABILITY_TOOL_CALLS                 (UINT64_C(1) << 12)
#define TEMPLARITY_CAPABILITY_TOOL_RESULTS               (UINT64_C(1) << 13)
#define TEMPLARITY_CAPABILITY_DOCUMENTS                  (UINT64_C(1) << 14)
#define TEMPLARITY_CAPABILITY_IMAGE_PLACEHOLDER          (UINT64_C(1) << 15)
#define TEMPLARITY_CAPABILITY_VIDEO_PLACEHOLDER          (UINT64_C(1) << 16)
#define TEMPLARITY_CAPABILITY_AUDIO_PLACEHOLDER          (UINT64_C(1) << 17)
#define TEMPLARITY_CAPABILITY_ENVIRONMENT_DATE           (UINT64_C(1) << 18)
#define TEMPLARITY_CAPABILITY_ORDERED_OBJECT_OBSERVATION (UINT64_C(1) << 19)
#define TEMPLARITY_CAPABILITY_RESPONSE_CONTRACT          (UINT64_C(1) << 20)
#define TEMPLARITY_CAPABILITY_BUILT_IN_TOOLS             (UINT64_C(1) << 21)

typedef struct templarity_limits_v1 {
    size_t struct_size;
    uint32_t abi_version;
    uint32_t reserved_zero;
    uint64_t request_json;
    uint64_t json_nesting;
    uint64_t json_nodes;
    uint64_t templates;
    uint64_t template_name;
    uint64_t template_source;
    uint64_t template_sources_total;
    uint64_t messages;
    uint64_t role;
    uint64_t content_blocks_per_message;
    uint64_t content_blocks_total;
    uint64_t text_or_reasoning_value;
    uint64_t text_values_total;
    uint64_t reasoning_values_total;
    uint64_t tool_definitions;
    uint64_t tool_calls;
    uint64_t tool_results;
    uint64_t tool_or_function_name;
    uint64_t tool_call_id;
    uint64_t tool_definitions_and_arguments;
    uint64_t documents;
    uint64_t documents_raw_slice;
    uint64_t ordered_object_members;
    uint64_t ordered_object_key;
    uint64_t media_blocks;
    uint64_t media_id;
    uint64_t media_metadata;
    uint64_t special_tokens;
    uint64_t special_token_name;
    uint64_t special_token_value;
    uint64_t special_token_values_total;
    uint64_t built_in_tools;
    uint64_t option_non_identity_string;
    uint64_t profile_or_authenticated_identity;
    uint64_t rendered_utf8;
    uint64_t media_annotations;
    uint64_t emitted_media_literal;
    uint64_t media_required_metadata_names;
    uint64_t media_required_metadata_name;
    uint64_t fixed_media_expansion_count;
    uint64_t media_count_validation_rule;
    uint64_t tokenizer_mode;
    uint64_t logical_capability_set;
    uint64_t canonicalizer_version;
    uint64_t result_metadata;
    uint64_t concurrent_renders;
    uint64_t queued_worker_requests;
    uint64_t worker_startup_timeout_ms;
    uint64_t worker_handshake_timeout_ms;
    uint64_t worker_render_timeout_ms;
    uint64_t worker_shutdown_timeout_ms;
    uint64_t worker_frame_payload_bytes;
    uint64_t diagnostic_bytes;
    uint64_t retained_availability_observations;
} templarity_limits_v1;

typedef struct templarity_renderer_config {
    size_t struct_size;
    uint32_t abi_version;
    uint32_t reserved_zero;
    templarity_fallback_policy default_fallback_policy;
    templarity_worker_discovery worker_discovery;
    templarity_registry_source registry_source;
    uint32_t reserved_zero_2;
    templarity_string_view external_registry_path;
    templarity_string_view external_registry_sha256;
    templarity_string_view worker_executable;
    templarity_limits_v1 limits;
} templarity_renderer_config;

typedef struct templarity_render_request {
    size_t struct_size;
    uint32_t abi_version;
    uint32_t reserved_zero;
    templarity_string_view request_json;
    templarity_string_view compatibility_profile;
    templarity_fallback_policy fallback_policy;
    uint32_t reserved_zero_2;
} templarity_render_request;

typedef struct templarity_requirements_info {
    size_t struct_size;
    uint32_t abi_version;
    uint32_t reserved_zero;
    templarity_string_view compatibility_profile;
    templarity_string_view render_input_normalizer_identity;
    templarity_optional_string processor_identity;
    uint64_t required_capability_bits;
} templarity_requirements_info;

typedef struct templarity_render_result_info {
    size_t struct_size;
    uint32_t abi_version;
    uint32_t reserved_zero;
    templarity_backend backend;
    uint32_t reserved_zero_2;
    uint64_t required_capability_bits;
    uint64_t exercised_capability_bits;
    templarity_string_view rendered_utf8;
    templarity_optional_string selected_template_name;
    templarity_string_view raw_hash;
    templarity_optional_string canonical_hash;
    templarity_optional_string canonicalizer_version;
    templarity_string_view compatibility_profile;
    templarity_string_view render_input_normalizer_identity;
    templarity_optional_string registry_semantic_identity;
    templarity_optional_string registry_entry_identity;
    templarity_optional_string native_formatter_identity;
    templarity_optional_string response_contract_identity;
    templarity_string_view tokenization_contract_json;
} templarity_render_result_info;

typedef struct templarity_fallback_info {
    size_t struct_size;
    uint32_t abi_version;
    uint32_t reserved_zero;
    templarity_fallback_state state;
    uint32_t reserved_zero_2;
    uint64_t observation_generation;
    templarity_information_string worker_session_identity;
    templarity_information_string worker_protocol_identity;
    templarity_information_string worker_implementation_identity;
    templarity_information_string reference_environment_identity;
    templarity_string_view diagnostic;
} templarity_fallback_info;

typedef struct templarity_error_info {
    size_t struct_size;
    uint32_t abi_version;
    uint32_t reserved_zero;
    templarity_status_code status;
    templarity_detail_code detail;
    templarity_fallback_state fallback_state;
    uint32_t has_fallback_requirements;
    const templarity_fallback_requirements *fallback_requirements;
    templarity_information_string registry_semantic_identity;
    templarity_string_view diagnostic;
} templarity_error_info;

TEMPLARITY_API templarity_status_code TEMPLARITY_CALL templarity_renderer_create(
    const templarity_renderer_config *config,
    templarity_renderer **out_renderer,
    templarity_error **out_error);

TEMPLARITY_API templarity_status_code TEMPLARITY_CALL templarity_renderer_close(
    templarity_renderer *renderer,
    templarity_error **out_error);

TEMPLARITY_API templarity_status_code TEMPLARITY_CALL templarity_renderer_release(
    templarity_renderer *renderer);

TEMPLARITY_API templarity_status_code TEMPLARITY_CALL templarity_renderer_create_requirements(
    const templarity_renderer *renderer,
    const templarity_render_request *request,
    templarity_fallback_requirements **out_requirements,
    templarity_error **out_error);

TEMPLARITY_API templarity_status_code TEMPLARITY_CALL templarity_fallback_requirements_get_info(
    const templarity_fallback_requirements *requirements,
    templarity_requirements_info *out_info);

TEMPLARITY_API void TEMPLARITY_CALL templarity_fallback_requirements_release(
    templarity_fallback_requirements *requirements);

TEMPLARITY_API templarity_status_code TEMPLARITY_CALL templarity_renderer_probe_fallback(
    templarity_renderer *renderer,
    const templarity_fallback_requirements *requirements,
    templarity_fallback_snapshot **out_snapshot,
    templarity_error **out_error);

TEMPLARITY_API templarity_status_code TEMPLARITY_CALL templarity_renderer_get_fallback_info(
    const templarity_renderer *renderer,
    const templarity_fallback_requirements *requirements,
    templarity_fallback_snapshot **out_snapshot,
    templarity_error **out_error);

TEMPLARITY_API templarity_status_code TEMPLARITY_CALL templarity_fallback_snapshot_get_info(
    const templarity_fallback_snapshot *snapshot,
    templarity_fallback_info *out_info);

TEMPLARITY_API templarity_status_code TEMPLARITY_CALL templarity_fallback_snapshot_get_requirements(
    const templarity_fallback_snapshot *snapshot,
    const templarity_fallback_requirements **out_requirements);

TEMPLARITY_API void TEMPLARITY_CALL templarity_fallback_snapshot_release(
    templarity_fallback_snapshot *snapshot);

TEMPLARITY_API templarity_status_code TEMPLARITY_CALL templarity_renderer_render(
    templarity_renderer *renderer,
    const templarity_render_request *request,
    templarity_render_result **out_result,
    templarity_error **out_error);

TEMPLARITY_API templarity_status_code TEMPLARITY_CALL templarity_render_result_get_info(
    const templarity_render_result *result,
    templarity_render_result_info *out_info);

TEMPLARITY_API void TEMPLARITY_CALL templarity_render_result_release(
    templarity_render_result *result);

TEMPLARITY_API templarity_status_code TEMPLARITY_CALL templarity_error_get_info(
    const templarity_error *error,
    templarity_error_info *out_info);

TEMPLARITY_API void TEMPLARITY_CALL templarity_error_release(
    templarity_error *error);

#ifdef __cplusplus
}
#endif

#endif
