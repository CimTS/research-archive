; Preserve a divergent 16-bit producer and two widths of use; no host runtime.
target triple = "amdgcn-amd-amdhsa"
declare i32 @llvm.amdgcn.workitem.id.x()
define amdgpu_kernel void @divergent_zext(ptr addrspace(1) %x, ptr addrspace(1) %y, ptr addrspace(1) %out) {
entry:
  %tid = call i32 @llvm.amdgcn.workitem.id.x()
  %a = getelementptr i16, ptr addrspace(1) %x, i32 %tid
  %b = getelementptr i16, ptr addrspace(1) %y, i32 %tid
  %u = load volatile i16, ptr addrspace(1) %a, align 2
  %v = load volatile i16, ptr addrspace(1) %b, align 2
  %s = add i16 %u, %v
  %n = lshr i16 %s, 1
  store volatile i16 %n, ptr addrspace(1) %a, align 2
  %wide = zext i16 %n to i32
  %dst = getelementptr i32, ptr addrspace(1) %out, i32 %tid
  store volatile i32 %wide, ptr addrspace(1) %dst, align 4
  ret void
}
