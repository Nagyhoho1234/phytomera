option(CROPSIM_WITH_EMBREE "Link Embree ray casting (LiDAR)" ON)
option(CROPSIM_WITH_LASZIP "Link LASzip (LAS/LAZ export)" ON)
option(CROPSIM_WITH_TRACY "Enable Tracy profiler" OFF)
option(CROPSIM_ASAN "Build with AddressSanitizer (MSVC /fsanitize=address)" OFF)
option(CROPSIM_WERROR "Treat warnings as errors" OFF)
option(CROPSIM_BUILD_TESTS "Build tests" ON)

# Optional suffix of build directories, mirrored from the environment by scripts\build.ps1.
set(CROPSIM_BUILD_SUFFIX "$ENV{CROPSIM_BUILD_SUFFIX}" CACHE STRING "Informational build directory suffix")

# Release builds always carry PDBs (needed for crashes inside Unity) and fold unreferenced code.
if(MSVC)
  foreach(_t EXE SHARED)
    set(CMAKE_${_t}_LINKER_FLAGS_RELEASE "/DEBUG /OPT:REF /OPT:ICF")
    set(CMAKE_${_t}_LINKER_FLAGS_RELWITHDEBINFO "/DEBUG /OPT:REF /OPT:ICF")
  endforeach()
endif()

if(CROPSIM_ASAN)
  if(NOT MSVC)
    message(FATAL_ERROR "CROPSIM_ASAN is only implemented for MSVC-style toolchains")
  endif()
  # ASan is incompatible with /RTC1 and incremental linking.
  string(REPLACE "/RTC1" "" CMAKE_CXX_FLAGS_DEBUG "${CMAKE_CXX_FLAGS_DEBUG}")
  string(REPLACE "/RTC1" "" CMAKE_C_FLAGS_DEBUG "${CMAKE_C_FLAGS_DEBUG}")
  # vcpkg libraries are built without ASan: turn off the STL container annotations (they must match at link time).
  add_compile_options(/fsanitize=address -D_DISABLE_STRING_ANNOTATION -D_DISABLE_VECTOR_ANNOTATION -D_DISABLE_OPTIONAL_ANNOTATION)
  foreach(_t EXE SHARED)
    set(CMAKE_${_t}_LINKER_FLAGS_DEBUG "/INCREMENTAL:NO /DEBUG")
  endforeach()
endif()
