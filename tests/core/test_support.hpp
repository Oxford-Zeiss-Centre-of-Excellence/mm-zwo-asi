// SPDX-License-Identifier: BSD-3-Clause
// Copyright (c) 2026, the zwo-asi-microscopy contributors
//
// Shared by the C++ tests: doctest, plus SKIP for test cases that do not apply
// to the camera model under test (doctest has no run-time skip). SKIP prints a
// marker that ctest's SKIP_REGULAR_EXPRESSION turns into "Skipped"
// (tests/CMakeLists.txt), then leaves the test case.
#pragma once

#include <doctest/doctest.h>

#include <cstdio>

#define SKIP(why)                                    \
    do {                                             \
        std::printf("[ SKIP ] %s\n", why);           \
        std::fflush(stdout);                         \
        return;                                      \
    } while (0)
