; Independent control for LLVM #221960's single-use high-half pattern.
target triple = "amdgcn-amd-amdhsa"
declare i32 @llvm.amdgcn.workitem.id.x()
define amdgpu_kernel void @highhalf(ptr addrspace(1) %x, ptr addrspace(1) %out) {
entry:
  %tid = call i32 @llvm.amdgcn.workitem.id.x()
  %a = getelementptr i32, ptr addrspace(1) %x, i32 %tid
  %v = load volatile i32, ptr addrspace(1) %a, align 4
  %sh = lshr i32 %v, 16
  %n = trunc i32 %sh to i16
  %hi = bitcast i16 %n to half
  %loi = trunc i32 %v to i16
  %lo = bitcast i16 %loi to half
  %s = fadd half %hi, %lo
  %dst = getelementptr half, ptr addrspace(1) %out, i32 %tid
  store volatile half %s, ptr addrspace(1) %dst, align 2
  ret void
}
