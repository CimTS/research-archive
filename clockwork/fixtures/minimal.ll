target datalayout = "e-p:64:64:64:64"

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
