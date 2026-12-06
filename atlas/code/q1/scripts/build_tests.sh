#!/bin/bash
# Build Q1C CPU-only test artifacts INSIDE the GPU-less sandbox (scripts/sandbox.sh). Compiles and links only.
set -euo pipefail
Q=$HOME/Project-Atlas/Q1D; S=$HOME/Project-Atlas/Q0B/sdk/opt/rocm/core-10.2
CXX="$S/lib/llvm/bin/clang++"; CC="$S/lib/llvm/bin/clang"
CF=(-O2 -Wall -D__HIP_PLATFORM_AMD__ -isystem "$S/include" -fno-rtlib-add-rpath)
B=$Q/build/tests; mkdir -p "$B/nullhip"
python3 -I "$Q/tests/gen_null_hip.py" "$Q/tests/hip_imports.txt" "$Q/tests"
"$CC" -O2 -fPIC -c "$Q/tests/null_hip_generic.c" -o "$B/null_hip_generic.o"
"$CXX" -std=c++17 "${CF[@]}" -fPIC -c "$Q/tests/null_hip_special.cpp" -o "$B/null_hip_special.o"
"$CXX" -shared "$B/null_hip_generic.o" "$B/null_hip_special.o" -Wl,--version-script="$Q/tests/null_hip.map" -Wl,-soname,libamdhip64.so.7 -o "$B/nullhip/libamdhip64.so.7"
"$CXX" -std=c++17 "${CF[@]}" "$Q/tests/t_libpath.cpp" -o "$B/t_libpath" -L"$S/lib" -lhipblas -Wl,--allow-shlib-undefined
mkdir -p "$Q/build/real"
"$CXX" -std=c++17 "${CF[@]}" -fPIC -shared "$Q/src/atlas_dispatch_marks.cpp" -o "$Q/build/real/libatlas_dispatch_marks.so" -ldl
echo "build ok"; sha256sum "$B/nullhip/libamdhip64.so.7" "$B/t_libpath" "$Q/build/real/libatlas_dispatch_marks.so"
