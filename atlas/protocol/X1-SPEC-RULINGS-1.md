# Project Atlas X1 — SPEC rulings 1 (written before any pilot run; resolve the ambiguities the independent verifier raised)

**Applies to:** `SPEC.md` (sha256 `f67ca4c7500c3fc7e50a0c64ded8ea106440ded842cde8e3d4e1e49b6ebc79d7`), which is not modified.
**Source of the issues:** `verifier/VERIFIER.md` §10. No GPU result had been seen when these rulings were made.

1. **Freivalds vectors (Track C and Track A):** r_v[l] = UNI(1, 13+v, l, 0, 0, 2^32−1) for v ∈ {0, 1}. That is two vectors, as SPEC §4 states for Track A; the same vectors apply to Track C.
2. **G at n = 4096:** FRE uses **freivalds+rows**, the REVISED-PROTOCOL §6.4 class for n > 1024: Freivalds with two vectors (false acceptance ≤ 2⁻⁶⁴) plus the R16 rows exhaustive-exact. C1 MIE and DRE are checked on the R16 rows that are written. The SPEC's "exhaustive-exact where feasible" is resolved in favour of the protocol class, and the verification method is reported with every result.
3. **G C1 at n = 1024:** MIE and DRE are checked exhaustively over every step file. This is a superset of the SPEC's R16 rows and is accepted.
4. **rows.txt:** one decimal row index per line, in R16 order, duplicates kept. It is written for every arm and size.
5. **W negative-control verdict:**
   - **flagged** is true when F̂ ≠ F (the exact value −2^75) for every arm run; this is the gating quantity.
   - For C1, MIE and DRE must also pass on steps 1–3, where the values are in the interval. A control that "passes" through a pipeline fault elsewhere is therefore not accepted.
   - Whether F̂ equals the expected representative (−2846940137119785728) is reported, not gated.
6. **TL c = 20 magnitudes:** the exact intermediates reach 191 bits. Device values are always decoded representatives inside [−P/2, P/2−1] (≤ 155 bits), so int192 holds them. The verifier has no width limit. No change.
7. **TL k:** the configuration is taken from the verifier's certificates, `verifier/out/tl_certificate_n1024_c{8,20}.json`: **c = 8: k = 8, d = 16; c = 20: k = 17, d = 34**. Both are ADMITTED-S. Amendment 1's planning-table values (9 and 18) were estimates and are not used. A run with any other k is a config FAIL.
8. **Planner agreement:** the builder (`evidence/g_plan_builder.txt`) and the verifier (`verifier/out/g_plan.json`) computed c_min independently. They agree at every point: (1024, 2) → 8, (1024, 8) → 11, (4096, 2) → 8, (4096, 8) → 13, with identical log2 B.
