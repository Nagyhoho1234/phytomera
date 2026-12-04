# C++ unit tests: one executable, tests per module directory (tests/cpp/<module>/*.cpp).
file(GLOB_RECURSE _unit_srcs CONFIGURE_DEPENDS "${CMAKE_CURRENT_SOURCE_DIR}/cpp/*.cpp")
list(FILTER _unit_srcs EXCLUDE REGEX "/cpp/yield/")
add_executable(cropsim_tests ${_unit_srcs})
cropsim_apply_warnings(cropsim_tests)
target_link_libraries(cropsim_tests PRIVATE cropsim_core Catch2::Catch2WithMain Boost::multiprecision)
target_include_directories(cropsim_tests PRIVATE "${CMAKE_CURRENT_SOURCE_DIR}/cpp")
target_compile_definitions(cropsim_tests PRIVATE
  "CROPSIM_GOLDEN_DIR=\"${CMAKE_SOURCE_DIR}/tests/golden\""
  "CROPSIM_TOOLCHAIN_ID_STR=\"${CROPSIM_TOOLCHAIN_ID}\"")
catch_discover_tests(cropsim_tests
  TEST_PREFIX "unit."
  PROPERTIES LABELS "unit"
  DISCOVERY_MODE PRE_TEST)

# Yield model Y (Vanthoor 2011) unit and reproduction tests, ctest label "yield" (tests/cpp/yield/*.cpp).
file(GLOB _yield_srcs CONFIGURE_DEPENDS "${CMAKE_CURRENT_SOURCE_DIR}/cpp/yield/*.cpp")
add_executable(cropsim_yield_tests ${_yield_srcs})
cropsim_apply_warnings(cropsim_yield_tests)
target_link_libraries(cropsim_yield_tests PRIVATE cropsim_yield Catch2::Catch2WithMain)
target_compile_definitions(cropsim_yield_tests PRIVATE "CROPSIM_SOURCE_DIR=\"${CMAKE_SOURCE_DIR}\"")
catch_discover_tests(cropsim_yield_tests
  TEST_PREFIX "yield."
  PROPERTIES LABELS "yield"
  DISCOVERY_MODE PRE_TEST)

# WOFOST 7.2 (potato, maize) engine tests, ctest label "yield" / "wofost" (tests/cpp/yield/wofost/*.cpp).
file(GLOB _wofost_srcs CONFIGURE_DEPENDS "${CMAKE_CURRENT_SOURCE_DIR}/cpp/yield/wofost/*.cpp")
add_executable(cropsim_wofost_tests ${_wofost_srcs})
cropsim_apply_warnings(cropsim_wofost_tests)
target_link_libraries(cropsim_wofost_tests PRIVATE cropsim_wofost Catch2::Catch2WithMain)
target_compile_definitions(cropsim_wofost_tests PRIVATE "CROPSIM_SOURCE_DIR=\"${CMAKE_SOURCE_DIR}\"")
catch_discover_tests(cropsim_wofost_tests
  TEST_PREFIX "wofost."
  PROPERTIES LABELS "yield;wofost"
  DISCOVERY_MODE PRE_TEST)
add_test(NAME wofost.verify_pcse_cases
  COMMAND cropsim_wofost_verify "${CMAKE_SOURCE_DIR}/data/params/yield/wofost/wofost72")
set_tests_properties(wofost.verify_pcse_cases PROPERTIES LABELS "yield;wofost;yield-repro" TIMEOUT 300)
if(DEFINED ENV{CROPSIM_PYTHON} AND EXISTS "$ENV{CROPSIM_PYTHON}")
  add_test(NAME wofost.compare_cli
    COMMAND "$ENV{CROPSIM_PYTHON}" -I -X utf8 "${CMAKE_SOURCE_DIR}/research/yield/wofost/compare.py"
      --exe "$<TARGET_FILE:cropsim>" --runs "${CMAKE_BINARY_DIR}/wofost_runs"
      --report "${CMAKE_BINARY_DIR}/wofost_report")
  set_tests_properties(wofost.compare_cli PROPERTIES LABELS "yield;wofost;yield-repro" TIMEOUT 600)
endif()

# V1/V2 reproduction of the published Vanthoor 2011 simulations through `cropsim run` (exits non-zero when a target fails).
if(DEFINED ENV{CROPSIM_PYTHON} AND EXISTS "$ENV{CROPSIM_PYTHON}")
  add_test(NAME yield.repro_v1_v2
    COMMAND "$ENV{CROPSIM_PYTHON}" -I -X utf8 "${CMAKE_SOURCE_DIR}/research/yield/verify/compare.py"
      --exe "$<TARGET_FILE:cropsim>" --runs "${CMAKE_BINARY_DIR}/yield_runs"
      --report "${CMAKE_BINARY_DIR}/yield_report" --no-sensitivity --report-only)
  set_tests_properties(yield.repro_v1_v2 PROPERTIES LABELS "yield;yield-repro" TIMEOUT 900)
endif()

# C ABI conformance: loads cropsim_native.dll dynamically (not linked).
file(GLOB _capi_test_srcs CONFIGURE_DEPENDS "${CMAKE_CURRENT_SOURCE_DIR}/capi/*.cpp")
add_executable(cropsim_capi_tests ${_capi_test_srcs})
cropsim_apply_warnings(cropsim_capi_tests)
target_link_libraries(cropsim_capi_tests PRIVATE Catch2::Catch2WithMain nlohmann_json::nlohmann_json)
target_include_directories(cropsim_capi_tests PRIVATE "${CMAKE_SOURCE_DIR}/capi/include")
add_dependencies(cropsim_capi_tests cropsim_native)
catch_discover_tests(cropsim_capi_tests
  TEST_PREFIX "capi."
  PROPERTIES LABELS "capi"
  DISCOVERY_MODE PRE_TEST)

# Python ctypes smoke test (skipped when the project venv is not available).
set(_py "$ENV{CROPSIM_PYTHON}")
if(_py AND EXISTS "${_py}" AND NOT CROPSIM_ASAN)  # an ASan DLL cannot be loaded into the non-ASan python.exe
  add_test(NAME capi.smoke_ctypes
    COMMAND "${_py}" -I "${CMAKE_CURRENT_SOURCE_DIR}/capi/smoke_ctypes.py" "$<TARGET_FILE:cropsim_native>")
  set_tests_properties(capi.smoke_ctypes PROPERTIES LABELS "capi")
  add_test(NAME cli.unicode_paths COMMAND "${_py}" -I "${CMAKE_CURRENT_SOURCE_DIR}/capi/cli_unicode.py" "$<TARGET_FILE:cropsim>" "${CMAKE_SOURCE_DIR}/data/crops/tomato/tomato.yaml")
  set_tests_properties(cli.unicode_paths PROPERTIES LABELS "capi")
endif()

# The Python harness drives a separate CLI process and can also exercise the ASan executable.
if(_py AND EXISTS "${_py}")
  add_test(NAME cli.w4_profile COMMAND "${_py}" -I "${CMAKE_CURRENT_SOURCE_DIR}/capi/w4_profile_cli.py"
    "$<TARGET_FILE:cropsim>" "${CMAKE_CURRENT_SOURCE_DIR}/data/single_plant/w4_profile")
  set_tests_properties(cli.w4_profile PROPERTIES LABELS "unit")
  add_test(NAME cli.w4_light_geometry COMMAND "${_py}" -I "${CMAKE_CURRENT_SOURCE_DIR}/capi/w4_light_geometry_cli.py"
    "$<TARGET_FILE:cropsim>" "${CMAKE_CURRENT_SOURCE_DIR}/data/single_plant/wave4/light_geometry")
  set_tests_properties(cli.w4_light_geometry PROPERTIES LABELS "unit")
  add_test(NAME cli.w4_plant COMMAND "${_py}" -I "${CMAKE_CURRENT_SOURCE_DIR}/capi/w4_plant_cli.py"
    "$<TARGET_FILE:cropsim>" "${CMAKE_CURRENT_SOURCE_DIR}/data/single_plant/w4_plant")
  set_tests_properties(cli.w4_plant PROPERTIES LABELS "unit")
  add_test(NAME cli.derived_fruit COMMAND "${_py}" -I "${CMAKE_CURRENT_SOURCE_DIR}/capi/derived_fruit_cli.py"
    "$<TARGET_FILE:cropsim>" "${CMAKE_SOURCE_DIR}")
  set_tests_properties(cli.derived_fruit PROPERTIES LABELS "unit" TIMEOUT 120)
  add_test(NAME cli.w4_fruit_transport COMMAND "${_py}" -I "${CMAKE_CURRENT_SOURCE_DIR}/capi/w4_fruit_transport_cli.py"
    "$<TARGET_FILE:cropsim>" "${CMAKE_CURRENT_SOURCE_DIR}/data/single_plant/w4_fruit_transport")
  set_tests_properties(cli.w4_fruit_transport PROPERTIES LABELS "unit")
  add_test(NAME cli.w4_controlled COMMAND "${_py}" -I "${CMAKE_CURRENT_SOURCE_DIR}/capi/w4_controlled_cli.py"
    "$<TARGET_FILE:cropsim>" "${CMAKE_CURRENT_SOURCE_DIR}/data/single_plant/w4_controlled")
  set_tests_properties(cli.w4_controlled PROPERTIES LABELS "unit")
  add_test(NAME cli.prescribed_architecture COMMAND "${_py}" -I "${CMAKE_CURRENT_SOURCE_DIR}/capi/prescribed_architecture_cli.py"
    "$<TARGET_FILE:cropsim>" "${CMAKE_SOURCE_DIR}/examples/research/development_topology")
  set_tests_properties(cli.prescribed_architecture PROPERTIES LABELS "unit")
  add_test(NAME cli.dataset_smoke COMMAND "${_py}" -I "${CMAKE_CURRENT_SOURCE_DIR}/capi/dataset_cli.py"
    "$<TARGET_FILE:cropsim>" "${CMAKE_SOURCE_DIR}/examples/dataset/smoke.json")
  set_tests_properties(cli.dataset_smoke PROPERTIES LABELS "unit" TIMEOUT 600)
  add_test(NAME cli.dataset_smoke_v2 COMMAND "${_py}" -I "${CMAKE_CURRENT_SOURCE_DIR}/capi/dataset_v2_cli.py"
    "$<TARGET_FILE:cropsim>" "${CMAKE_SOURCE_DIR}/examples/dataset/smoke_v2.json"
    "${CMAKE_SOURCE_DIR}/tools/dataset/validate_dataset.py")
  set_tests_properties(cli.dataset_smoke_v2 PROPERTIES LABELS "unit" TIMEOUT 1800)
endif()

# CLI smoke tests.
# Baseline F/B/S plausibility suite (track E): literature-bounded benchmarks, ctest label "plausibility".
if(_py AND EXISTS "${_py}")
  add_test(NAME plausibility.suite
    COMMAND "${_py}" -I -X utf8 -m pytest -q -p no:cacheprovider "${CMAKE_CURRENT_SOURCE_DIR}/plausibility")
  set_tests_properties(plausibility.suite PROPERTIES LABELS "plausibility" TIMEOUT 1800
    ENVIRONMENT "CROPSIM_NATIVE_EXE=$<TARGET_FILE:cropsim>")
endif()

add_test(NAME cli.selftest COMMAND cropsim selftest)
set_tests_properties(cli.selftest PROPERTIES LABELS "unit")
add_test(NAME cli.version_json COMMAND cropsim version --json)
set_tests_properties(cli.version_json PROPERTIES LABELS "unit" PASS_REGULAR_EXPRESSION "\"core_version\": \"0.1.0\"")

