"""Static code-object evidence for named kernels, q1-v4 (reads/unpacks files only; never loads anything on a GPU).
For each kernel name: EVERY code-object file in the pinned runtime that defines it is examined (compressed bundles are unbundled
first); for each candidate the kernel's extent is disassembled with the SDK's llvm-objdump (--mcpu=gfx1201) and recorded with
the code-object sha256, the unbundled-ELF sha256, the address range, the sha256 of the instruction text (addresses and encodings
stripped), instruction-class counts, and excerpts (first lines of each class of interest). A name defined by candidates whose
instruction text differs is AMBIGUOUS; a name defined nowhere is MISSING. Tool identities are recorded.
Usage: python3 -I kernel_isa_v4.py <names.json> <workdir> <out.json>"""
import hashlib, json, os, re, subprocess, sys
H = os.path.expanduser("~"); RT = f"{H}/Project-Atlas/Q0B/stage/atlas-q0b/rt/opt/rocm/core-10.2"; B = f"{H}/Project-Atlas/Q0B/sdk/opt/rocm/core-10.2/lib/llvm/bin"
names = json.load(open(sys.argv[1])); W = sys.argv[2]; os.makedirs(W, exist_ok=True)
sha = lambda b: hashlib.sha256(b).hexdigest()
DIRS = (f"{RT}/lib/rocblas/library", f"{RT}/lib/hipblaslt/library/gfx1201")
cands = [os.path.join(d, f) for d in DIRS for f in sorted(os.listdir(d)) if f.endswith((".co", ".hsaco"))]
blobs = {c: open(c, "rb").read() for c in cands}
SFX = r"(?:_e32|_e64|_dpp|_sdwa)?(?![A-Za-z0-9_])"   # allow encoding suffixes, nothing else
CLS = {"v_wmma_iu8": r"\bv_wmma_i32_16x16x(16|32)_iu8" + SFX, "v_wmma_other": r"\bv_wmma_(?!i32_16x16x(16|32)_iu8)", "v_dot4_i8": r"\bv_dot4_i32_(i|u|iu)8" + SFX,
       "v_fma_f64": r"\bv_fma_f64" + SFX, "v_mul_f64": r"\bv_mul_f64" + SFX, "v_fma_f32": r"\b(v_fmac?_f32|v_pk_fma_f32)" + SFX,
       "v_mad_i32": r"\b(v_mad_(i|u)32_(i|u)24|v_mad_(i|u)32|v_mad_co_(i|u)64_(i|u)32)" + SFX, "global_load": r"\bglobal_load", "buffer_load": r"\bbuffer_load"}
EXCERPT = ("v_wmma_iu8", "v_wmma_other", "v_dot4_i8", "v_fma_f64", "v_fma_f32", "v_mad_i32")
def tool_id(p):
    v = subprocess.run([p, "--version"], capture_output=True, text=True).stdout.strip().split("\n")
    return {"path": os.path.relpath(p, H + "/Project-Atlas"), "sha256": sha(open(p, "rb").read()), "version": " | ".join(x.strip() for x in v if x.strip())[:200]}
def elf_of(c):
    e = os.path.join(W, os.path.basename(c) + ".elf")
    if not os.path.exists(e):
        if blobs[c][:4] == b"CCOB" or b"__CLANG_OFFLOAD_BUNDLE__" in blobs[c][:64]:
            subprocess.run([f"{B}/clang-offload-bundler", "-unbundle", "-type=o", "-targets=hipv4-amdgcn-amd-amdhsa--gfx1201", f"-input={c}", f"-output={e}"], check=False)
        else:
            open(e, "wb").write(blobs[c])
    return e
_syms = {}
def symbols(e):
    if e not in _syms:
        rows = []
        for l in subprocess.run([f"{B}/llvm-readelf", "-sW", e], capture_output=True, text=True).stdout.split("\n"):
            t = l.split()
            if len(t) >= 8 and t[3] == "FUNC":
                rows.append((int(t[1], 16), int(t[2]), t[7]))
        text = [l for l in subprocess.run([f"{B}/llvm-readelf", "-SW", e], capture_output=True, text=True).stdout.split("\n") if " .text " in l]
        tt = text[0].split() if text else []
        i = tt.index("PROGBITS") if "PROGBITS" in tt else None
        end = int(tt[i + 1], 16) + int(tt[i + 3], 16) if i is not None else None
        _syms[e] = (rows, end)
    return _syms[e]
def disasm(e, n):
    rows, end = symbols(e)
    mine = sorted({(a, s) for a, s, nm in rows if nm == n})
    if not mine:
        return None
    a, size = mine[0]
    stop = a + size if size else min([x for x, _, _ in rows if x > a] + ([end] if end else []))
    d = subprocess.run([f"{B}/llvm-objdump", "-d", "--mcpu=gfx1201", f"--start-address={a:#x}", f"--stop-address={stop:#x}", e], capture_output=True, text=True).stdout
    ins = [l for l in d.split("\n") if re.match(r"^\s+[a-z_0-9]+\s", l) and "//" in l]
    norm = "\n".join(l.split("//")[0].strip() for l in ins)
    return {"address_range": [hex(a), hex(stop)], "extent_rule": "symbol size" if size else "next FUNC symbol or end of .text",
            "instructions": len(ins), "instruction_text_sha256": sha(norm.encode()),
            "classes": {k: sum(1 for l in ins if re.search(p, l)) for k, p in CLS.items()},
            "excerpts": {k: [l.strip()[:120] for l in ins if re.search(CLS[k], l)][:8] for k in EXCERPT if any(re.search(CLS[k], l) for l in ins)},
            "first_instructions": [l.strip()[:120] for l in ins[:4]]}
out = {"tools": {"llvm-objdump": tool_id(f"{B}/llvm-objdump"), "llvm-readelf": tool_id(f"{B}/llvm-readelf"), "clang-offload-bundler": tool_id(f"{B}/clang-offload-bundler")},
       "reproduce": "python3 -I scripts/kernel_isa_v4.py <names.json> <workdir> <out.json>  (llvm-objdump -d --mcpu=gfx1201 --start-address/--stop-address over the unbundled ELF)",
       "kernels": {}}
for n in names:
    nb = n.encode()
    files = [c for c in cands if nb in blobs[c]] or [c for c in cands if blobs[c][:4] == b"CCOB" and nb in open(elf_of(c), "rb").read()]
    defs = []
    for f in files:
        e = elf_of(f); r = disasm(e, n)
        if r:
            defs.append(dict(r, code_object=os.path.relpath(f, RT), code_object_sha256=sha(blobs[f]), elf_sha256=sha(open(e, "rb").read())))
    texts = {d["instruction_text_sha256"] for d in defs}
    status = "MISSING" if not defs else ("AMBIGUOUS" if len(texts) > 1 else "RESOLVED")
    out["kernels"][n] = {"status": status, "definitions": defs}
json.dump(out, open(sys.argv[3], "w"), indent=1)
for n, r in out["kernels"].items():
    d = r["definitions"][0] if r["definitions"] else {}
    print(f"{r['status']:9s} defs={len(r['definitions'])} ins={d.get('instructions', 0):6d} wmma_iu8={d.get('classes', {}).get('v_wmma_iu8', '-')} fma64={d.get('classes', {}).get('v_fma_f64', '-')} fma32={d.get('classes', {}).get('v_fma_f32', '-')} {n[:60]}")
