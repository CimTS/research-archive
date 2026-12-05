target datalayout = "e-p:64:64:64:64"
declare void @llvm.assume(i1)
declare { i32, i1 } @llvm.sadd.with.overflow.i32(i32,i32)
define void @bounded_addresses(ptr noundef %p, i32 noundef %raw, i32 noundef %lane) {
entry:
  %a = and i32 %raw, -128
  %b = or i32 %a, 64
  %x = and i32 %lane, 31
  %off = add i32 %x, 32
  %i0 = add i32 %b, %x
  %w0 = sext i32 %i0 to i64
  %i1 = add i32 %b, %off
  %w1 = sext i32 %i1 to i64
  %p0 = getelementptr i64, ptr %p, i64 %w0
  store volatile i64 1, ptr %p0, align 1
  %p1 = getelementptr i64, ptr %p, i64 %w1
  store volatile i64 2, ptr %p1, align 1
  ret void
}
define i1 @bounded_overflow(ptr noundef %p, i32 noundef %raw, i32 noundef %lane) {
entry:
  %a = and i32 %raw, -128
  %b = or i32 %a, 64
  %x = and i32 %lane, 31
  %off = add i32 %x, 32
  %pair = call { i32, i1 } @llvm.sadd.with.overflow.i32(i32 %b, i32 %off)
  %flag = extractvalue { i32, i1 } %pair, 1
  ret i1 %flag
}
define i1 @bounded_mask_test(ptr noundef %p, i32 noundef %raw, i32 noundef %lane) {
entry:
  %a = and i32 %raw, -128
  %b = or i32 %a, 64
  %x = and i32 %lane, 31
  %off = add i32 %x, 32
  %common = and i32 %b, %off
  %any = icmp ne i32 %common, 0
  ret i1 %any
}
define void @range_param_addresses(ptr noundef %p, i32 noundef %raw, i32 noundef range(i32 0, 32) %lane) {
entry:
  %a = and i32 %raw, -128
  %b = or i32 %a, 64
  %off = add i32 %lane, 32
  %i0 = add i32 %b, %lane
  %w0 = sext i32 %i0 to i64
  %i1 = add i32 %b, %off
  %w1 = sext i32 %i1 to i64
  %p0 = getelementptr i64, ptr %p, i64 %w0
  store volatile i64 1, ptr %p0, align 1
  %p1 = getelementptr i64, ptr %p, i64 %w1
  store volatile i64 2, ptr %p1, align 1
  ret void
}
define i1 @range_param_overflow(ptr noundef %p, i32 noundef %raw, i32 noundef range(i32 0, 32) %lane) {
entry:
  %a = and i32 %raw, -128
  %b = or i32 %a, 64
  %off = add i32 %lane, 32
  %pair = call { i32, i1 } @llvm.sadd.with.overflow.i32(i32 %b, i32 %off)
  %flag = extractvalue { i32, i1 } %pair, 1
  ret i1 %flag
}
define i1 @range_param_mask_test(ptr noundef %p, i32 noundef %raw, i32 noundef range(i32 0, 32) %lane) {
entry:
  %a = and i32 %raw, -128
  %b = or i32 %a, 64
  %off = add i32 %lane, 32
  %common = and i32 %b, %off
  %any = icmp ne i32 %common, 0
  ret i1 %any
}
define void @assume_lane_addresses(ptr noundef %p, i32 noundef %raw, i32 noundef %lane) {
entry:
  %a = and i32 %raw, -128
  %b = or i32 %a, 64
  %ok = icmp ult i32 %lane, 32
  call void @llvm.assume(i1 %ok)
  %off = add i32 %lane, 32
  %i0 = add i32 %b, %lane
  %w0 = sext i32 %i0 to i64
  %i1 = add i32 %b, %off
  %w1 = sext i32 %i1 to i64
  %p0 = getelementptr i64, ptr %p, i64 %w0
  store volatile i64 1, ptr %p0, align 1
  %p1 = getelementptr i64, ptr %p, i64 %w1
  store volatile i64 2, ptr %p1, align 1
  ret void
}
define i1 @assume_lane_overflow(ptr noundef %p, i32 noundef %raw, i32 noundef %lane) {
entry:
  %a = and i32 %raw, -128
  %b = or i32 %a, 64
  %ok = icmp ult i32 %lane, 32
  call void @llvm.assume(i1 %ok)
  %off = add i32 %lane, 32
  %pair = call { i32, i1 } @llvm.sadd.with.overflow.i32(i32 %b, i32 %off)
  %flag = extractvalue { i32, i1 } %pair, 1
  ret i1 %flag
}
define i1 @assume_lane_mask_test(ptr noundef %p, i32 noundef %raw, i32 noundef %lane) {
entry:
  %a = and i32 %raw, -128
  %b = or i32 %a, 64
  %ok = icmp ult i32 %lane, 32
  call void @llvm.assume(i1 %ok)
  %off = add i32 %lane, 32
  %common = and i32 %b, %off
  %any = icmp ne i32 %common, 0
  ret i1 %any
}
define void @guard_lane_addresses(ptr noundef %p, i32 noundef %raw, i32 noundef %lane) {
entry:
  %a = and i32 %raw, -128
  %b = or i32 %a, 64
  %ok = icmp ult i32 %lane, 32
  br i1 %ok, label %valid, label %exit
valid:
  %off = add i32 %lane, 32
  %i0 = add i32 %b, %lane
  %w0 = sext i32 %i0 to i64
  %i1 = add i32 %b, %off
  %w1 = sext i32 %i1 to i64
  %p0 = getelementptr i64, ptr %p, i64 %w0
  store volatile i64 1, ptr %p0, align 1
  %p1 = getelementptr i64, ptr %p, i64 %w1
  store volatile i64 2, ptr %p1, align 1
  ret void
exit:
  ret void
}
define i1 @guard_lane_overflow(ptr noundef %p, i32 noundef %raw, i32 noundef %lane) {
entry:
  %a = and i32 %raw, -128
  %b = or i32 %a, 64
  %ok = icmp ult i32 %lane, 32
  br i1 %ok, label %valid, label %exit
valid:
  %off = add i32 %lane, 32
  %pair = call { i32, i1 } @llvm.sadd.with.overflow.i32(i32 %b, i32 %off)
  %flag = extractvalue { i32, i1 } %pair, 1
  ret i1 %flag
exit:
  ret i1 false
}
define i1 @guard_lane_mask_test(ptr noundef %p, i32 noundef %raw, i32 noundef %lane) {
entry:
  %a = and i32 %raw, -128
  %b = or i32 %a, 64
  %ok = icmp ult i32 %lane, 32
  br i1 %ok, label %valid, label %exit
valid:
  %off = add i32 %lane, 32
  %common = and i32 %b, %off
  %any = icmp ne i32 %common, 0
  ret i1 %any
exit:
  ret i1 false
}
define void @or_fields_addresses(ptr noundef %p, i32 noundef %raw, i32 noundef %lane) {
entry:
  %a = and i32 %raw, -128
  %b = or i32 %a, 64
  %x = and i32 %lane, 31
  %off = add i32 %x, 32
  %i0 = or disjoint i32 %b, %x
  %w0 = sext i32 %i0 to i64
  %i1 = or disjoint i32 %b, %off
  %w1 = sext i32 %i1 to i64
  %p0 = getelementptr i64, ptr %p, i64 %w0
  store volatile i64 1, ptr %p0, align 1
  %p1 = getelementptr i64, ptr %p, i64 %w1
  store volatile i64 2, ptr %p1, align 1
  ret void
}
define i1 @or_fields_overflow(ptr noundef %p, i32 noundef %raw, i32 noundef %lane) {
entry:
  %a = and i32 %raw, -128
  %b = or i32 %a, 64
  %x = and i32 %lane, 31
  %off = add i32 %x, 32
  %pair = call { i32, i1 } @llvm.sadd.with.overflow.i32(i32 %b, i32 %off)
  %flag = extractvalue { i32, i1 } %pair, 1
  ret i1 %flag
}
define i1 @or_fields_mask_test(ptr noundef %p, i32 noundef %raw, i32 noundef %lane) {
entry:
  %a = and i32 %raw, -128
  %b = or i32 %a, 64
  %x = and i32 %lane, 31
  %off = add i32 %x, 32
  %common = and i32 %b, %off
  %any = icmp ne i32 %common, 0
  ret i1 %any
}
define void @proved_flags_addresses(ptr noundef %p, i32 noundef %raw, i32 noundef %lane) {
entry:
  %a = and i32 %raw, -128
  %b = or i32 %a, 64
  %x = and i32 %lane, 31
  %off = add i32 %x, 32
  %i0 = add nuw nsw i32 %b, %x
  %w0 = sext i32 %i0 to i64
  %i1 = add nuw nsw i32 %b, %off
  %w1 = sext i32 %i1 to i64
  %p0 = getelementptr i64, ptr %p, i64 %w0
  store volatile i64 1, ptr %p0, align 1
  %p1 = getelementptr i64, ptr %p, i64 %w1
  store volatile i64 2, ptr %p1, align 1
  ret void
}
define i1 @proved_flags_overflow(ptr noundef %p, i32 noundef %raw, i32 noundef %lane) {
entry:
  %a = and i32 %raw, -128
  %b = or i32 %a, 64
  %x = and i32 %lane, 31
  %off = add i32 %x, 32
  %pair = call { i32, i1 } @llvm.sadd.with.overflow.i32(i32 %b, i32 %off)
  %flag = extractvalue { i32, i1 } %pair, 1
  ret i1 %flag
}
define i1 @proved_flags_mask_test(ptr noundef %p, i32 noundef %raw, i32 noundef %lane) {
entry:
  %a = and i32 %raw, -128
  %b = or i32 %a, 64
  %x = and i32 %lane, 31
  %off = add i32 %x, 32
  %common = and i32 %b, %off
  %any = icmp ne i32 %common, 0
  ret i1 %any
}
define void @weak_alignment_addresses(ptr noundef %p, i32 noundef %raw, i32 noundef %lane) {
entry:
  %a = and i32 %raw, -64
  %b = or i32 %a, 32
  %x = and i32 %lane, 31
  %off = add i32 %x, 32
  %i0 = add i32 %b, %x
  %w0 = sext i32 %i0 to i64
  %i1 = add i32 %b, %off
  %w1 = sext i32 %i1 to i64
  %p0 = getelementptr i64, ptr %p, i64 %w0
  store volatile i64 1, ptr %p0, align 1
  %p1 = getelementptr i64, ptr %p, i64 %w1
  store volatile i64 2, ptr %p1, align 1
  ret void
}
define i1 @weak_alignment_overflow(ptr noundef %p, i32 noundef %raw, i32 noundef %lane) {
entry:
  %a = and i32 %raw, -64
  %b = or i32 %a, 32
  %x = and i32 %lane, 31
  %off = add i32 %x, 32
  %pair = call { i32, i1 } @llvm.sadd.with.overflow.i32(i32 %b, i32 %off)
  %flag = extractvalue { i32, i1 } %pair, 1
  ret i1 %flag
}
define i1 @weak_alignment_mask_test(ptr noundef %p, i32 noundef %raw, i32 noundef %lane) {
entry:
  %a = and i32 %raw, -64
  %b = or i32 %a, 32
  %x = and i32 %lane, 31
  %off = add i32 %x, 32
  %common = and i32 %b, %off
  %any = icmp ne i32 %common, 0
  ret i1 %any
}
define void @unbounded_lane_addresses(ptr noundef %p, i32 noundef %raw, i32 noundef %lane) {
entry:
  %a = and i32 %raw, -128
  %b = or i32 %a, 64
  %off = add i32 %lane, 32
  %i0 = add i32 %b, %lane
  %w0 = sext i32 %i0 to i64
  %i1 = add i32 %b, %off
  %w1 = sext i32 %i1 to i64
  %p0 = getelementptr i64, ptr %p, i64 %w0
  store volatile i64 1, ptr %p0, align 1
  %p1 = getelementptr i64, ptr %p, i64 %w1
  store volatile i64 2, ptr %p1, align 1
  ret void
}
define i1 @unbounded_lane_overflow(ptr noundef %p, i32 noundef %raw, i32 noundef %lane) {
entry:
  %a = and i32 %raw, -128
  %b = or i32 %a, 64
  %off = add i32 %lane, 32
  %pair = call { i32, i1 } @llvm.sadd.with.overflow.i32(i32 %b, i32 %off)
  %flag = extractvalue { i32, i1 } %pair, 1
  ret i1 %flag
}
define i1 @unbounded_lane_mask_test(ptr noundef %p, i32 noundef %raw, i32 noundef %lane) {
entry:
  %a = and i32 %raw, -128
  %b = or i32 %a, 64
  %off = add i32 %lane, 32
  %common = and i32 %b, %off
  %any = icmp ne i32 %common, 0
  ret i1 %any
}
define void @cross_limit_addresses(ptr noundef %p, i32 noundef %raw, i32 noundef %lane) {
entry:
  %a = and i32 %raw, -128
  %b = or i32 %a, 64
  %x = and i32 %lane, 31
  %off = add i32 %x, 64
  %i0 = add i32 %b, %x
  %w0 = sext i32 %i0 to i64
  %i1 = add i32 %b, %off
  %w1 = sext i32 %i1 to i64
  %p0 = getelementptr i64, ptr %p, i64 %w0
  store volatile i64 1, ptr %p0, align 1
  %p1 = getelementptr i64, ptr %p, i64 %w1
  store volatile i64 2, ptr %p1, align 1
  ret void
}
define i1 @cross_limit_overflow(ptr noundef %p, i32 noundef %raw, i32 noundef %lane) {
entry:
  %a = and i32 %raw, -128
  %b = or i32 %a, 64
  %x = and i32 %lane, 31
  %off = add i32 %x, 64
  %pair = call { i32, i1 } @llvm.sadd.with.overflow.i32(i32 %b, i32 %off)
  %flag = extractvalue { i32, i1 } %pair, 1
  ret i1 %flag
}
define i1 @cross_limit_mask_test(ptr noundef %p, i32 noundef %raw, i32 noundef %lane) {
entry:
  %a = and i32 %raw, -128
  %b = or i32 %a, 64
  %x = and i32 %lane, 31
  %off = add i32 %x, 64
  %common = and i32 %b, %off
  %any = icmp ne i32 %common, 0
  ret i1 %any
}
define void @wide_basis_addresses(ptr noundef %p, i32 noundef %raw, i32 noundef %lane) {
entry:
  %a = and i32 %raw, -128
  %b = or i32 %a, 64
  %x = and i32 %lane, 31
  %off = add i32 %x, 32
  %bw = sext i32 %b to i64
  %xw = zext i32 %x to i64
  %w0 = add i64 %bw, %xw
  %w1 = add i64 %w0, 32
  %p0 = getelementptr i64, ptr %p, i64 %w0
  store volatile i64 1, ptr %p0, align 1
  %p1 = getelementptr i64, ptr %p, i64 %w1
  store volatile i64 2, ptr %p1, align 1
  ret void
}
define i1 @wide_basis_overflow(ptr noundef %p, i32 noundef %raw, i32 noundef %lane) {
entry:
  %a = and i32 %raw, -128
  %b = or i32 %a, 64
  %x = and i32 %lane, 31
  %off = add i32 %x, 32
  %pair = call { i32, i1 } @llvm.sadd.with.overflow.i32(i32 %b, i32 %off)
  %flag = extractvalue { i32, i1 } %pair, 1
  ret i1 %flag
}
define i1 @wide_basis_mask_test(ptr noundef %p, i32 noundef %raw, i32 noundef %lane) {
entry:
  %a = and i32 %raw, -128
  %b = or i32 %a, 64
  %x = and i32 %lane, 31
  %off = add i32 %x, 32
  %common = and i32 %b, %off
  %any = icmp ne i32 %common, 0
  ret i1 %any
}
