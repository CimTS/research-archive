> **Archive note (added for publication).** This is the first-stage internal assessment, kept unchanged below.
> - `target-readonly-1.txt` (raw host diagnostics) is excluded from the archive because it contains operational configuration.
> - The investigation was later closed by the project owner as **INCONCLUSIVE**.
> - The later analyses (`window-bound.json`, the passive observation, `PUBLIC-SOURCES-RDNA4-PPT.md`) supersede this document's interpretation of short-window readings. See `LIMITATIONS.md` §7–11.

# X1 power-excursion investigation (read-only; 2026-12-06)

**Scope:** existing telemetry and read-only diagnostics only. No power, cooling or firmware change, and no new load. Experimental blocks are suspended: the active block G-n4096-d2-c20 was terminated with SIGTERM at 05:21:16Z. Its partial result is preserved, hashed and void. Data: `power-analysis.json` (sampler CSVs of 6 C-P1 runs), `target-readonly-1.txt`.

## Findings
1. **Units and mapping are correct.**
   - `hwmon5` → `<gpu-pci>` (`card1`). `power1_label` = PPT. Values are microwatts and always whole watts; W = µW/10⁶ is applied correctly.
   - Cap 210 W unchanged throughout (the card's minimum allowed cap; default 300 W, maximum 330 W).
2. **The excursions are single isolated samples.**
   - Above 300 W: 107 samples (n4096-c20) and 74 (n4096-c8). None runs longer than 1 sample (≤ 0.12 s). None at n = 1024 except one 316 W sample.
   - Above 330 W: 42 and 27 single samples; the maximum is 454 W.
   - Above 210 W: brief episodes, the longest 0.46–0.7 s at n = 1024 and 2.25 s at n4096-c8.
3. **Longer averages sit near the cap.** Load-sample means are 209.4–209.9 W in every run. The highest rolling means (all runs) by window:

   | Window | Max rolling mean |
   |---|---|
   | 60 s | 212.8 W |
   | 30 s | 213.7 W |
   | 10 s | 220.3 W |
   | 1 s | 243.2 W |
   | 0.5 s | 268.4 W |

   The program's own 10 s energy windows reach 221.4 W at most (n4096-c8).
4. **Negative lag-1 autocorrelation of load samples** (−0.11 to −0.32; +0.18 in one run): high samples tend to be followed by low ones.
5. **Clocks.** At n4096-c20 the median sclk is 2075 MHz in samples above 300 W against 2663 MHz at ≤ 210 W. At n4096-c8 there is no such separation (2350 vs 2273). This is ambiguous.
6. **No independent power telemetry exists.** `gpu_metrics` (v1.3) reports the same firmware power; its energy accumulator and firmware timestamp are unavailable (all ones). At idle its "average_socket_power" read 11 W, then 1 W one second later, so the reported "average" is a short-window quantity. There is no wall meter or board VR telemetry.
7. **Health is normal.**
   - No amdgpu errors, resets or thermal events in the kernel log for the whole window; one informational workqueue message.
   - Maximum temperatures: junction 68 °C, memory 68 °C, edge 52 °C (critical 110 / 108 / 110).
   - Fan history was not sampled; 1.9k RPM at idle.
   - The throttle-status bits could be read only at idle and are not interpreted.
8. **The excursions scale with workload.** They are frequent only at n = 4096, where the units (≈ 23–38 ms) alternate GEMM and decode phases on time scales close to the sensor interval.

## What is and is not established
- **Established:** on windows of 30–60 s, reported power is held within about 1.8% of 210 W. On 10 s windows it is within about 5% (one run). Sub-second readings are **not** bounded by 210 W.
- **Not established:**
  - whether the 300–454 W single samples are real electrical draw or an artefact of the sensor's short, unknown averaging window;
  - the firmware's enforcement window. Firmware averaging is **not** assumed: the evidence above is consistent with it, but it does not show it.
  - No independent measurement exists to decide either point.
- **Energy figures:** every X1 energy figure is **PROVISIONAL**. It integrates this sensor, whose window, and so whose reliability for 10 s energy integration, is not established. The idle baseline also has 1 W resolution and swings of several watts.

## Recommendation
- Do not resume sustained n ≥ 4096 work until the owner decides one of the following:
  - **(a)** Accept the cap as enforced on ≥ 30 s windows and resume unchanged.
  - **(b)** Resume with an added software guard: Atlas stops a run if a 1 s rolling mean exceeds a chosen limit, or a sample exceeds 330 W. At the observed rates, (b) would stop every n = 4096 point unless the limit is set above the excursions.
  - **(c)** First obtain independent power evidence: a wall or PSU meter for a short comparison. This is an owner action.
- n = 1024 work showed no sample above 316 W and a 1 s maximum of 222.6 W.
- The terminated block must be rerun from the start if C-P1 resumes.
