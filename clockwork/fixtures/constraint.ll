declare void @llvm.assume(i1)
define i1 @dominating_bound(i32 noundef %x) {
  %ok = icmp ult i32 %x, 32
  call void @llvm.assume(i1 %ok)
  %weaker = icmp ult i32 %x, 33
  ret i1 %weaker
}
define i1 @unknown_bound(i32 noundef %x) {
  %test = icmp ult i32 %x, 33
  ret i1 %test
}
