# Warning and floating point policy (design 2.3). Applied globally to our own targets via
# cropsim_apply_warnings(<target>); third-party code is built by vcpkg and not affected.

function(cropsim_apply_warnings target)
  if(MSVC AND CMAKE_CXX_COMPILER_ID STREQUAL "MSVC")
    target_compile_options(${target} PRIVATE
      /W4 /permissive- /Zc:__cplusplus /Zc:preprocessor /utf-8 /EHsc /fp:precise /bigobj /MP)
    if(CROPSIM_WERROR)
      target_compile_options(${target} PRIVATE /WX)
    endif()
  elseif(MSVC AND CMAKE_CXX_COMPILER_ID STREQUAL "Clang")
    # clang-cl
    target_compile_options(${target} PRIVATE
      /W4 -Wno-c++98-compat -Wno-c++98-compat-pedantic /utf-8 /EHsc /clang:-ffp-contract=off
      -Wshadow -Wconversion -Wno-sign-conversion -Wno-unused-command-line-argument)
    if(CROPSIM_WERROR)
      target_compile_options(${target} PRIVATE /WX)
    endif()
  else()
    target_compile_options(${target} PRIVATE -Wall -Wextra -ffp-contract=off)
    if(CROPSIM_WERROR)
      target_compile_options(${target} PRIVATE -Werror)
    endif()
  endif()
  if(WIN32)
    target_compile_definitions(${target} PRIVATE NOMINMAX WIN32_LEAN_AND_MEAN _CRT_SECURE_NO_WARNINGS)
  endif()
endfunction()
