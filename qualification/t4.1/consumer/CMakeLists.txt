cmake_minimum_required(VERSION 3.16)

project(TemplarityInstalledConsumer LANGUAGES C CXX)

if(NOT DEFINED Templarity_DIR OR NOT IS_ABSOLUTE "${Templarity_DIR}")
  message(FATAL_ERROR "Templarity_DIR must name the relocated package directory")
endif()
if(NOT DEFINED TEMPLARITY_EXPECT_SHARED)
  message(FATAL_ERROR "TEMPLARITY_EXPECT_SHARED must be set explicitly")
endif()

set(CMAKE_FIND_PACKAGE_NO_PACKAGE_REGISTRY ON)
find_package(Templarity 0.1.0 EXACT CONFIG REQUIRED)

get_target_property(_templarity_definitions
  Templarity::templarity INTERFACE_COMPILE_DEFINITIONS)
if(TEMPLARITY_EXPECT_SHARED)
  if(NOT "TEMPLARITY_SHARED_USE" IN_LIST _templarity_definitions)
    message(FATAL_ERROR "shared imported target lacks TEMPLARITY_SHARED_USE")
  endif()
  set(_templarity_expected_definition TEMPLARITY_EXPECT_SHARED_USE)
else()
  if("TEMPLARITY_SHARED_USE" IN_LIST _templarity_definitions)
    message(FATAL_ERROR "static imported target exposes TEMPLARITY_SHARED_USE")
  endif()
  set(_templarity_expected_definition TEMPLARITY_EXPECT_STATIC_USE)
endif()

add_executable(templarity_installed_c11 c11_consumer.c)
set_target_properties(templarity_installed_c11 PROPERTIES
  C_STANDARD 11
  C_STANDARD_REQUIRED YES
  C_EXTENSIONS NO
)
target_compile_definitions(templarity_installed_c11
  PRIVATE ${_templarity_expected_definition})
target_link_libraries(templarity_installed_c11 PRIVATE Templarity::templarity)

add_executable(templarity_installed_cpp17 cpp17_consumer.cpp)
target_compile_features(templarity_installed_cpp17 PRIVATE cxx_std_17)
set_target_properties(templarity_installed_cpp17 PROPERTIES CXX_EXTENSIONS NO)
target_compile_definitions(templarity_installed_cpp17
  PRIVATE ${_templarity_expected_definition})
target_link_libraries(templarity_installed_cpp17 PRIVATE Templarity::templarity)

enable_testing()
add_test(NAME TemplarityInstalledC11 COMMAND templarity_installed_c11)
add_test(NAME TemplarityInstalledCpp17 COMMAND templarity_installed_cpp17)
