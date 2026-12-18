# MMDevice — the device-side API of Micro-Manager (BSD-3-Clause).
#
# Pinned to the exact commit that pymmcore 12.5.1.75.0 builds against
# (pymmcore/subprojects/mmdevice.wrap at tag v12.5.1.75.0), so the adapter's
# DEVICE_INTERFACE_VERSION matches the pymmcore installed by pixi.
# To bump: see docs/dev/build-system.md ("Bumping the MMDevice pin").
#
# Offline / local checkout: -DFETCHCONTENT_SOURCE_DIR_MMDEVICE=<path> (put it
# in CMakeUserPresets.json, not on the command line).

set(ZWO_MMDEVICE_COMMIT "77fdd0864be5cf86e7b4e008d3c13568311a54cf")
set(ZWO_MMDEVICE_SHA256 "4d206bf037a9be5c0cea0c618e206328043367ff166984684ce4986816148b96")

FetchContent_Declare(mmdevice
    URL      "https://github.com/micro-manager/mmdevice/archive/${ZWO_MMDEVICE_COMMIT}.tar.gz"
    URL_HASH "SHA256=${ZWO_MMDEVICE_SHA256}"
    DOWNLOAD_EXTRACT_TIMESTAMP TRUE)
# mmdevice has no CMakeLists.txt (it uses Meson), so this only downloads.
FetchContent_MakeAvailable(mmdevice)

# Read the interface version from the pinned header — the single source of truth.
file(STRINGS "${mmdevice_SOURCE_DIR}/MMDevice.h" _zwo_div_line
     REGEX "^#define[ \t]+DEVICE_INTERFACE_VERSION[ \t]+[0-9]+")
string(REGEX REPLACE ".*DEVICE_INTERFACE_VERSION[ \t]+([0-9]+).*" "\\1" MM_DEVICE_INTERFACE_VERSION "${_zwo_div_line}")
if(NOT MM_DEVICE_INTERFACE_VERSION)
    message(FATAL_ERROR "Could not read DEVICE_INTERFACE_VERSION from ${mmdevice_SOURCE_DIR}/MMDevice.h")
endif()
message(STATUS "MMDevice ${ZWO_MMDEVICE_COMMIT}: DEVICE_INTERFACE_VERSION=${MM_DEVICE_INTERFACE_VERSION}")

add_library(mmdevice STATIC
    "${mmdevice_SOURCE_DIR}/Debayer.cpp"
    "${mmdevice_SOURCE_DIR}/DeviceUtils.cpp"
    "${mmdevice_SOURCE_DIR}/ImgBuffer.cpp"
    "${mmdevice_SOURCE_DIR}/MMDevice.cpp"
    "${mmdevice_SOURCE_DIR}/ModuleInterface.cpp"
    "${mmdevice_SOURCE_DIR}/Property.cpp")
add_library(mm::device ALIAS mmdevice)
target_include_directories(mmdevice SYSTEM PUBLIC "${mmdevice_SOURCE_DIR}")
target_compile_features(mmdevice PUBLIC cxx_std_14)
target_link_libraries(mmdevice PUBLIC Threads::Threads)
set_target_properties(mmdevice PROPERTIES
    POSITION_INDEPENDENT_CODE ON
    CXX_VISIBILITY_PRESET hidden
    VISIBILITY_INLINES_HIDDEN ON)
if(MSVC)
    target_compile_options(mmdevice PRIVATE /W0)
endif()
