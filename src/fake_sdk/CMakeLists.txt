# Fake ASICamera2: same file name and C API as ZWO's library, so the core and
# the adapter link against it exactly as they would against the real SDK.

# Embed the built-in synthetic models (same JSON schema as captured fixtures).
# MSVC limits one string literal to ~16 KB (C2026), so the JSON is split into
# adjacent raw-string pieces that the compiler concatenates.
function(zwo_embed_json file out_var)
  file(READ "${file}" text)
  string(LENGTH "${text}" len)
  set(result "")
  set(pos 0)
  while(pos LESS len)
    string(SUBSTRING "${text}" ${pos} 8000 piece)
    if(pos GREATER 0)
      string(APPEND result ")zwojson\"\n        R\"zwojson(")
    endif()
    string(APPEND result "${piece}")
    math(EXPR pos "${pos} + 8000")
  endwhile()
  set(${out_var} "${result}" PARENT_SCOPE)
endfunction()
zwo_embed_json("${CMAKE_CURRENT_SOURCE_DIR}/models/asi6200mm.json" ZWO_MODEL_ASI6200MM)
zwo_embed_json("${CMAKE_CURRENT_SOURCE_DIR}/models/synthetic12.json" ZWO_MODEL_SYNTHETIC12)
configure_file(fake_models.hpp.in "${CMAKE_CURRENT_BINARY_DIR}/generated/fake_models.hpp" @ONLY)
set_property(DIRECTORY APPEND PROPERTY CMAKE_CONFIGURE_DEPENDS
    models/asi6200mm.json models/synthetic12.json)

add_library(zwo_fake_sdk SHARED fake_asi.cpp zwo_fake.h)
add_library(zwo::asisdk ALIAS zwo_fake_sdk)
add_library(zwo::fake_sdk ALIAS zwo_fake_sdk)

target_include_directories(zwo_fake_sdk
    PUBLIC
        "${PROJECT_SOURCE_DIR}/third_party/zwo_sdk_include"
        "${CMAKE_CURRENT_SOURCE_DIR}"
    PRIVATE
        "${CMAKE_CURRENT_BINARY_DIR}/generated")
target_compile_features(zwo_fake_sdk PRIVATE cxx_std_17)
target_link_libraries(zwo_fake_sdk PRIVATE nlohmann_json::nlohmann_json Threads::Threads)
if(WIN32)
    # ASICamera2.h only adds __declspec(dllexport) when _WINDOWS is defined.
    target_compile_definitions(zwo_fake_sdk PRIVATE _WINDOWS)
endif()

set_target_properties(zwo_fake_sdk PROPERTIES
    OUTPUT_NAME ASICamera2                      # ASICamera2.dll / libASICamera2.so / .dylib
    RUNTIME_OUTPUT_DIRECTORY "${ZWO_ADAPTER_OUTPUT_DIR}"
    LIBRARY_OUTPUT_DIRECTORY "${ZWO_ADAPTER_OUTPUT_DIR}"
    ARCHIVE_OUTPUT_DIRECTORY "${PROJECT_BINARY_DIR}/lib")
if(APPLE)
    set_target_properties(zwo_fake_sdk PROPERTIES INSTALL_NAME_DIR "@rpath")
endif()

set(ZWO_SDK_RUNTIME_FILES "$<TARGET_FILE:zwo_fake_sdk>" PARENT_SCOPE)
