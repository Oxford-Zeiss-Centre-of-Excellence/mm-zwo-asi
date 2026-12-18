# C++ tests (ctest). Python tests (pytest, tests/python) run separately via
# `pixi run test`, because they need the pymmcore-plus environment.

add_executable(test_core_pure core/test_pure.cpp core/mini_test.hpp)
target_link_libraries(test_core_pure PRIVATE zwo::core)
add_test(NAME core.pure COMMAND test_core_pure)

# Directory with the ASICamera2 runtime (real or fake) for Windows DLL lookup.
set(_zwo_runtime_path "PATH=path_list_prepend:${ZWO_ADAPTER_OUTPUT_DIR}")
if(NOT ZWO_USE_FAKE_SDK AND DEFINED ZWO_SDK_DIR)
    set(_zwo_runtime_path "PATH=path_list_prepend:${ZWO_SDK_DIR}")
endif()
set_tests_properties(core.pure PROPERTIES ENVIRONMENT_MODIFICATION "${_zwo_runtime_path}")

if(ZWO_USE_FAKE_SDK)
    add_executable(test_core_fake core/test_camera_fake.cpp core/mini_test.hpp)
    target_link_libraries(test_core_fake PRIVATE zwo::core zwo::fake_sdk)

    foreach(_model IN ITEMS asi6200mm synthetic12)
        add_test(NAME core.fake.${_model} COMMAND test_core_fake)
        set_tests_properties(core.fake.${_model} PROPERTIES
            ENVIRONMENT "ZWO_FAKE_MODEL=${_model};ZWO_FAKE_TIME_SCALE=0.01;ZWO_FAKE_FIXTURE="
            ENVIRONMENT_MODIFICATION "${_zwo_runtime_path}"
            TIMEOUT 120)
    endforeach()
endif()
