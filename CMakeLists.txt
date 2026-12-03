cmake_minimum_required(VERSION 3.29...4.4)

# Policy for /Zi style debug info selection (CMAKE_MSVC_DEBUG_INFORMATION_FORMAT).
if(POLICY CMP0141)
  cmake_policy(SET CMP0141 NEW)
endif()

project(cropsim VERSION 0.1.0 LANGUAGES C CXX)

list(APPEND CMAKE_MODULE_PATH "${CMAKE_CURRENT_SOURCE_DIR}/cmake")

set(CMAKE_CXX_STANDARD 20)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
set(CMAKE_CXX_EXTENSIONS OFF)
set(CMAKE_C_STANDARD 11)
set(CMAKE_C_STANDARD_REQUIRED ON)
set(CMAKE_EXPORT_COMPILE_COMMANDS ON)
set(CMAKE_MSVC_RUNTIME_LIBRARY "MultiThreaded$<$<CONFIG:Debug>:Debug>")
set(CMAKE_MSVC_DEBUG_INFORMATION_FORMAT "$<$<CONFIG:Debug,RelWithDebInfo,Release>:ProgramDatabase>")

include(CropsimOptions)
include(CropsimWarnings)
include(CropsimModule)
include(EmbedFile)
include(Version)

# Output layout: <build>/bin/<Config>
set(CMAKE_RUNTIME_OUTPUT_DIRECTORY "${CMAKE_BINARY_DIR}/bin/$<CONFIG>")
set(CMAKE_LIBRARY_OUTPUT_DIRECTORY "${CMAKE_BINARY_DIR}/bin/$<CONFIG>")
set(CMAKE_ARCHIVE_OUTPUT_DIRECTORY "${CMAKE_BINARY_DIR}/lib/$<CONFIG>")
set(CMAKE_PDB_OUTPUT_DIRECTORY "${CMAKE_BINARY_DIR}/bin/$<CONFIG>")

find_package(yaml-cpp CONFIG REQUIRED)
find_package(nlohmann_json CONFIG REQUIRED)
find_package(nlohmann_json_schema_validator CONFIG REQUIRED)
find_package(spdlog CONFIG REQUIRED)
find_package(fmt CONFIG REQUIRED)
find_package(CLI11 CONFIG REQUIRED)
find_package(glm CONFIG REQUIRED)
find_package(xxHash CONFIG REQUIRED)
find_package(miniz CONFIG REQUIRED)
find_package(tl-expected CONFIG REQUIRED)
find_package(boost_multiprecision CONFIG REQUIRED)
if(CROPSIM_WITH_EMBREE)
  find_package(embree 4 CONFIG REQUIRED)
endif()
if(CROPSIM_WITH_LASZIP)
  # The vcpkg laszip port ships no CMake config: import the static library by hand.
  find_library(CROPSIM_LASZIP_LIB NAMES laszip3 REQUIRED)
  find_path(CROPSIM_LASZIP_INCLUDE laszip/laszip_api.h REQUIRED)
  add_library(cropsim_laszip STATIC IMPORTED)
  get_filename_component(_laszip_prefix "${CROPSIM_LASZIP_INCLUDE}" DIRECTORY)
  set_target_properties(cropsim_laszip PROPERTIES
    IMPORTED_CONFIGURATIONS "Debug;Release;RelWithDebInfo;MinSizeRel"
    IMPORTED_LOCATION_DEBUG "${_laszip_prefix}/debug/lib/laszip3.lib"
    IMPORTED_LOCATION_RELEASE "${_laszip_prefix}/lib/laszip3.lib"
    IMPORTED_LOCATION_RELWITHDEBINFO "${_laszip_prefix}/lib/laszip3.lib"
    IMPORTED_LOCATION_MINSIZEREL "${_laszip_prefix}/lib/laszip3.lib"
    INTERFACE_INCLUDE_DIRECTORIES "${CROPSIM_LASZIP_INCLUDE}")
endif()
if(CROPSIM_BUILD_TESTS)
  find_package(Catch2 3 CONFIG REQUIRED)
endif()

add_subdirectory(core)
add_subdirectory(core/models/yield)
add_subdirectory(core/models/coupling)
add_subdirectory(capi)
add_subdirectory(cli)

if(CROPSIM_BUILD_TESTS)
  enable_testing()
  include(CTest)
  include(Catch)
  add_subdirectory(tests)
endif()

# ---- install -------------------------------------------------------------------------------
install(TARGETS cropsim RUNTIME DESTINATION bin)
install(TARGETS cropsim_native RUNTIME DESTINATION bin)
if(MSVC)
  install(FILES "$<TARGET_PDB_FILE:cropsim_native>" "$<TARGET_PDB_FILE:cropsim>" DESTINATION bin OPTIONAL)
endif()
install(DIRECTORY capi/include/cropsim DESTINATION include FILES_MATCHING PATTERN "*.h")
foreach(_d schema crops sources scanners i18n environments)
  if(EXISTS "${CMAKE_SOURCE_DIR}/data/${_d}")
    install(DIRECTORY "data/${_d}" DESTINATION share/cropsim/data)
  endif()
endforeach()

