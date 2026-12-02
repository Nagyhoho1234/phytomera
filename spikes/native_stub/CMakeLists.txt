cmake_minimum_required(VERSION 3.25)
project(cropsim_native_stub C)
set(CMAKE_C_STANDARD 11)
set(STUB_TAG "A" CACHE STRING "Build tag A|B shown in cs_build_info")
set(STUB_FAKE_MINOR "" CACHE STRING "If set, cs_abi_version reports this minor (test only)")
set(CMAKE_MSVC_RUNTIME_LIBRARY "MultiThreaded$<$<CONFIG:Debug>:Debug>")
add_library(cropsim_native SHARED stub.c)
target_compile_definitions(cropsim_native PRIVATE STUB_TAG=${STUB_TAG})
if(STUB_FAKE_MINOR)
  target_compile_definitions(cropsim_native PRIVATE STUB_FAKE_MINOR=${STUB_FAKE_MINOR})
endif()
set_target_properties(cropsim_native PROPERTIES
  RUNTIME_OUTPUT_DIRECTORY_RELEASE "${CMAKE_BINARY_DIR}/../bin_${STUB_TAG}/Release"
  RUNTIME_OUTPUT_DIRECTORY_RELWITHDEBINFO "${CMAKE_BINARY_DIR}/../bin_${STUB_TAG}/Release")
