# Lesson examples (docs/dev/cpp). Built into build/<preset>/examples/cpp, run
# with `pixi run example cpp-NN`, and run by ctest on the mock SDK.
foreach(_src IN ITEMS 00_hello 01_stream)
    add_executable(${_src} ${_src}.cpp)
    target_link_libraries(${_src} PRIVATE zwo::core)
    set_target_properties(${_src} PROPERTIES RUNTIME_OUTPUT_DIRECTORY "${PROJECT_BINARY_DIR}/examples/cpp")
    if(WIN32)
        # run straight from the folder: put the ASICamera2 DLL next to the exe
        add_custom_command(TARGET ${_src} POST_BUILD
            COMMAND ${CMAKE_COMMAND} -E copy_if_different $<TARGET_RUNTIME_DLLS:${_src}> $<TARGET_FILE_DIR:${_src}>
            COMMAND_EXPAND_LISTS)
    endif()
    if(ZWO_BUILD_TESTS AND ZWO_USE_MOCK_SDK)
        add_test(NAME example.cpp.${_src} COMMAND ${_src})
        set_tests_properties(example.cpp.${_src} PROPERTIES
            # 01 streams: real time, as on the camera (faster drops frames on the mock)
            ENVIRONMENT "ZWO_MOCK_TIME_SCALE=$<IF:$<STREQUAL:${_src},01_stream>,1,0.05>;ZWO_MOCK_FIXTURE="
            TIMEOUT 120)
    endif()
endforeach()
if(ZWO_BUILD_TESTS AND ZWO_USE_MOCK_SDK)
    set_tests_properties(example.cpp.00_hello PROPERTIES PASS_REGULAR_EXPRESSION "image: 9576 x 6388, RAW16")
    set_tests_properties(example.cpp.01_stream PROPERTIES
        PASS_REGULAR_EXPRESSION "20 frames in [0-9]+ ms, SDK dropped 0, finish code 0, mode now: idle.*mode now: idle")
endif()
