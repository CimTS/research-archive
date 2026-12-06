// Atlas dispatch marks (q1-v3): LD_PRELOAD interposer for the harness's roctx calls. Each roctxRangePushA / roctxRangePop /
// roctxMarkA writes one line "ATLAS-MARK <push|pop|mark> <label>" to stderr, flushed, and then forwards to the real roctx.
// With the HIP runtime's own kernel log on the same stream (AMD_LOG_LEVEL, "ShaderName : <kernel>"), every runtime-recorded
// kernel dispatch is bracketed by the label of the test that issued it. It makes no HIP call and touches no device.
#include <dlfcn.h>
#include <cstdio>
namespace {
template <class F> F next(const char* n) { return reinterpret_cast<F>(dlsym(RTLD_NEXT, n)); }
void emit(const char* kind, const char* label) { std::fprintf(stderr, "ATLAS-MARK %s %s\n", kind, label ? label : ""); std::fflush(stderr); }
}
extern "C" {
int roctxRangePushA(const char* m) { emit("push", m); static auto f = next<int (*)(const char*)>("roctxRangePushA"); return f ? f(m) : 0; }
int roctxRangePop() { emit("pop", ""); static auto f = next<int (*)()>("roctxRangePop"); return f ? f() : 0; }
void roctxMarkA(const char* m) { emit("mark", m); static auto f = next<void (*)(const char*)>("roctxMarkA"); if (f) f(m); }
}
