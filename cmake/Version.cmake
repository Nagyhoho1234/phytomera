# Generates ${CMAKE_BINARY_DIR}/generated/cropsim/version.hpp from project(VERSION), git and the compiler.
set(CROPSIM_ABI_MAJOR 0)
set(CROPSIM_ABI_MINOR 1)
set(CROPSIM_TEMPLATE_SCHEMA_VERSION "0.3")

set(CROPSIM_GIT_HASH "unknown")
set(CROPSIM_GIT_DIRTY 0)
find_package(Git QUIET)
if(GIT_FOUND)
  # safe.directory override per command, never a global git config change.
  execute_process(
    COMMAND "${GIT_EXECUTABLE}" -c safe.directory=* describe --always --dirty --abbrev=12
    WORKING_DIRECTORY "${CMAKE_SOURCE_DIR}"
    OUTPUT_VARIABLE _desc ERROR_QUIET RESULT_VARIABLE _rc OUTPUT_STRIP_TRAILING_WHITESPACE)
  if(_rc EQUAL 0 AND _desc)
    set(CROPSIM_GIT_HASH "${_desc}")
    if(_desc MATCHES "-dirty$")
      set(CROPSIM_GIT_DIRTY 1)
    endif()
  endif()
endif()

if(MSVC AND CMAKE_CXX_COMPILER_ID STREQUAL "Clang")
  set(CROPSIM_COMPILER_NAME "clang-cl")
  set(CROPSIM_COMPILER_VERSION "${CMAKE_CXX_COMPILER_VERSION}")
  set(CROPSIM_TOOLCHAIN_ID "clang")
elseif(MSVC)
  set(CROPSIM_COMPILER_NAME "msvc")
  set(CROPSIM_COMPILER_VERSION "${CMAKE_CXX_COMPILER_VERSION}")
  set(CROPSIM_TOOLCHAIN_ID "msvc")
else()
  set(CROPSIM_COMPILER_NAME "${CMAKE_CXX_COMPILER_ID}")
  set(CROPSIM_COMPILER_VERSION "${CMAKE_CXX_COMPILER_VERSION}")
  set(CROPSIM_TOOLCHAIN_ID "${CMAKE_CXX_COMPILER_ID}")
endif()

foreach(_f EMBREE LASZIP TRACY ASAN)
  if(CROPSIM_WITH_${_f} OR CROPSIM_${_f})
    set(CROPSIM_FEATURE_${_f} 1)
  else()
    set(CROPSIM_FEATURE_${_f} 0)
  endif()
endforeach()

configure_file("${CMAKE_SOURCE_DIR}/cmake/version.hpp.in"
               "${CMAKE_BINARY_DIR}/generated/cropsim/version.hpp" @ONLY)
