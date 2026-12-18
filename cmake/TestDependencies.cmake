# doctest (C++ tests). Same pattern as cmake/Dependencies.cmake: pixi's pinned
# conda-forge package first (pixi.toml: doctest 2.5.*), else the exact v2.5.3
# release, verified by SHA256.

FetchContent_Declare(doctest
    URL      https://github.com/doctest/doctest/archive/refs/tags/v2.5.3.tar.gz
    URL_HASH SHA256=174ebc4e769928959614789c5b4e9c3d0a0f81a62bb608756b127bfebfb21331
    DOWNLOAD_EXTRACT_TIMESTAMP TRUE
    FIND_PACKAGE_ARGS 2.4 CONFIG)
set(DOCTEST_NO_INSTALL ON CACHE BOOL "" FORCE)
set(DOCTEST_WITH_TESTS OFF CACHE BOOL "" FORCE)
FetchContent_MakeAvailable(doctest)

# doctest_discover_tests(): from the package config dir, or the fetched sources.
if(doctest_DIR AND EXISTS "${doctest_DIR}/doctest.cmake")
    include("${doctest_DIR}/doctest.cmake")
else()
    include("${doctest_SOURCE_DIR}/scripts/cmake/doctest.cmake")
endif()
