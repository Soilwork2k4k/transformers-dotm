# transformers_dotm - ReXGlue Recompiled Project
#
# The SDK package provides rexglue_project and the rexglue_setup_* functions.

cmake_minimum_required(VERSION 3.25)
project(transformers_dotm LANGUAGES CXX)

set(CMAKE_CXX_STANDARD 23)
set(CMAKE_CXX_STANDARD_REQUIRED ON)

if (REXSDK_DIR)
  add_subdirectory("${REXSDK_DIR}" rexglue-sdk)
else ()
  find_package(rexglue 0.12.0 REQUIRED CONFIG)
endif ()
rexglue_project(transformers_dotm OUTPUT_DIR generated/default)

# Lower the engine render base to 960x540 so resolution_scale 2 renders native 1920x1080.
set(DOTM_RENDER_PATCH_SOURCE
    "${CMAKE_CURRENT_SOURCE_DIR}/generated/default/transformers_dotm_recomp.6.cpp")
set(DOTM_RENDER_PATCH_STAMP "${CMAKE_CURRENT_BINARY_DIR}/render_540p_patch.stamp")
add_custom_command(
  OUTPUT "${DOTM_RENDER_PATCH_STAMP}"
  COMMAND "${CMAKE_COMMAND}" "-DINPUT_FILE=${DOTM_RENDER_PATCH_SOURCE}" -P
          "${CMAKE_CURRENT_SOURCE_DIR}/tools/patch_render_540p.cmake"
  COMMAND "${CMAKE_COMMAND}" -E touch "${DOTM_RENDER_PATCH_STAMP}"
  DEPENDS "${DOTM_RENDER_PATCH_SOURCE}" "${CMAKE_CURRENT_SOURCE_DIR}/tools/patch_render_540p.cmake"
  COMMENT "Applying 960x540 render base patch"
  VERBATIM
)
add_custom_target(transformers_dotm_render_patch DEPENDS "${DOTM_RENDER_PATCH_STAMP}")

# Host sources. src/main.cpp stays on the executable.
set(TRANSFORMERSDOTM_HOST_SOURCES src/transformers_dotm_hooks.cpp
                                  src/transformers_dotm_cursor.cpp
                                  src/transformers_dotm_menu.cpp
                                  src/xex_runtime_patch.cpp)

# OBJECT and never STATIC, an archive drops the REX_EXPORT symbols.
add_library(transformers_dotm_common OBJECT ${TRANSFORMERSDOTM_HOST_SOURCES})
rexglue_setup_host_library(transformers_dotm_common)

if (WIN32)
  enable_language(RC)
  set(DOTM_ICON_PATH "${CMAKE_CURRENT_SOURCE_DIR}/assets/dotm.ico")
  set(DOTM_ICON_LINE "")
  if (EXISTS "${DOTM_ICON_PATH}")
    set(DOTM_ICON_LINE "1 ICON \"${DOTM_ICON_PATH}\"")
  endif ()
  configure_file(src/transformers_dotm.rc.in
                 "${CMAKE_CURRENT_BINARY_DIR}/transformers_dotm.rc" @ONLY)
  add_executable(transformers_dotm WIN32 src/main.cpp
                 "${CMAKE_CURRENT_BINARY_DIR}/transformers_dotm.rc")
else ()
  add_executable(transformers_dotm src/main.cpp)
endif ()

rexglue_setup_target(transformers_dotm)
if (TARGET transformers_dotm_recompiled)
  add_dependencies(transformers_dotm_recompiled transformers_dotm_render_patch)
endif ()
target_link_libraries(transformers_dotm PRIVATE transformers_dotm_common)
