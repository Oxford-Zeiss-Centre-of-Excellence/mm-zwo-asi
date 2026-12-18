// SPDX-License-Identifier: BSD-3-Clause
// Copyright (c) 2026, the mm-zwo-asi contributors
//
// A deliberately tiny test harness (no external dependency, so the template
// stays lean). TEST(name) registers a test; CHECK* record failures; SKIP()
// skips the rest of a test. Run `<exe> [substring]` to filter.
#pragma once

#include <cstdio>
#include <exception>
#include <functional>
#include <string>
#include <vector>

namespace mini {

struct Case {
    const char* name;
    std::function<void()> fn;
};

inline std::vector<Case>& registry() {
    static std::vector<Case> r;
    return r;
}
inline int& failures() {
    static int f = 0;
    return f;
}
struct Skip {
    std::string why;
};
struct Registrar {
    Registrar(const char* name, std::function<void()> fn) { registry().push_back({name, std::move(fn)}); }
};

inline int run_all(int argc, char** argv) {
    const std::string filter = argc > 1 ? argv[1] : "";
    int run = 0, skipped = 0, failed_tests = 0;
    for (const auto& c : registry()) {
        if (!filter.empty() && std::string(c.name).find(filter) == std::string::npos) continue;
        const int before = failures();
        std::printf("[ RUN  ] %s\n", c.name);
        std::fflush(stdout);
        try {
            c.fn();
        } catch (const Skip& s) {
            std::printf("[ SKIP ] %s: %s\n", c.name, s.why.c_str());
            ++skipped;
            continue;
        } catch (const std::exception& e) {
            std::printf("  unexpected exception: %s\n", e.what());
            ++failures();
        } catch (...) {
            std::printf("  unexpected non-std exception\n");
            ++failures();
        }
        ++run;
        if (failures() != before) {
            ++failed_tests;
            std::printf("[ FAIL ] %s\n", c.name);
        } else {
            std::printf("[  OK  ] %s\n", c.name);
        }
    }
    std::printf("\n%d run, %d skipped, %d failed\n", run, skipped, failed_tests);
    return failed_tests == 0 ? 0 : 1;
}

}  // namespace mini

#define MINI_CAT2(a, b) a##b
#define MINI_CAT(a, b) MINI_CAT2(a, b)
#define TEST(name)                                                                  \
    static void MINI_CAT(test_fn_, name)();                                         \
    static ::mini::Registrar MINI_CAT(test_reg_, name)(#name, &MINI_CAT(test_fn_, name)); \
    static void MINI_CAT(test_fn_, name)()

#define CHECK(cond)                                                                  \
    do {                                                                             \
        if (!(cond)) {                                                               \
            std::printf("  %s:%d: CHECK(%s) failed\n", __FILE__, __LINE__, #cond);   \
            ++::mini::failures();                                                    \
        }                                                                            \
    } while (0)

#define CHECK_EQ(a, b)                                                                              \
    do {                                                                                            \
        const auto mini_a_ = (a);                                                                   \
        const auto mini_b_ = (b);                                                                   \
        if (!(mini_a_ == mini_b_)) {                                                                \
            std::printf("  %s:%d: CHECK_EQ(%s, %s) failed: %lld vs %lld\n", __FILE__, __LINE__, #a, #b, \
                        static_cast<long long>(mini_a_), static_cast<long long>(mini_b_));          \
            ++::mini::failures();                                                                   \
        }                                                                                           \
    } while (0)

#define CHECK_THROWS(ExType, expr)                                                                 \
    do {                                                                                           \
        bool mini_thrown_ = false;                                                                 \
        try {                                                                                      \
            (void)(expr);                                                                          \
        } catch (const ExType&) {                                                                  \
            mini_thrown_ = true;                                                                   \
        }                                                                                          \
        if (!mini_thrown_) {                                                                       \
            std::printf("  %s:%d: expected %s from %s\n", __FILE__, __LINE__, #ExType, #expr);     \
            ++::mini::failures();                                                                  \
        }                                                                                          \
    } while (0)

#define SKIP(why) throw ::mini::Skip{why}

#define MINI_MAIN \
    int main(int argc, char** argv) { return ::mini::run_all(argc, argv); }
