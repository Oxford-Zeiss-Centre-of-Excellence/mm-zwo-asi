# Map the target system onto the platform names used by pixi, fetch_sdk.py,
# CI and release archives.
if(WIN32)
    set(ZWO_PLATFORM "win-64")
elseif(APPLE)
    if(CMAKE_SYSTEM_PROCESSOR MATCHES "arm64|aarch64")
        set(ZWO_PLATFORM "osx-arm64")
    else()
        set(ZWO_PLATFORM "osx-64")  # not a supported target; fetch_sdk.py has no files for it
    endif()
elseif(CMAKE_SYSTEM_NAME STREQUAL "Linux")
    if(CMAKE_SYSTEM_PROCESSOR MATCHES "x86_64|AMD64")
        set(ZWO_PLATFORM "linux-64")
    else()
        # linux-aarch64 (Raspberry Pi etc.) is reserved for a later phase,
        # see docs/dev/roadmap.md. The fake SDK build works there anyway.
        set(ZWO_PLATFORM "linux-${CMAKE_SYSTEM_PROCESSOR}")
    endif()
else()
    set(ZWO_PLATFORM "${CMAKE_SYSTEM_NAME}-${CMAKE_SYSTEM_PROCESSOR}")
endif()
