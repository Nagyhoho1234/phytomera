# Yield model Y (Vanthoor 2011), static library cropsim_yield.  Standalone: depends only on yaml-cpp and nlohmann_json.
add_library(cropsim_yield STATIC
  src/vanthoor.cpp
  src/forcing.cpp
  src/params_io.cpp
  src/run.cpp
  include/cropsim/yield/vanthoor.hpp
  include/cropsim/yield/io.hpp)
cropsim_apply_warnings(cropsim_yield)
target_include_directories(cropsim_yield PUBLIC "${CMAKE_CURRENT_SOURCE_DIR}/include")
target_link_libraries(cropsim_yield PUBLIC yaml-cpp::yaml-cpp nlohmann_json::nlohmann_json)

add_subdirectory(wofost)
