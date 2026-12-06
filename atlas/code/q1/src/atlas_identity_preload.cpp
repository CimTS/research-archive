// Project Atlas — in-process device-identity gate for the unmodified, pinned GEMMul8 test harness.
// Loaded with LD_PRELOAD. The first call to ANY gated HIP/BLAS entry point — runtime initialisation, device queries,
// device selection, allocation (device, pinned host, pool), stream/event creation, module loading, kernel launch,
// BLAS handle creation — runs the identity check once, in the benchmark process, BEFORE the real function is reached.
// On failure the process exits with status 86 (87: a real symbol could not be resolved) before the call proceeds.
// The check's own HIP queries call the real functions directly; a library-internal call back into a gated symbol
// during the check passes straight through (re-entrancy guard), so it cannot deadlock.
// Configuration (all required unless noted):
//   ATLAS_DEVICE_PCI            expected PCI address, e.g. <gpu-pci>
//   ATLAS_EXPECT_POWER_CAP_UW   expected hwmon power1_cap in microwatts, e.g. 210000000
//   ATLAS_BACKEND_SETTING       declared ROCBLAS_USE_HIPBLASLT setting: unset | 0 | 1
//   ATLAS_IDENTITY_LOG          path of a new JSONL file (must not exist) receiving the hash-chained identity record
//   ATLAS_ALLOW_UNVERIFIED_EXCLUSIVITY=1   optional; otherwise an unreadable KFD process table rejects
//   ATLAS_SYSFS_ROOT            CPU-TEST BUILD ONLY (compiled out of the deployable library)
#include <dlfcn.h>
#include <hip/hip_runtime_api.h>
#include <hipblas/hipblas.h>
#include <hipblaslt/hipblaslt.h>
#include <rocblas/rocblas.h>
#include <unistd.h>
#include <chrono>
#include <mutex>
#include <thread>
#include "atlas_core.hpp"

using namespace atlas;

namespace {
std::once_flag g_once;
const char* g_first_caller = "";
thread_local bool t_in_check = false;

template <class F> F real(const char* name) {
    void* p = dlsym(RTLD_NEXT, name);
    if (!p) { std::fprintf(stderr, "atlas-identity: cannot resolve real %s\n", name); _exit(87); }
    return reinterpret_cast<F>(p);
}
void sleep_ms(int ms) { std::this_thread::sleep_for(std::chrono::milliseconds(ms)); }
std::string env(const char* k) { const char* v = std::getenv(k); return v ? v : ""; }
std::string self_path() { Dl_info i; if (dladdr((void*)&sleep_ms, &i) && i.dli_fname) return i.dli_fname; return ""; }

void validate() {
    IdentityExpect e; e.pci = norm_pci(env("ATLAS_DEVICE_PCI"));
    std::string cap = env("ATLAS_EXPECT_POWER_CAP_UW"); e.power_cap_uw = cap.empty() ? -1 : std::atoll(cap.c_str());
    e.allow_unverified_exclusivity = env("ATLAS_ALLOW_UNVERIFIED_EXCLUSIVITY") == "1";
    std::string root = "/sys";
#ifdef ATLAS_TEST_BUILD
    if (!env("ATLAS_SYSFS_ROOT").empty()) root = env("ATLAS_SYSFS_ROOT");
#endif
    std::string log = env("ATLAS_IDENTITY_LOG");
    IdentityObs o; o.rocr_visible = env("ROCR_VISIBLE_DEVICES");
    const char* be = std::getenv("ROCBLAS_USE_HIPBLASLT"); o.backend_env = backend_env_value(be);
    o.backend_arg = env("ATLAS_BACKEND_SETTING");
    std::vector<std::string> reasons;
    if (log.empty()) reasons.push_back("ATLAS_IDENTITY_LOG not set");
    if (o.backend_arg != "unset" && o.backend_arg != "0" && o.backend_arg != "1") reasons.push_back("ATLAS_BACKEND_SETTING must be unset|0|1");
    Recorder rec; if (!log.empty() && !rec.open(log)) reasons.push_back("cannot create ATLAS_IDENTITY_LOG (must not exist)");
    if (reasons.empty()) {
        sysfs_observe(root, e, o, (long long)getpid(), 10, 100, sleep_ms);
        reasons = identity_pre_hip(o, e);
    }
    if (reasons.empty()) {
        o.hip_called = true;
        int cnt = -1; if (real<hipError_t (*)(int*)>("hipGetDeviceCount")(&cnt) != hipSuccess) cnt = -1; o.hip_count = cnt;
        char bus[64] = {0}; if (real<hipError_t (*)(char*, int, int)>("hipDeviceGetPCIBusId")(bus, sizeof bus, 0) == hipSuccess) o.hip_pci = bus;
        int dev = -1; o.by_pci_status = (int)real<hipError_t (*)(int*, const char*)>("hipDeviceGetByPCIBusId")(&dev, e.pci.c_str()); o.by_pci_dev = dev;
        hipDeviceProp_t prop; std::memset(&prop, 0, sizeof prop);
        if (real<hipError_t (*)(hipDeviceProp_t*, int)>("hipGetDevicePropertiesR0600")(&prop, 0) == hipSuccess) o.arch = prop.gcnArchName;
        hipUUID u; if (real<hipError_t (*)(hipUUID*, int)>("hipDeviceGetUuid")(&u, 0) == hipSuccess) { char hx[40]; for (int i = 0; i < 16; ++i) std::snprintf(hx + 2*i, 3, "%02x", (unsigned char)u.bytes[i]); o.uuid = std::string(hx, 32); }
        reasons = identity_post_hip(o, e);
    }
    Json id = Json::obj(); id["kind"] = Json("identity"); id["mechanism"] = Json("atlas_identity_preload"); id["ok"] = Json(reasons.empty());
    Json ra = Json::arr(); for (auto& s : reasons) ra.push(Json(s)); id["reasons"] = ra; id["first_gated_call"] = Json(g_first_caller);
    id["expected_pci"] = Json(e.pci); id["hip_pci"] = Json(o.hip_pci); id["uuid"] = Json(o.uuid); id["gcn_arch"] = Json(o.arch);
    id["power_cap_uw"] = Json(o.power_cap_uw); id["expected_power_cap_uw"] = Json(e.power_cap_uw); id["backend_setting"] = Json(o.backend_arg);
    id["rocblas_use_hipblaslt_env"] = Json(be ? be : "(unset)"); id["rocr_visible_devices"] = Json(o.rocr_visible); id["hip_device_count"] = Json(o.hip_count);
    id["kfd_ordinal"] = Json(o.kfd_ordinal); id["kfd_uuid"] = Json(o.kfd_uuid);
    id["busy_max_seen"] = Json(o.busy_max_seen); id["vram_used"] = Json(o.vram_used); id["other_procs_on_gpu"] = Json(o.other_procs_on_gpu);
    id["hip_initialised_by_check"] = Json(o.hip_called); id["binary_sha256"] = Json(sha256_file("/proc/self/exe")); id["suite_sha256"] = Json("n/a (GEMMul8 harness)");
    id["shim_path"] = Json(self_path()); id["shim_sha256"] = Json(sha256_file(self_path())); id["loaded_libraries"] = loaded_library_hashes();
    id["sysfs_root"] = Json(root); id["busy_max"] = Json(e.busy_max); id["vram_max_bytes"] = Json(e.vram_max); id["allow_unverified_exclusivity"] = Json(e.allow_unverified_exclusivity);
#ifdef ATLAS_TEST_BUILD
    id["build_variant"] = Json("cpu-test (ATLAS_SYSFS_ROOT enabled)");
#else
    id["build_variant"] = Json("deploy");
#endif
    rec.write(id); rec.close();
    if (!reasons.empty()) {
        for (auto& s : reasons) std::fprintf(stderr, "atlas-identity: rejected: %s\n", s.c_str());
        std::fflush(stderr); _exit(86);
    }
    std::fprintf(stderr, "atlas-identity: device %s verified (first gated call: %s)\n", e.pci.c_str(), g_first_caller);
}
inline void gate(const char* who) {
    if (t_in_check) return;  // a library-internal call made during the check itself
    std::call_once(g_once, [who] { t_in_check = true; g_first_caller = who; validate(); t_in_check = false; });
}
}  // namespace

#define GATED(ret, name, params, args)                                               \
    extern "C" ret name params {                                                     \
        gate(#name);                                                                 \
        static auto fn = real<ret(*) params>(#name);                                 \
        return fn args;                                                              \
    }

// runtime initialisation, device queries and selection
GATED(hipError_t, hipInit, (unsigned f), (f))
GATED(hipError_t, hipGetDeviceCount, (int* c), (c))
GATED(hipError_t, hipGetDevice, (int* d), (d))
GATED(hipError_t, hipSetDevice, (int d), (d))
GATED(hipError_t, hipGetDevicePropertiesR0600, (hipDeviceProp_tR0600* p, int d), (p, d))
GATED(hipError_t, hipDeviceGetAttribute, (int* v, hipDeviceAttribute_t a, int d), (v, a, d))
GATED(hipError_t, hipDriverGetVersion, (int* v), (v))
GATED(hipError_t, hipRuntimeGetVersion, (int* v), (v))
GATED(hipError_t, hipMemGetInfo, (size_t* f, size_t* t), (f, t))
GATED(hipError_t, hipPointerGetAttributes, (hipPointerAttribute_t* a, const void* p), (a, p))
GATED(hipError_t, hipDeviceReset, (void), ())
GATED(hipError_t, hipCtxCreate, (hipCtx_t* c, unsigned f, hipDevice_t d), (c, f, d))
// allocation and freeing (hipFree(0) initialises a context)
GATED(hipError_t, hipMalloc, (void** p, size_t s), (p, s))
GATED(hipError_t, hipMallocAsync, (void** p, size_t s, hipStream_t st), (p, s, st))
GATED(hipError_t, hipMallocManaged, (void** p, size_t s, unsigned f), (p, s, f))
GATED(hipError_t, hipMallocPitch, (void** p, size_t* pitch, size_t w, size_t h), (p, pitch, w, h))
GATED(hipError_t, hipExtMallocWithFlags, (void** p, size_t s, unsigned f), (p, s, f))
GATED(hipError_t, hipHostMalloc, (void** p, size_t s, unsigned f), (p, s, f))
GATED(hipError_t, hipMallocHost, (void** p, size_t s), (p, s))
GATED(hipError_t, hipHostAlloc, (void** p, size_t s, unsigned f), (p, s, f))
GATED(hipError_t, hipMemAllocHost, (void** p, size_t s), (p, s))
GATED(hipError_t, hipHostRegister, (void* p, size_t s, unsigned f), (p, s, f))
GATED(hipError_t, hipMallocFromPoolAsync, (void** p, size_t s, hipMemPool_t pool, hipStream_t st), (p, s, pool, st))
GATED(hipError_t, hipMemPoolCreate, (hipMemPool_t* p, const hipMemPoolProps* pr), (p, pr))
GATED(hipError_t, hipFree, (void* p), (p))
// streams, events, modules
GATED(hipError_t, hipStreamCreate, (hipStream_t* s), (s))
GATED(hipError_t, hipStreamCreateWithFlags, (hipStream_t* s, unsigned f), (s, f))
GATED(hipError_t, hipStreamCreateWithPriority, (hipStream_t* s, unsigned f, int pr), (s, f, pr))
GATED(hipError_t, hipEventCreate, (hipEvent_t* e), (e))
GATED(hipError_t, hipEventCreateWithFlags, (hipEvent_t* e, unsigned f), (e, f))
GATED(hipError_t, hipModuleLoad, (hipModule_t* m, const char* f), (m, f))
GATED(hipError_t, hipModuleLoadData, (hipModule_t* m, const void* i), (m, i))
// kernel launch
GATED(hipError_t, hipLaunchKernel, (const void* f, dim3 g, dim3 b, void** a, size_t sh, hipStream_t st), (f, g, b, a, sh, st))
GATED(hipError_t, hipExtLaunchKernel, (const void* f, dim3 g, dim3 b, void** a, size_t sh, hipStream_t st, hipEvent_t e0, hipEvent_t e1, int fl), (f, g, b, a, sh, st, e0, e1, fl))
GATED(hipError_t, hipLaunchCooperativeKernel, (const void* f, dim3 g, dim3 b, void** a, unsigned sh, hipStream_t st), (f, g, b, a, sh, st))
GATED(hipError_t, hipModuleLaunchKernel, (hipFunction_t f, unsigned gx, unsigned gy, unsigned gz, unsigned bx, unsigned by, unsigned bz, unsigned sh, hipStream_t st, void** kp, void** ex), (f, gx, gy, gz, bx, by, bz, sh, st, kp, ex))
// BLAS handles
GATED(hipblasStatus_t, hipblasCreate, (hipblasHandle_t* h), (h))
GATED(hipblasStatus_t, hipblasLtCreate, (hipblasLtHandle_t* h), (h))
GATED(rocblas_status, rocblas_create_handle, (rocblas_handle* h), (h))
