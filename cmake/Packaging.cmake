# Release archive: everything a user drops into their Micro-Manager folder.
#   zwo-asi-microscopy-<version>-di<interface>-<platform>.zip
#     mmgr_dal_ZWOASI.dll | libmmgr_dal_ZWOASI.so.0 | libmmgr_dal_ZWOASI
#     ASICamera2 runtime (ZWO SDK, MIT)
#     licences, README-INSTALL.txt, asi.rules (Linux)
# Built by the `release-<os>` workflow presets (cpack via packagePresets).

install(TARGETS mmgr_dal_ZWOASI
    LIBRARY DESTINATION .
    RUNTIME DESTINATION .)

if(ZWO_USE_MOCK_SDK)
    install(TARGETS zwo_mock_sdk LIBRARY DESTINATION . RUNTIME DESTINATION .)
else()
    install(FILES ${ZWO_SDK_RUNTIME_FILES} DESTINATION .)
endif()

install(FILES
    "${PROJECT_SOURCE_DIR}/LICENSE"
    DESTINATION licenses RENAME zwo-asi-microscopy-LICENSE.txt)
install(FILES
    "${PROJECT_SOURCE_DIR}/third_party/ZWO_SDK_LICENSE.txt"
    DESTINATION licenses)
if(DEFINED mmdevice_SOURCE_DIR)
    install(FILES "${mmdevice_SOURCE_DIR}/license.txt"
        DESTINATION licenses RENAME MMDevice-LICENSE.txt)
endif()
install(FILES "${PROJECT_SOURCE_DIR}/packaging/README-INSTALL.txt" DESTINATION .)
if(ZWO_PLATFORM MATCHES "^linux")
    install(FILES "${PROJECT_SOURCE_DIR}/packaging/linux/asi.rules" DESTINATION linux)
endif()

set(_zwo_pkg_suffix "")
if(ZWO_USE_MOCK_SDK)
    set(_zwo_pkg_suffix "-MOCK-SDK-not-for-hardware")
endif()

set(CPACK_GENERATOR "ZIP")
set(CPACK_PACKAGE_NAME "zwo-asi-microscopy")
set(CPACK_PACKAGE_VENDOR "the zwo-asi-microscopy contributors")
set(CPACK_PACKAGE_VERSION "${PROJECT_VERSION}")
set(CPACK_PACKAGE_FILE_NAME
    "zwo-asi-microscopy-${PROJECT_VERSION}-di${MM_DEVICE_INTERFACE_VERSION}-${ZWO_PLATFORM}${_zwo_pkg_suffix}")
set(CPACK_PACKAGE_DIRECTORY "${PROJECT_BINARY_DIR}/dist")
set(CPACK_INCLUDE_TOPLEVEL_DIRECTORY ON)
set(CPACK_STRIP_FILES OFF)
include(CPack)
