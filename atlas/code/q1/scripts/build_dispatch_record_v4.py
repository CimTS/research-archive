"""q1-v4 dispatch record (Protocol Amendment 5). For one plain run, joins per issued test:
  test (q1.jsonl, hash chain verified) -> library-selected solution (hipBLASLt trace: sol-idx decoded through the pinned gfx1201
  solution tables; or "rocBLAS, no solution identifier logged") -> runtime-submitted kernels (HIP runtime "ShaderName : <k>" lines,
  AMD_LOG_LEVEL=3, AMD_LOG_MASK=2097280) -> synchronization (api_status, sync_status) -> numerical output (outcome, output_sha256)
  -> code object (static table from kernel_isa_v4.py: file, sha256, instruction-text hash, instruction classes).

Ranges: the dispatch-mark shim writes "ATLAS-MARK push|pop <label>". Labels starting "atlas:" are test ranges and must be at depth 0;
any other push (e.g. rocBLAS's own roctx ranges under ROCBLAS_LAYER) must be nested inside a test range and balanced. Kernels
submitted inside nested ranges belong to the enclosing test range.

REFUSES (exit 2, nothing written) on any of:
  R1 broken q1.jsonl chain                       R7 a main GEMM kernel whose data-type/transpose tokens contradict the test's path
  R2 unbalanced / mis-nested ranges              R8 a submitted main kernel MISSING from, or AMBIGUOUS in, the static table
  R3 test-range order != issued-test order       R9 hipBLASLt run: library-selected kernel absent from the submitted main kernels,
  R4 an issued test without a range                 or a submitted main kernel other than the selected one
  R5 a successful call with no main GEMM kernel   R10 hipBLASLt call count != issued tests (setting unset/1), or any hipBLASLt call (setting 0)
  R6 a library kernel submitted outside every     R11 a ShaderName line that cannot be parsed
     test range after the identity mark           R12 setting 0 and a selected/submitted kernel from the hipBLASLt library
Usage: python3 -I build_dispatch_record_v4.py <run-dir> <kernel_isa_v4.json> <hipblaslt-library-dir>"""
import hashlib, json, os, re, sys, zlib
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import msgpack_min as mp

def canon(o): return json.dumps(o, sort_keys=True, separators=(",", ":"), ensure_ascii=True)
def sha_file(p): return hashlib.sha256(open(p, "rb").read()).hexdigest()
def refuse(code, msg):
    sys.stderr.write(f"REFUSED {code}: {msg}\n"); sys.exit(2)

def load_chain(path):
    prev, recs = "0" * 64, []
    for n, line in enumerate(open(path, encoding="ascii").read().split("\n")):
        if not line: continue
        r = json.loads(line)
        if canon(r) != line: refuse("R1", f"q1.jsonl line {n} is not canonical")
        h = r.pop("record_hash")
        if r.get("seq") != n or r.get("prev_hash") != prev or hashlib.sha256((prev + "\n" + canon(r)).encode()).hexdigest() != h:
            refuse("R1", f"q1.jsonl hash chain broken at line {n}")
        r["record_hash"] = h; prev = h; recs.append(r)
    return recs, prev

MAIN = re.compile(r"^Cijk_A(ilk|lik)_B(ljk|jlk)_")
TOKENS = {"hipblasGemmEx.i8i32.TN": ("Alik_Bljk", ("_I8II_",)), "hipblasGemmStridedBatchedEx.i8i32.TN": ("Alik_Bljk", ("_I8II_",)),
          "hipblasDgemm.NN": ("Ailk_Bljk", ("_DB_", "_D_B_")), "hipblasSgemm.NN": ("Ailk_Bljk", ("_SB_", "_S_B_"))}
HELPER_RT = re.compile(r"^(__amd_rocclr_|amd_rocclr_)")

def solution_index(libdir):
    idx, files = {}, {}
    for f in sorted(os.listdir(libdir)):
        if f.startswith("TensileLibrary_") and f.endswith(".dat.zlib") and "lazy" not in f:
            raw = open(os.path.join(libdir, f), "rb").read(); files[f] = hashlib.sha256(raw).hexdigest()
            for s in mp.unpack(zlib.decompress(raw)).get("solutions", []):
                k = s.get("kernelName") or s.get("name")
                idx[s["index"]] = ("AMBIGUOUS", f) if s.get("index") in idx and idx[s["index"]][0] != k else (k, f)
    return idx, files

def hipblaslt_blocks(path):
    blocks, cur = [], {"layouts": [], "sol": []}
    if not os.path.exists(path): return blocks
    for line in open(path, errors="replace"):
        m = re.search(r"\[rocblaslt_matrix_layout_create\].*type=(\S+) rows=(\d+) cols=(\d+) ld=(\d+)", line)
        if m: cur["layouts"].append((m.group(1), int(m.group(2)), int(m.group(3)))); continue
        m = re.search(r"get(Best|All)Solutions\(\): sol-idx = (\d+)", line)
        if m: cur["sol"].append((m.group(1), int(m.group(2)))); continue
        if "[Api][rocblaslt_matmul]" in line:
            blocks.append(cur); cur = {"layouts": [], "sol": []}
    return blocks

def main(d, isa_path, libdir):
    out = os.path.join(d, "dispatch.jsonl")
    if os.path.exists(out): refuse("R0", "dispatch.jsonl exists")
    recs, head = load_chain(os.path.join(d, "q1.jsonl"))
    isa = json.load(open(isa_path))["kernels"]
    setting = next((r.get("backend_setting") for r in recs if r.get("kind") == "test"), None)
    # --- ranges
    test_ranges, order, stack, stray, saw_identity, bad_lines = {}, [], [], [], False, 0
    for n, line in enumerate(open(os.path.join(d, "stderr.txt"), encoding="utf-8", errors="replace").read().split("\n")):
        if line.startswith("ATLAS-MARK push "):
            lab = line[len("ATLAS-MARK push "):]
            if lab.startswith("atlas:"):
                if stack: refuse("R2", f"test range {lab} opened inside another range (stderr line {n})")
                if lab in test_ranges: refuse("R2", f"test range {lab} opened twice")
                test_ranges[lab] = []; order.append(lab)
            elif not stack:
                refuse("R2", f"library range opened outside any test range (stderr line {n}): {lab[:60]}")
            stack.append(lab)
        elif line.startswith("ATLAS-MARK pop"):
            if not stack: refuse("R2", f"pop without push (stderr line {n})")
            stack.pop()
        elif line.startswith("ATLAS-MARK mark atlas:identity-ok"):
            saw_identity = True
        elif "ShaderName" in line and "Graph ShaderName" not in line:
            m = re.search(r"ShaderName : (.+?)\s*$", line)
            if not m: bad_lines += 1; continue
            k = m.group(1)
            if stack: test_ranges[stack[0]].append(k)
            elif saw_identity and not HELPER_RT.match(k): stray.append(k)
    if bad_lines: refuse("R11", f"{bad_lines} unparseable ShaderName line(s)")
    if stack: refuse("R2", f"{len(stack)} range(s) left open")
    if stray: refuse("R6", f"{len(stray)} library kernel submission(s) outside every test range, e.g. {stray[0][:80]}")
    tests = [r for r in recs if r.get("kind") == "test" and r.get("roctx_label")]
    issued = [r for r in tests if r.get("outcome") != "UNSUPPORTED-DOC" and not r.get("derived_from")]
    labels = [r["roctx_label"] for r in issued]
    missing = [l for l in labels if l not in test_ranges]
    if missing: refuse("R4", f"{len(missing)} issued test(s) without a range, e.g. {missing[0]}")
    if order != labels: refuse("R3", "test-range order differs from the issued-test order in q1.jsonl")
    # --- library selection
    blocks = hipblaslt_blocks(os.path.join(d, "hipblaslt.log"))
    sidx, sfiles = solution_index(libdir)
    if setting in ("unset", "1") and len(blocks) != len(issued): refuse("R10", f"{len(blocks)} hipBLASLt calls for {len(issued)} issued tests")
    if setting == "0" and blocks: refuse("R10", f"setting 0 but {len(blocks)} hipBLASLt call(s)")
    lines, prev = [], "0" * 64
    def emit(o):
        nonlocal prev
        o = dict(o, seq=len(lines), prev_hash=prev); h = hashlib.sha256((prev + "\n" + canon(o)).encode()).hexdigest()
        o["record_hash"] = h; lines.append(canon(o)); prev = h
    emit({"kind": "dispatch-binding", "parser": "build_dispatch_record_v4", "parser_sha256": sha_file(os.path.abspath(__file__)),
          "q1_chain_head": head, "q1_records": len(recs), "backend_setting": setting, "stderr_sha256": sha_file(os.path.join(d, "stderr.txt")),
          "hipblaslt_log_sha256": sha_file(os.path.join(d, "hipblaslt.log")) if os.path.exists(os.path.join(d, "hipblaslt.log")) else None,
          "static_table_sha256": sha_file(isa_path), "solution_tables": len(sfiles), "solution_tables_sha256": hashlib.sha256(canon(sfiles).encode()).hexdigest(),
          "evidence_classes": "R (runtime-recorded submission) + L (library-selected solution, hipBLASLt) + S (static code content)"})
    for i, r in enumerate(issued):
        lab = r["roctx_label"]; path = r["path"]; ks = test_ranges[lab]
        mains = [k for k in ks if MAIN.match(k)]; helpers = [k for k in ks if not MAIN.match(k)]
        ok_call = r.get("api_status") == 0 and r.get("sync_status", 0) == 0
        if ok_call and not mains: refuse("R5", f"successful call {lab} has no main GEMM kernel submission")
        tr, dts = TOKENS[path]
        for k in mains:
            if tr not in k or not any(t in k for t in dts): refuse("R7", f"{lab}: submitted kernel contradicts the path ({k[:70]})")
        for k in set(mains):
            st = isa.get(k, {}).get("status", "MISSING")
            if st != "RESOLVED": refuse("R8", f"{lab}: kernel {st} in the static table ({k[:70]})")
        sel = {"library": "rocBLAS", "note": "no solution identifier logged"}
        if setting in ("unset", "1"):
            b = blocks[i]; route, sol = b["sol"][-1] if b["sol"] else (None, None)
            kname, tfile = sidx.get(sol, (None, None))
            if not kname or kname == "AMBIGUOUS": refuse("R9", f"{lab}: hipBLASLt solution {sol} not uniquely decodable")
            if ok_call and (kname not in mains or any(k != kname for k in mains)):
                refuse("R9", f"{lab}: selected {kname[:50]} vs submitted {[m[:50] for m in mains]}")
            sel = {"library": "hipBLASLt", "route": f"get{route}Solutions", "sol_idx": sol, "kernel": kname, "solution_table": tfile, "solution_table_sha256": sfiles[tfile]}
        else:
            for k in mains:
                if any("hipblaslt" in dd["code_object"] for dd in isa[k]["definitions"]): refuse("R12", f"{lab}: setting 0 submitted a hipBLASLt kernel")
        co = {k: {f: isa[k]["definitions"][0][f] for f in ("code_object", "code_object_sha256", "instruction_text_sha256", "instructions", "classes")} for k in sorted(set(mains))}
        emit({"kind": "dispatch", "roctx_label": lab, "test_id": r.get("test_id"), "path": path, "backend_setting": setting,
              "library_selected": sel, "runtime_submitted": {"main": mains, "helpers": helpers},
              "synchronization": {"api_status": r.get("api_status"), "sync_status": r.get("sync_status"), "completed": ok_call},
              "numerical": {"outcome": r.get("outcome"), "output_sha256": r.get("output_sha256"), "q1_record_hash": r.get("record_hash")},
              "code_object": co})
    open(out, "x").write("\n".join(lines) + "\n")
    print(json.dumps({"dispatch_records": len(lines) - 1, "chain_head": prev, "setting": setting,
                      "distinct_main_kernels": len({k for l in labels for k in test_ranges[l] if MAIN.match(k)})}))

if __name__ == "__main__":
    if len(sys.argv) != 4: sys.exit("usage: build_dispatch_record_v4.py <run-dir> <kernel_isa_v4.json> <hipblaslt-library-dir>")
    main(*sys.argv[1:])
