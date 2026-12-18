# C++ tests (ctest + doctest). Python tests (pytest, tests/python) run separately
# via `pixi run test`, because they need the pymmcore-plus environment.
#
# Every doctest TEST_CASE becomes its own ctest test (doctest_discover_tests):
#   core.pure.<case>                 pure functions, any build
#   core.mock.asi6200mm.<case>       camera tests on the mock SDK, ASI6200 model
#   core.mock.synthetic12.<case>     the same tests, 12-bit trigger-camera model
# so `ctest --preset win-mock -R rule3` runs just the Rule 3 tests.

include(TestDependencies)

# Directory with the ASICamera2 runtime (real or mock) for Windows DLL lookup.
set(_zwo_runtime_dir "${ZWO_ADAPTER_OUTPUT_DIR}")
if(NOT ZWO_USE_MOCK_SDK AND DEFINED ZWO_SDK_DIR)
    set(_zwo_runtime_dir "${ZWO_SDK_DIR}")
endif()

# A test case that cannot apply to this camera prints "[ SKIP ]" and returns
# (tests/core/test_support.hpp); ctest then reports it as skipped.
set(_skip_regex "\\\\[ SKIP \\\\]")  # written into a .cmake file: escaped twice

# add_zwo_test(<exe> <prefix> SOURCES ... [ENV ...])
function(add_zwo_test exe prefix)
    cmake_parse_arguments(T "" "" "SOURCES;ENV;LIBS" ${ARGN})
    add_executable(${exe} ${T_SOURCES} core/test_support.hpp)
    target_link_libraries(${exe} PRIVATE zwo::core doctest::doctest ${T_LIBS})
    if(WIN32)
        # discovery runs the exe at build time: put the ASICamera2 DLL next to it
        add_custom_command(TARGET ${exe} POST_BUILD
            COMMAND ${CMAKE_COMMAND} -E copy_if_different $<TARGET_RUNTIME_DLLS:${exe}> $<TARGET_FILE_DIR:${exe}>
            COMMAND_EXPAND_LISTS)
    endif()
    doctest_discover_tests(${exe} TEST_PREFIX "${prefix}." ADD_LABELS 0)
    # Properties for every discovered case, applied after discovery
    # (doctest's PROPERTIES option cannot carry a list such as ENVIRONMENT).
    set(_props "${CMAKE_CURRENT_BINARY_DIR}/${exe}_properties.cmake")
    file(WRITE "${_props}"
        "set_tests_properties(\${${exe}_TESTS} PROPERTIES\n"
        "  ENVIRONMENT \"${T_ENV}\"\n"
        "  ENVIRONMENT_MODIFICATION \"PATH=path_list_prepend:${_zwo_runtime_dir}\"\n"
        "  SKIP_REGULAR_EXPRESSION \"${_skip_regex}\"\n"
        "  TIMEOUT 120)\n")
    set_property(DIRECTORY APPEND PROPERTY TEST_INCLUDE_FILES "${_props}")
endfunction()

add_zwo_test(test_core_pure core.pure SOURCES core/test_pure.cpp)

if(ZWO_USE_MOCK_SDK)
    # One executable per mock model, so each model is its own set of ctest tests.
    foreach(_model IN ITEMS asi6200mm synthetic12)
        add_zwo_test(test_core_mock_${_model} core.mock.${_model}
            SOURCES core/test_camera_mock.cpp
            LIBS zwo::mock_sdk
            ENV "ZWO_MOCK_MODEL=${_model}\\;ZWO_MOCK_TIME_SCALE=0.01\\;ZWO_MOCK_FIXTURE=")
    endforeach()
endif()
