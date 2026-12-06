#!/bin/bash
# Build X1 programs INSIDE the GPU-less sandbox (scripts/sandbox.sh). Compiles and links only; device code for gfx1201.
set -euo pipefail
Q=$HOME/Project-Atlas/X1; R=$HOME/Project-Atlas/Q0B/sdk/opt/rocm/core-10.2
CXX="$R/lib/llvm/bin/clang++"
CF=(-std=c++17 -O3 -Wall -Wextra -Wno-unused-parameter -D__HIP_PLATFORM_AMD__ -isystem "$R/include" -fno-rtlib-add-rpath)
HF=(-x hip --offload-arch=gfx1201 --rocm-path="$R")
B=$Q/build; mkdir -p "$B/real" "$B/cpu"
echo "compiler: $("$CXX" --version | head -1)"
for prog in atlas_c; do
  "$CXX" "${CF[@]}" "${HF[@]}" "$Q/src/$prog.cpp" -o "$B/real/$prog" -L"$R/lib" -lhipblas -lamdhip64
  "$CXX" "${CF[@]}" "${HF[@]}" -DATLAS_INSTRUMENTED "$Q/src/$prog.cpp" -o "$B/real/${prog}_instr" -L"$R/lib" -lhipblas -lamdhip64
done
"$CXX" "${CF[@]}" "${HF[@]}" "$Q/src/atlas_a.cpp" -o "$B/real/atlas_a" -L"$R/lib" -lhipblas -lamdhip64
G8=$HOME/Project-Atlas/Q0B/build/normal/include; G8L=$HOME/Project-Atlas/Q0B/stage/atlas-q0b/gemmul8/normal/lib
"$CXX" "${CF[@]}" "${HF[@]}" -isystem "$G8" "$Q/src/atlas_bw.cpp" -o "$B/real/atlas_bw" -L"$G8L" -lgemmul8 -L"$R/lib" -lhipblas -lamdhip64
# CPU unit tests of the element arithmetic (host compilation of the same header)
"$CXX" "${CF[@]}" "${HF[@]}" "$Q/tests/cpu_unit.cpp" -o "$B/cpu/cpu_unit" -L"$R/lib" -lhipblas -lamdhip64
echo "build ok"; sha256sum "$B"/real/* "$B"/cpu/*
