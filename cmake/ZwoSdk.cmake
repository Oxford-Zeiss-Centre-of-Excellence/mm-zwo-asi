# The real ZWO ASICamera2 SDK (MIT licence, binary only).
#
# `pixi run fetch-sdk` (third_party/fetch_sdk.py) downloads the pinned SDK
# archive, verifies its SHA256 and unpacks this platform's runtime into
# third_party/zwo_sdk/<platform>/. This module turns that into the imported
# target zwo::asisdk. The header is vendored (third_party/zwo_sdk_include)
# and shared with the fake SDK, so both builds compile against the same API.

set(ZWO_SDK_DIR "${PROJECT_SOURCE_DIR}/third_party/zwo_sdk/${ZWO_PLATFORM}"
    CACHE PATH "Directory with this platform's ASICamera2 runtime (from fetch_sdk.py)")
set(ZWO_SDK_INCLUDE_DIR "${PROJECT_SOURCE_DIR}/third_party/zwo_sdk_include")

set(_zwo_hint "Run `pixi run fetch-sdk` first, or configure a *-fake preset to build without the SDK.")

if(ZWO_PLATFORM STREQUAL "win-64")
    set(_zwo_runtime "${ZWO_SDK_DIR}/ASICamera2.dll")
    set(_zwo_implib  "${ZWO_SDK_DIR}/ASICamera2.lib")
    set(ZWO_SDK_RUNTIME_FILES "${_zwo_runtime}")
elseif(ZWO_PLATFORM STREQUAL "linux-64")
    file(GLOB _zwo_runtime "${ZWO_SDK_DIR}/libASICamera2.so.*")
    set(ZWO_SDK_RUNTIME_FILES ${_zwo_runtime} "${ZWO_SDK_DIR}/libASICamera2.so")
elseif(ZWO_PLATFORM STREQUAL "osx-arm64")
    file(GLOB _zwo_runtime "${ZWO_SDK_DIR}/libASICamera2.dylib.*")
else()
    message(FATAL_ERROR "No ZWO SDK binaries for platform '${ZWO_PLATFORM}'. Use a *-fake preset. "
                        "(linux-aarch64 is planned, see docs/dev/roadmap.md.)")
endif()

if(NOT _zwo_runtime OR NOT EXISTS "${_zwo_runtime}")
    message(FATAL_ERROR "ZWO SDK runtime not found in ${ZWO_SDK_DIR}. ${_zwo_hint}")
endif()

add_library(zwo_asisdk SHARED IMPORTED GLOBAL)
add_library(zwo::asisdk ALIAS zwo_asisdk)
set_target_properties(zwo_asisdk PROPERTIES
    INTERFACE_INCLUDE_DIRECTORIES "${ZWO_SDK_INCLUDE_DIR}")

if(ZWO_PLATFORM STREQUAL "win-64")
    set_target_properties(zwo_asisdk PROPERTIES
        IMPORTED_LOCATION "${_zwo_runtime}"
        IMPORTED_IMPLIB "${_zwo_implib}")
elseif(ZWO_PLATFORM STREQUAL "linux-64")
    # Link with -L<dir> -lASICamera2 (the unversioned symlink made by
    # fetch_sdk.py). The adapter then records the library's SONAME, or
    # "libASICamera2.so" if it has none; both names are shipped.
    set_target_properties(zwo_asisdk PROPERTIES
        IMPORTED_LOCATION "${ZWO_SDK_DIR}/libASICamera2.so"
        IMPORTED_NO_SONAME TRUE)
    # libASICamera2.so needs libusb-1.0.so.0. Name it explicitly so the linker
    # resolves it (pixi's libusb at build time, the system's at run time).
    find_library(ZWO_LIBUSB NAMES usb-1.0 REQUIRED)
    set_property(TARGET zwo_asisdk PROPERTY INTERFACE_LINK_LIBRARIES "${ZWO_LIBUSB}")
elseif(ZWO_PLATFORM STREQUAL "osx-arm64")
    # Give the dylib an @rpath install name so the adapter finds it next to
    # itself, then ad-hoc re-sign it (arm64 refuses modified, unsigned code).
    # UNTESTED on a Mac with a camera — see docs/dev/build-system.md.
    set(_zwo_patched_dir "${PROJECT_BINARY_DIR}/zwo_sdk")
    set(_zwo_patched "${_zwo_patched_dir}/libASICamera2.dylib")
    file(MAKE_DIRECTORY "${_zwo_patched_dir}")
    file(COPY_FILE "${_zwo_runtime}" "${_zwo_patched}" ONLY_IF_DIFFERENT)
    find_program(ZWO_INSTALL_NAME_TOOL install_name_tool REQUIRED)
    find_program(ZWO_CODESIGN codesign REQUIRED)
    execute_process(COMMAND "${ZWO_INSTALL_NAME_TOOL}" -id "@rpath/libASICamera2.dylib" "${_zwo_patched}"
                    COMMAND_ERROR_IS_FATAL ANY)
    execute_process(COMMAND "${ZWO_CODESIGN}" --force --sign - "${_zwo_patched}" COMMAND_ERROR_IS_FATAL ANY)
    set_target_properties(zwo_asisdk PROPERTIES IMPORTED_LOCATION "${_zwo_patched}")
    set(ZWO_SDK_RUNTIME_FILES "${_zwo_patched}")
endif()

message(STATUS "ZWO SDK: ${ZWO_SDK_DIR}")
