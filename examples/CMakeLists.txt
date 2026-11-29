cmake_minimum_required(VERSION 3.16)
project(TemplarityExamples LANGUAGES C CXX)

find_package(Templarity 1 CONFIG REQUIRED)
add_executable(templarity-render render.c)
set_target_properties(templarity-render PROPERTIES
  C_STANDARD 11 C_STANDARD_REQUIRED YES C_EXTENSIONS NO)
target_link_libraries(templarity-render PRIVATE Templarity::templarity)

add_executable(templarity-native-only native_only.cpp)
target_compile_features(templarity-native-only PRIVATE cxx_std_17)
target_link_libraries(templarity-native-only PRIVATE Templarity::templarity)
