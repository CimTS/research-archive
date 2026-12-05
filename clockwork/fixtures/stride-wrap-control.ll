; GEP stride-delta control. Only the nsw promise differs between functions.
target triple = "amdgcn-amd-amdhsa"
declare i32 @llvm.amdgcn.workitem.id.x()
define amdgpu_kernel void @may_wrap(ptr addrspace(1) %indexes, ptr addrspace(1) %data) {
entry:
  %tid = call i32 @llvm.amdgcn.workitem.id.x()
  %addr = getelementptr i32, ptr addrspace(1) %indexes, i32 %tid
  %i = load volatile i32, ptr addrspace(1) %addr, align 4
  %w0 = sext i32 %i to i64
  %p0 = getelementptr inbounds [8 x i8], ptr addrspace(1) %data, i64 %w0
  %v0 = load volatile i32, ptr addrspace(1) %p0, align 4
  %i32 = add i32 %i, 32
  %w32 = sext i32 %i32 to i64
  %p32 = getelementptr inbounds [8 x i8], ptr addrspace(1) %data, i64 %w32
  %v32 = load volatile i32, ptr addrspace(1) %p32, align 4
  %i64 = add i32 %i, 64
  %w64 = sext i32 %i64 to i64
  %p64 = getelementptr inbounds [8 x i8], ptr addrspace(1) %data, i64 %w64
  %v64 = load volatile i32, ptr addrspace(1) %p64, align 4
  %i96 = add i32 %i, 96
  %w96 = sext i32 %i96 to i64
  %p96 = getelementptr inbounds [8 x i8], ptr addrspace(1) %data, i64 %w96
  %v96 = load volatile i32, ptr addrspace(1) %p96, align 4
  ret void
}

define amdgpu_kernel void @promised_nsw(ptr addrspace(1) %indexes, ptr addrspace(1) %data) {
entry:
  %tid = call i32 @llvm.amdgcn.workitem.id.x()
  %addr = getelementptr i32, ptr addrspace(1) %indexes, i32 %tid
  %i = load volatile i32, ptr addrspace(1) %addr, align 4
  %w0 = sext i32 %i to i64
  %p0 = getelementptr inbounds [8 x i8], ptr addrspace(1) %data, i64 %w0
  %v0 = load volatile i32, ptr addrspace(1) %p0, align 4
  %i32 = add nsw i32 %i, 32
  %w32 = sext i32 %i32 to i64
  %p32 = getelementptr inbounds [8 x i8], ptr addrspace(1) %data, i64 %w32
  %v32 = load volatile i32, ptr addrspace(1) %p32, align 4
  %i64 = add nsw i32 %i, 64
  %w64 = sext i32 %i64 to i64
  %p64 = getelementptr inbounds [8 x i8], ptr addrspace(1) %data, i64 %w64
  %v64 = load volatile i32, ptr addrspace(1) %p64, align 4
  %i96 = add nsw i32 %i, 96
  %w96 = sext i32 %i96 to i64
  %p96 = getelementptr inbounds [8 x i8], ptr addrspace(1) %data, i64 %w96
  %v96 = load volatile i32, ptr addrspace(1) %p96, align 4
  ret void
}
