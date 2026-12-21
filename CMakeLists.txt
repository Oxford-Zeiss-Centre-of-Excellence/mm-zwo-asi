# SPDX-License-Identifier: BSD-3-Clause
# zwo-asi-microscopy — portable Micro-Manager device adapter for ZWO ASI cameras.
#
# Configure through CMakePresets.json (`cmake --preset <name>`); the presets
# are the single source of build configuration. See docs/dev/build-system.md.

cmake_minimum_required(VERSION 3.25)

project(zwo_asi_microscopy
    VERSION 0.1.0
    DESCRIPTION "Portable Micro-Manager device adapter for ZWO ASI cameras"
    HOMEPAGE_URL "https://github.com/Oxford-Zeiss-Centre-of-Excellence/zwo-asi-microscopy"
    LANGUAGES CXX)

option(ZWO_BUILD_MM_ADAPTER "Build the Micro-Manager adapter (mmgr_dal_ZWOASI)" ON)
option(ZWO_USE_MOCK_SDK "Build and link the mock ASICamera2 library instead of ZWO's SDK" OFF)
option(ZWO_BUILD_TESTS "Build the C++ tests (ctest)" ${PROJECT_IS_TOP_LEVEL})
option(ZWO_BUILD_EXAMPLES "Build the C++ lesson examples (examples/cpp)" ${PROJECT_IS_TOP_LEVEL})

set(CMAKE_CXX_STANDARD 17)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
set(CMAKE_CXX_EXTENSIONS OFF)

list(APPEND CMAKE_MODULE_PATH "${PROJECT_SOURCE_DIR}/cmake")
include(ZwoPlatform)       # ZWO_PLATFORM = win-64 | linux-64 | osx-arm64
include(FetchContent)

# Everything a user copies into Micro-Manager lands in one folder:
# the adapter, the (real or mock) ASICamera2 runtime and build_info.json.
set(ZWO_ADAPTER_OUTPUT_DIR "${PROJECT_BINARY_DIR}/adapter")
file(MAKE_DIRECTORY "${ZWO_ADAPTER_OUTPUT_DIR}")

find_package(Threads REQUIRED)

# --- the ASICamera2 library: real (downloaded, pinned) or mock ---------------
if(ZWO_USE_MOCK_SDK)
    include(Dependencies)  # nlohmann_json (mock SDK only)
    add_subdirectory(src/mock_sdk)
else()
    include(ZwoSdk)
endif()

add_subdirectory(src/core)

if(ZWO_BUILD_MM_ADAPTER)
    include(FetchMMDevice)
    add_subdirectory(src/mm)
endif()

if(ZWO_BUILD_TESTS)
    enable_testing()
    add_subdirectory(tests)
endif()

if(ZWO_BUILD_EXAMPLES)
    add_subdirectory(examples/cpp)
endif()

if(ZWO_BUILD_MM_ADAPTER)
    include(Packaging)
endif()

message(STATUS "zwo-asi-microscopy ${PROJECT_VERSION}: platform=${ZWO_PLATFORM} mock_sdk=${ZWO_USE_MOCK_SDK} "
               "adapter=${ZWO_BUILD_MM_ADAPTER} tests=${ZWO_BUILD_TESTS}")
