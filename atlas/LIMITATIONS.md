# Limitations

The results in this archive are bounded by the limitations below. None of them is presented as an established hardware defect.

## Scope of the evidence

1. **Pilot scale, no replication.**
   - All device results come from one session, on one GPU, with seed 1.
   - No second session, cold-process timing or second device was run.
   - No statistical replication is claimed.
2. **Incomplete pre-registered set.**
   - Five of eight Track C pilot points were completed, and none of the eight instrumented PHASE runs.
   - The frozen E-C2 decision is therefore not reachable.
   - Track A and the Track B device witness calls were not executed.
3. **One non-converged timing cell.**
   - The cell (n = 4096, d = 2, c = 8, amortized) is NON-CONVERGED-AUTOCORRELATION under the frozen rule.
   - It is reported but excluded from performance conclusions.
4. **The baseline is this project's own.**
   - Speedups are relative to the implemented per-operation reconstruction-and-reconversion pipeline (C1). It is a correct but not performance-tuned implementation: one thread per entry, Garner decoding, and 192-bit materialization regardless of the needed width.
   - They are not comparisons with native wide-integer arithmetic, FP64, high-precision libraries, other hardware, or published Ozaki-II or persistent-residue implementations.
5. **Integer chains only.**
   - Track C tested exact-integer chains whose admission is proven in advance.
   - The floating-point residue chains of arXiv:2610.05059 were not implemented: no rescaling and no base extension.
6. **Equivalence is of final results.**
   - C1 and C2 agree in their final outputs.
   - In the certified cancellation chains, C1's materialized intermediates are representatives modulo P_c, not the true values, wherever the true value leaves the interval. 5,775,804 entries are affected at c = 20.

## Power telemetry (investigation closed as INCONCLUSIVE)

7. **Unexplained short-window power readings.**
   - The on-board telemetry (hwmon `power1_average`, the firmware's socket-power field on RDNA4) showed isolated samples above a 210 W cap. The samples were 0.12 s apart.
   - At n = 4096 they reached 384 W in the completed run and 454 W in the void run. At n = 1024 a single sample reached 316 W.
   - Means over 30–60 s stayed within about 2 % of the cap.
   - Whether these short-window readings are genuine electrical draw or telemetry artefacts was **not** determined.
   - No independent electrical measurement was available or authorized.
8. **Sensor sampling duration is not electrical duration.**
   - The reported value refreshes on a millisecond scale (about 4 ms, measured at idle), so each 0.12 s sample is a short-window snapshot.
   - The data contradict averaging over 1 s or more.
   - The true electrical duration of any excursion is unknown. Our data bound it only from above, at about 0.24 s, assuming the readings are real.
9. **The cap is not a verified ceiling.**
   - The 210 W cap was set as a thermal-protection measure.
   - It limits a filtered socket-power quantity in firmware, and it is **not** a verified instantaneous ceiling on board power.
   - Board-level power was never measured.
10. **Energy is provisional.**
    - All energy figures in the evidence derive from this telemetry and are **PROVISIONAL**.
    - The firmware's energy accumulator was unavailable on this firmware version.
    - No energy-saving claim is made.
11. **Timing under power management.**
    - Timing uses the host monotonic clock with device synchronization, and the two arms are interleaved (ABBA).
    - This reduces, but does not remove, sensitivity to power and clock management. The two arms load the GPU differently, and clocks varied during the runs.

## Platform and process

12. **Dispatch evidence.**
    - The INT8 matrix-engine (WMMA) execution evidence is runtime-recorded kernel submission plus static code content.
    - Hardware-traced execution was not obtained.
13. **Track B is analytical only.**
    - The negative finding is proven analytically, confirmed by a CPU model, and reviewed by an AI agent instance.
    - It has not been observed on the device.
    - GEMMul8 accurate mode beyond K = 2¹⁷ is outside its documented limits and is excluded.
14. **AI-based verification.**
    - Verification and review were performed by separate AI agent instances working from specifications. This is not external academic peer review.
    - Each verifier was independent of the code it checked, but all verifiers share a model family. See `AI-ASSISTANCE.md`.
15. **Only a subset of raw device outputs is public.**
    - The full exact outputs, about 2.1 GB of 192-bit integers, are retained privately. Their SHA-256 hashes are in each run's `SHA256SUMS`.
    - A losslessly compressed subset of **original** outputs (about 12 MB, `evidence/raw-subset/`) allows external re-verification of:
      - the final outputs at the strongest speedup point;
      - the final outputs of both certified cancellation chains;
      - the complete negative control.
    - Everything else rests on the archived verifier outputs. This includes the C1 intermediates of the cancellation chains (the out-of-interval steps), the other C-P1 points and the qualification outputs. `evidence/raw-subset/README.md` lists what cannot be re-verified from the public package.
