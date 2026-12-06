# Public sources: RDNA4 (Navi 48 / gfx1201, SMU 14.0.3) PPT telemetry and enforcement

Scope: web-only, read-only research (2026-12-06), about 25 searches and fetches. Kernel citations are from
mainline `master` as fetched on that date. Code paths may differ on older 6.x kernels.
Labels: **documented** = stated in a primary source; **inferred** = my reasoning from primary sources;
**not found** = no public source located within budget; **secondary** = press or forum, not primary.

Access limits: several secondary sites returned HTTP 403 or bot paywalls (TechPowerUp reviews,
Igor's Lab English pages, HWiNFO forum, Phoronix, Overclock.net). Their content is cited only where
another page or a search snippet exposed it, and is labelled that way.

Source key (used below):
- [K-PPT] https://raw.githubusercontent.com/torvalds/linux/master/drivers/gpu/drm/amd/pm/swsmu/smu14/smu_v14_0_2_ppt.c
- [K-IF] https://raw.githubusercontent.com/torvalds/linux/master/drivers/gpu/drm/amd/pm/swsmu/inc/pmfw_if/smu14_driver_if_v14_0.h
- [K-PM] https://raw.githubusercontent.com/torvalds/linux/master/drivers/gpu/drm/amd/pm/amdgpu_pm.c
- [K-DOC] https://docs.kernel.org/gpu/amdgpu/thermal.html

## 0. Which driver code applies to Navi 48

- gfx1201 (Navi 48) loads `amdgpu/smu_14_0_3.bin`, so its MP1/SMU IP is 14.0.3 (**documented**:
  https://bugs.launchpad.net/ubuntu/+source/linux-firmware/+bug/2122659; kicker variant
  `smu_14_0_3_kicker.bin`: https://lists.linaro.org/archives/list/linux-stable-mirror@lists.linaro.org/message/RMPFDYNTCQLF4KOOWXYCUBKAN4ILW3JE).
- SMU 14.0.2 and 14.0.3 share `smu_v14_0_2_ppt.c`, which contains explicit `IP_VERSION(14, 0, 3)`
  branches [K-PPT] (**documented**).

## 1. What hwmon power1_average / power1_input report

Answer: **documented** for source field, units and which file is exposed. **Not found** for averaging window and update rate.

- `smu_v14_0_2_read_sensor`: `AMDGPU_PP_SENSOR_GPU_AVG_POWER` maps to `METRICS_AVERAGE_SOCKETPOWER`, which returns
  `metrics->AverageSocketPower * MILLIWATT_PER_WATT` [K-PPT] (**documented**).
- There is no `AMDGPU_PP_SENSOR_GPU_INPUT_POWER` case in that function. It falls to `default:` → `-EOPNOTSUPP` [K-PPT]
  (**documented**, mainline).
- `amdgpu_pm.c` hides `power1_average` or `power1_input` when its sensor returns `-EOPNOTSUPP`
  ("not all products support both average and instantaneous") [K-PM] (**documented**). On mainline,
  RDNA4 therefore exposes only **`power1_average`**. If a running kernel shows `power1_input`, check
  that kernel's own source (**inferred**).
- hwmon conversion: `amdgpu_hwmon_get_power` returns `query * 1000` (mW → µW) [K-PM]. The firmware value is integer
  watts (`AverageSocketPower` scaled by MILLIWATT_PER_WATT), so whole-watt resolution is expected (**documented**).
- Kernel doc semantics: `power1_average` = "average power used by the SoC in microWatts";
  `power1_input` = "instantaneous power used by the SoC" [K-DOC]. No averaging window or update rate is given anywhere
  in the kernel docs (**not found**).
- Firmware metrics table `SmuMetrics_t` (SMU 14) has `AverageSocketPower`, `MovingAverageSocketPower`,
  `AverageTotalBoardPower`, `EnergyAccumulator`, all uncommented. There is **no** `CurrSocketPower` field [K-IF] (**documented**).
  The kernel reads only `AverageSocketPower`. `MovingAverageSocketPower` and `AverageTotalBoardPower` are not exposed [K-PPT]
  (**documented**).
- `DriverSmuConfig_t` has `SocketPowerLpfTau` under the comment "Time constant parameters for clock averages in ms" [K-IF]
  (**documented** field). Its default value, and whether it shapes `AverageSocketPower`, are **not found**.
- gpu_metrics: `smu_v14_0_2_get_gpu_metrics` builds **v1.3**, sets `average_socket_power = AverageSocketPower`
  (the same source as hwmon), and has no `current_socket_power` [K-PPT] (**documented**).
- Energy accumulator: populated only when `mp1_ver == IP_VERSION(14, 0, 3) && smc_fw_version >= 0x00685000`.
  Otherwise the field is left at its "unavailable" fill value [K-PPT] (**documented**). An "unavailable" reading therefore
  means SMC firmware below 0x00685000, or a kernel older than this code (**inferred**). The patch introducing it
  was not located (**not found**).
- Driver-side metrics caching: `get_smu_metrics_data` calls `smu_cmn_get_metrics_table(smu, NULL, false)` (cached path),
  and gpu_metrics calls it with `true` (bypass) [K-PPT]. The cache interval constant was not read in this pass
  (**not found / not verified**).
- amd-smi: `average_socket_power` is the documented field for "Navi + MI200 and earlier", and `current_socket_power` is for
  MI300+ (https://rocm.docs.amd.com/projects/amdsmi/en/latest/doxygen/docBin/html/structamdsmi__power__info__t.html)
  (**documented**). On RDNA4, amd-smi reads the same `AverageSocketPower` metric (**inferred**).

## 2. Public telemetry anomalies

Answer: for RDNA4 PPT telemetry spikes, wrong values or readings above the cap: **not found** in primary trackers.
Related items:

- RDNA4 idle power after compute (real draw, not telemetry): "drm/amdgpu: fix gpu idle power consumption issue for gfx v12".
  The bug is abnormal idle power and incorrect GPU load after ROCm inference. Firmware MES 0x8b and newer fixes it.
  For older MES, the kernel adjusts the MES oversubscription timer
  (https://lkml.iu.edu/hypermail/linux/kernel/2603.2/03198.html) (**documented**). The Phoronix coverage is secondary:
  https://phoronix.com/news/linux-7-fix-idle-rdna4-compute
- Mislabelled "average" power field (APU SMU 13.0.4/13.0.11): the gpu_metrics "average power" held input power, and a
  commit fixed it (https://isrc.iscas.ac.cn/gitlab/eulixos/software/kernel/-/commit/629425673b7764637d6052cff591e88215483e91)
  (**documented**). This is a precedent that "average" naming has been wrong before, but it applies to a different SMU.
- APU power reporting: drm/amd #1467 (about 4 kW at idle, Renoir, 5.10) https://gitlab.freedesktop.org/drm/amd/-/issues/1467
  and #2321 (unit conversion, Renoir/Cezanne) https://gitlab.freedesktop.org/drm/amd/-/issues/2321 (**documented**, not RDNA4).
- RDNA3 cap and limit issues (not telemetry): #2356 (cannot set power1_cap, 7900 XTX)
  https://gitlab.freedesktop.org/drm/amd/-/issues/2356; #2400 (default cap lower than Windows)
  https://gitlab.freedesktop.org/drm/amd/-/issues/2400; #3131 https://gitlab.freedesktop.org/drm/amd/-/issues/3131;
  #3276 https://gitlab.freedesktop.org/drm/amd/-/issues/3276; `power1_cap_min` rose between 6.6 and 6.7
  https://lists.opensuse.org/archives/list/bugs@lists.opensuse.org/thread/KZZZDAVVNDBIYDYNMDUD2YD6CRK42MQ5 (**documented**).
- Software-reported maxima on RX 9070 XT (**secondary**, forums; content seen only via search snippets):
  - HWiNFO "GPU Power Maximum" readings of 400–600+ W (https://www.overclock.net/posts/29438370).
  - 438 W maximum, with a reply attributing it to polling (https://hardforum.com/threads/9070xt-power-consumption.2046015/).
  - An unsourced claim that Navi 48 "transient spike[s] to about double" the limit
    (https://techpowerup.com/forums/threads/9070-xt-gpu-maximum-power.333782).
  - None of these gives a root cause.

## 3. How the firmware enforces PPT, and sub-second excursions

Answer: **documented** that PPT acts on a low-pass-filtered power with per-limit time constants. The RDNA4 tau values are
**not found**. **Inferred**: sub-second readings above the cap are expected by design.

- `SocketPowerLimitAc[PPT_THROTTLER_COUNT]`: "In Watts. Power limit that PMFW attempts to control to in AC mode.
  Multiple limits supported". `SocketPowerLimitAcTau[PPT_THROTTLER_COUNT]`: "Time constant of LPF in ms" (DC versions
  have the same fields). There are four PPT limits, PPT0–PPT3 [K-IF] (**documented**). The values live in the board
  pptable (VBIOS). No public RDNA4 values were found (**not found**).
- Current limiters in the same table: `VrTdcLimit[]`, `PlatformTdcLimit[]` (amperes, temperature-related TDC),
  `GfxEdcLimit`, `SocEdcLimit`, `PccLimitMin/Max`, `GfxPccLimitControl` (peak current control), and FIT
  (`FitControllerFailureRateLimit`) [K-IF] (**documented** existence; time behaviour uncommented). That EDC/PCC are
  the fast (sub-ms to ms) current limiters and PPT the slower filtered limiter is **inferred** from naming and is not
  documented for RDNA4.
- Throttler status bits exposed: PPT0–PPT3, TDC_GFX, TDC_SOC, the TEMP_* bits, FIT, GFX_APCC_PLUS [K-PPT] (**documented**).
  gpu_metrics throttle status can show which limiter is active.
- The driver exposes only PPT0. `smu_v14_0_2_get_ppt_limit` accepts only `SMU_PPT_LIMIT_PPT0` [K-PPT]. The `power2_*`
  (fast PPT, "PPT1") hwmon files appear only if the fast limit is supported [K-PM] (**documented**).
- Cap range: the default comes from `SocketPowerLimitAc[PPT0]`. Min and max are bounded with `MsgLimits.Power[PPT0][AC]`,
  then min is scaled by the OverDrive lower percent and max by the upper percent [K-PPT] (**documented**).
  300 W × (100−30)/100 = 210 W matches the observed `power1_cap_min` (**inferred**: the OD lower percent itself was not read).
- With a low-pass-filtered controller, the instantaneous power can exceed the limit for periods comparable to tau,
  while the filtered value stays at the limit (**inferred**). No AMD document states the RDNA3/RDNA4 enforcement window
  (**not found**).

## 4. Independent transient measurements (RDNA3/RDNA4)

Answer: **secondary only**. Millisecond-level peaks well above TBP are reported for RDNA4. Peak durations are not
quantified in the text I could access. No primary (AMD) source was found.

- Igor's Lab RX 9070 XT / 9070 review (**secondary**): power and current measured "in 20-ms-Intervallen" with a zoom
  at 10 µs resolution. Short-term peaks reach "bis zu 500 Watt" (card attribution unclear in the extracted text;
  304 W TBP ≈ 1.6×). FurMark peaks reach 600 W. The Cyberpunk UHD peaks of 245/345 W come from the 20 ms data.
  The PCIe slot carries < 7–8 W
  (https://www.igorslab.de/amd-radeon-9070xt-und-9070-im-test-taktorgie-mit-brechstange-und-zumindest-etwas-vernunft-als-gegenpol/8/).
- Igor's Lab R9700 workstation review (**secondary**): "etwa 400 Watt" in compute/AI full load, measured "direkt an der
  Grafikkarte", called "weit über den Specs". No time window or instrument stated
  (https://www.igorslab.de/amd-radeon-ai-r9700-alias-rx-9070xt-im-grossen-workstation-grafikkarten-test-was-bringt-der-doppelte-speicher-beim-arbeiten/14/).
  Treat with caution: if it is a sustained value, it means board power ≠ PPT socket power. If it is a peak, it is a transient.
- Tom's Hardware uses an NVIDIA PCAT v2 for card power (averages)
  (https://www.tomshardware.com/pc-components/gpus/amd-radeon-rx-9070-xt-review/8, **secondary**; page body not retrievable).
- Older Igor's Lab "Lastspitzen" methodology pages (RDNA2) bin peaks by duration
  (e.g. https://www.igorslab.de/sapphire-radeon-rx-6800-xt-nitro-im-test-es-geht-auch-leise-schnell-und-ganz-schoen-durstig/6/,
  **secondary**). The RDNA3 load-peaks page (https://igorslab.de/en/amd-radeon-rx-7900xtx-and-rx-7900xt-in-test-a-giant-step-ahead-and-a-smaller-step-sideways/11)
  returned 403.
- Peak excursions of 1.5–2× TBP lasting about 1–20 ms on RDNA4: **partly documented (secondary)** for the amplitude
  (≈1.6× in 20 ms / 10 µs data). The duration distribution is **not found** in accessible text.

## 5. Independent measurement paths without hardware modification

Answer: through software, **none found** beyond the same SMU metric. External non-invasive meters are the only independent path (**inferred**).

- The hwmon power path on SMU 14.0.2/3 is a single `power1_average` (AverageSocketPower). There is no per-rail
  (slot vs 12V-2x6), VR or PMBus power in `read_sensor` or the hwmon visibility code [K-PPT][K-PM] (**documented** by absence).
- The firmware table has `AverageTotalBoardPower` and `MovingAverageSocketPower`, but mainline does not export them
  [K-IF][K-PPT] (**documented**). Reading them would need a kernel change (**inferred**).
- amd-smi: `average_socket_power` (Navi) is the same metric. `current_socket_power` is MI300+ only. The `ubb_power`
  (baseboard) and node-power fields added in ROCm 7.12–10.2 target Instinct UBB/NPM platforms
  (https://rocm.docs.amd.com/projects/amdsmi/en/latest/reference/changelog.html) (**documented** fields; that they are
  N/A on Radeon is **inferred**). The energy counter comes from gpu_metrics `energy_accumulator`, which is unavailable here (see §1).
- Public RDNA4 support for PMBus/VR telemetry: **not found**.
- Because the PCIe slot carries < 8 W on RX 9070-class boards (Igor's Lab, **secondary**), a clamp or inline meter on the
  12V-2x6 cable alone captures nearly all board power without modifying the card. An AC wall meter gives a coarse
  system-level cross-check (**inferred**).

## Implications for our observations

- The 0.12 s series is `AverageSocketPower` at whole-watt resolution: socket (PPT) power, not total board power.
  Its averaging window and refresh rate are undocumented (§1).
- The 30–60 s means of 212.8–213.7 W against a 210 W cap are consistent with PPT0 regulating an LPF-filtered power with
  millisecond-scale tau. Readings above the cap at the 0.5–1 s scale are consistent with that design and are not by
  themselves a fault (§3, **inferred**).
- Isolated single samples up to 454 W (2.2× cap, about 1.5× default TBP) with no two consecutive samples above 300 W, plus
  negative lag-1 autocorrelation, suggest a short-window quantity sampled against 0.1–1 s phase changes. One high sample
  shows only that the firmware's window caught a high period, not that the electrical excursion lasted 0.12 s (**inferred**).
- Secondary oscilloscope data (≈500 W short peaks on a 304 W card) makes ms-scale electrical excursions of this size
  plausible on RDNA4. Public data cannot settle whether our 454 W samples are real excursions or telemetry artifacts.
- The idle gpu_metrics swing from 11 W to 1 W within 1 s also fits a short (sub-second) firmware window rather than a
  multi-second average (**inferred**).
- The missing energy accumulator is expected unless SMC firmware is ≥ 0x00685000 on a kernel with the 14.0.3 branch.
  Recording the SMC firmware version and kernel version (read-only) would confirm which case applies.
- `power1_cap_min` = 210 W = 300 W × 0.7 matches the OverDrive lower-percent scaling. The 210 W cap is the firmware floor.
- For energy or efficiency claims, use means over ≥ 30 s windows. Report sub-second maxima as telemetry maxima, not
  electrical peaks.
- Independent confirmation needs an external meter on the 12V-2x6 cable (or AC at the wall). No software path is independent of the SMU.
- Idle baselines taken after compute runs may be inflated if MES firmware is older than 0x8b and the kernel lacks the gfx v12
  idle-power fix (§2).
