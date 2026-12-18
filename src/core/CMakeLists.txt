# zwo::core — portable C++17 wrapper over ASICamera2. No Micro-Manager dependency.
add_library(zwo_core STATIC
    camera.cpp
    include/zwo/camera.hpp)
add_library(zwo::core ALIAS zwo_core)

target_include_directories(zwo_core PUBLIC
    "$<BUILD_INTERFACE:${CMAKE_CURRENT_SOURCE_DIR}/include>")
target_compile_features(zwo_core PUBLIC cxx_std_17)
target_link_libraries(zwo_core PUBLIC zwo::asisdk Threads::Threads)
set_target_properties(zwo_core PROPERTIES POSITION_INDEPENDENT_CODE ON)

if(MSVC)
    target_compile_options(zwo_core PRIVATE /W4 /permissive-)
else()
    target_compile_options(zwo_core PRIVATE -Wall -Wextra -Wpedantic)
endif()
