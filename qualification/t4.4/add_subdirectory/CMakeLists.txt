cmake_minimum_required(VERSION 3.16)

project(TemplarityAddSubdirectoryConsumer LANGUAGES CXX)

if(NOT DEFINED TEMPLARITY_SOURCE_DIR OR NOT IS_ABSOLUTE "${TEMPLARITY_SOURCE_DIR}")
  message(FATAL_ERROR "TEMPLARITY_SOURCE_DIR must name an absolute relocated source directory")
endif()

set(BUILD_SHARED_LIBS ON CACHE BOOL "Parent linkage default" FORCE)
set(BUILD_TESTING ON CACHE BOOL "Parent test policy" FORCE)
add_subdirectory("${TEMPLARITY_SOURCE_DIR}" templarity-build EXCLUDE_FROM_ALL)

get_property(_enabled_languages GLOBAL PROPERTY ENABLED_LANGUAGES)
if("C" IN_LIST _enabled_languages)
  message(FATAL_ERROR "Templarity enabled C in its C++-only parent")
endif()
if(NOT TARGET Templarity::templarity)
  message(FATAL_ERROR "Templarity::templarity alias is missing")
endif()
get_target_property(_templarity_type templarity TYPE)
if(NOT _templarity_type STREQUAL "STATIC_LIBRARY")
  message(FATAL_ERROR "parent BUILD_SHARED_LIBS changed Templarity linkage")
endif()
if(TEMPLARITY_BUILD_TESTS OR TEMPLARITY_ENABLE_INSTALL OR TEMPLARITY_ENABLE_PACKAGING)
  message(FATAL_ERROR "Templarity subproject-only facilities were enabled by the parent")
endif()
foreach(_internal_test IN ITEMS
    templarity_mock_worker templarity_core_tests templarity_abi_tests
    templarity_c11_smoke templarity_cpp_smoke)
  if(TARGET "${_internal_test}")
    message(FATAL_ERROR "Templarity internal test leaked into parent: ${_internal_test}")
  endif()
endforeach()

get_target_property(_features templarity INTERFACE_COMPILE_FEATURES)
if(_features)
  message(FATAL_ERROR "Templarity exposed private compile features: ${_features}")
endif()
get_target_property(_includes templarity INTERFACE_INCLUDE_DIRECTORIES)
foreach(_include IN LISTS _includes)
  if(_include MATCHES "(^|/)src($|/|>)")
    message(FATAL_ERROR "Templarity exposed a private source include: ${_include}")
  endif()
endforeach()

add_executable(templarity_add_subdirectory_consumer consumer.cpp)
target_compile_features(templarity_add_subdirectory_consumer PRIVATE cxx_std_17)
set_target_properties(templarity_add_subdirectory_consumer PROPERTIES
  CXX_EXTENSIONS NO
)
target_link_libraries(templarity_add_subdirectory_consumer
  PRIVATE Templarity::templarity)

enable_testing()
add_test(NAME TemplarityAddSubdirectoryConsumer
  COMMAND templarity_add_subdirectory_consumer)
install(TARGETS templarity_add_subdirectory_consumer
  RUNTIME DESTINATION bin)
