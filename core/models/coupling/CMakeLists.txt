# Coupling of yield model Y (cropsim_yield) to the plant architecture.  Plain-data API: depends only on cropsim_yield,
# so the architecture code (cropsim_core) can adapt its organs to it without a circular dependency.
add_library(cropsim_coupling STATIC
  src/yield_coupler.cpp
  include/cropsim/coupling/yield_coupler.hpp)
cropsim_apply_warnings(cropsim_coupling)
target_include_directories(cropsim_coupling PUBLIC "${CMAKE_CURRENT_SOURCE_DIR}/include")
target_link_libraries(cropsim_coupling PUBLIC cropsim_yield)
