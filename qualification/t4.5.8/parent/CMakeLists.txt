cmake_minimum_required(VERSION 3.16)

project(TemplarityEmbeddedParent LANGUAGES CXX)

if(NOT DEFINED TEMPLARITY_SOURCE_DIR OR
   NOT IS_ABSOLUTE "${TEMPLARITY_SOURCE_DIR}")
  message(FATAL_ERROR "TEMPLARITY_SOURCE_DIR must be one absolute source path")
endif()

set(TEMPLARITY_BUILD_SHARED OFF CACHE BOOL "" FORCE)
set(TEMPLARITY_BUILD_TESTS OFF CACHE BOOL "" FORCE)
set(TEMPLARITY_ENABLE_INSTALL OFF CACHE BOOL "" FORCE)
set(TEMPLARITY_ENABLE_PACKAGING OFF CACHE BOOL "" FORCE)
set(TEMPLARITY_ENABLE_EMBEDDED_FALLBACK_INSTALL ON CACHE BOOL "" FORCE)

add_subdirectory("${TEMPLARITY_SOURCE_DIR}" templarity-build EXCLUDE_FROM_ALL)

templarity_get_embedded_fallback_install_info(
  OUT_ENABLED _templarity_embedded_enabled
  OUT_MANAGED_ROOT_RELATIVE _templarity_managed_root_relative
  OUT_PREREQUISITE_TARGET _templarity_prerequisite_target
  OUT_MAINTENANCE_MODULE_RELATIVE _templarity_maintenance_module_relative)
if(NOT _templarity_embedded_enabled OR
   NOT TARGET "${_templarity_prerequisite_target}")
  message(FATAL_ERROR "Templarity embedded fallback integration is unavailable")
endif()
if(IS_ABSOLUTE "${_templarity_managed_root_relative}" OR
   IS_ABSOLUTE "${_templarity_maintenance_module_relative}")
  message(FATAL_ERROR "Templarity embedded paths must be install-prefix relative")
endif()

templarity_register_embedded_fallback_install()

add_executable(templarity_embedded_parent_consumer consumer.cpp)
target_compile_features(templarity_embedded_parent_consumer PRIVATE cxx_std_17)
set_target_properties(templarity_embedded_parent_consumer PROPERTIES
  CXX_EXTENSIONS OFF)
target_compile_definitions(templarity_embedded_parent_consumer PRIVATE
  TEMPLARITY_EMBEDDED_MANAGED_ROOT_RELATIVE="${_templarity_managed_root_relative}")
target_link_libraries(templarity_embedded_parent_consumer
  PRIVATE Templarity::templarity)
add_dependencies(templarity_embedded_parent_consumer
  "${_templarity_prerequisite_target}")

configure_file(integration-info.cmake.in integration-info.cmake @ONLY)

install(TARGETS templarity_embedded_parent_consumer
  RUNTIME DESTINATION bin)
