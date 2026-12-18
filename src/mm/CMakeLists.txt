# The Micro-Manager device adapter module "ZWOASI".
#
# File name must match what MMCore's PluginManager looks for
# (mmCoreAndDevices/MMCore/PluginManager.cpp):
#   Windows: mmgr_dal_ZWOASI.dll
#   Linux:   libmmgr_dal_ZWOASI.so.0
#   macOS:   libmmgr_dal_ZWOASI          (no extension at all)

set(ZWO_MM_MODULE_NAME "ZWOASI")

add_library(mmgr_dal_ZWOASI MODULE ZWOASI.cpp ZWOASI.h)
add_library(zwo::mm_adapter ALIAS mmgr_dal_ZWOASI)

target_link_libraries(mmgr_dal_ZWOASI PRIVATE zwo::core mm::device)
target_compile_features(mmgr_dal_ZWOASI PRIVATE cxx_std_17)
target_compile_definitions(mmgr_dal_ZWOASI PRIVATE
    ZWO_MM_DEVICE_INTERFACE_VERSION=${MM_DEVICE_INTERFACE_VERSION})

if(WIN32)
    set(_prefix "")
    set(_suffix ".dll")
    set(_rpath "")
elseif(APPLE)
    set(_prefix "lib")
    set(_suffix "")
    set(_rpath "@loader_path")
else()
    set(_prefix "lib")
    set(_suffix ".so.0")
    set(_rpath "$ORIGIN")
endif()

set_target_properties(mmgr_dal_ZWOASI PROPERTIES
    PREFIX "${_prefix}"
    SUFFIX "${_suffix}"
    OUTPUT_NAME "mmgr_dal_${ZWO_MM_MODULE_NAME}"
    LIBRARY_OUTPUT_DIRECTORY "${ZWO_ADAPTER_OUTPUT_DIR}"
    RUNTIME_OUTPUT_DIRECTORY "${ZWO_ADAPTER_OUTPUT_DIR}"
    CXX_VISIBILITY_PRESET hidden
    VISIBILITY_INLINES_HIDDEN ON
    BUILD_RPATH "${_rpath}"
    INSTALL_RPATH "${_rpath}"
    BUILD_WITH_INSTALL_RPATH ON)

# The adapter is shipped, so it must not depend on the build machine:
#  * conda's compiler activation puts -Wl,-rpath,$CONDA_PREFIX/lib into
#    LDFLAGS (-> CMAKE_MODULE_LINKER_FLAGS); strip it for this directory so
#    only $ORIGIN / @loader_path remains (the adapter is the only MODULE).
#  * Linux: DT_RPATH (--disable-new-dtags) so $ORIGIN also applies to
#    libASICamera2's own dependencies. libstdc++ stays dynamic (a static
#    copy crashed in std::locale next to pymmcore's libstdc++); instead the
#    GCC major in pixi.toml is old enough for the target distributions.
if(NOT WIN32)
    string(REGEX REPLACE "-Wl,-rpath,[^ ]*" "" CMAKE_MODULE_LINKER_FLAGS "${CMAKE_MODULE_LINKER_FLAGS}")
endif()
if(CMAKE_SYSTEM_NAME STREQUAL "Linux")
    target_link_options(mmgr_dal_ZWOASI PRIVATE -Wl,--disable-new-dtags)
    # conda-forge's gcc (conda-gcc-specs) adds -rpath $CONDA_PREFIX/lib by
    # itself, so reset the rpath after linking (patchelf is pinned in pixi).
    find_program(ZWO_PATCHELF patchelf)
    if(ZWO_PATCHELF)
        add_custom_command(TARGET mmgr_dal_ZWOASI POST_BUILD
            COMMAND "${ZWO_PATCHELF}" --force-rpath --set-rpath "$ORIGIN" "$<TARGET_FILE:mmgr_dal_ZWOASI>"
            VERBATIM)
    else()
        message(WARNING "patchelf not found: the adapter may carry a build-machine rpath")
    endif()
endif()

if(MSVC)
    target_compile_options(mmgr_dal_ZWOASI PRIVATE /W4 /permissive-)
else()
    target_compile_options(mmgr_dal_ZWOASI PRIVATE -Wall -Wextra)
endif()

# Stage the SDK runtime next to the adapter so the build folder can be used
# directly as a Micro-Manager adapter search path (tests do exactly that).
if(NOT ZWO_USE_FAKE_SDK)
    foreach(_f IN LISTS ZWO_SDK_RUNTIME_FILES)
        add_custom_command(TARGET mmgr_dal_ZWOASI POST_BUILD
            COMMAND "${CMAKE_COMMAND}" -E copy_if_different "${_f}" "${ZWO_ADAPTER_OUTPUT_DIR}/"
            VERBATIM)
    endforeach()
endif()

# Machine-readable description of what was built (read by tests/python).
if(ZWO_USE_FAKE_SDK)
    set(_zwo_fake_json "true")
else()
    set(_zwo_fake_json "false")
endif()
string(CONFIGURE [[
{
  "project_version": "@PROJECT_VERSION@",
  "module_name": "@ZWO_MM_MODULE_NAME@",
  "device_name": "ZWOASI-Camera",
  "adapter_file": "$<TARGET_FILE_NAME:mmgr_dal_ZWOASI>",
  "device_interface_version": @MM_DEVICE_INTERFACE_VERSION@,
  "mmdevice_commit": "@ZWO_MMDEVICE_COMMIT@",
  "fake_sdk": @_zwo_fake_json@,
  "platform": "@ZWO_PLATFORM@"
}
]] _zwo_build_info @ONLY)
file(GENERATE OUTPUT "${ZWO_ADAPTER_OUTPUT_DIR}/build_info.json" CONTENT "${_zwo_build_info}")
