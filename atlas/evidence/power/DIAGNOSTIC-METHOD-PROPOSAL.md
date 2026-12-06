> **Archive note (added for publication).** This proposal was **not adopted**. The project owner closed the investigation as INCONCLUSIVE, and authorized no equipment, firmware change or diagnostic GPU replay. It is kept as a record of a possible method. `X1/...` paths refer to the private project layout.

# Project Atlas X1: Proposed diagnostic method for the PPT excursions (telemetry artefact vs genuine excess power)

**Basis:** owner power ruling 1 (`X1/OWNER-X1-POWER-RULING-1.md`). The investigation was accepted as INCONCLUSIVE about actual electrical excursions. This document is a **proposal only**. Nothing in it has been run except the passive, read-only observations in §2. Every step that would put load on the GPU or needs equipment requires owner approval.

## 1. The question, stated precisely

Two hypotheses:
- **H-real:** the board's electrical input power genuinely rises above the 210 W cap, up to about 450 W, on sub-second timescales.
- **H-artefact:** the reported values are not matched by electrical draw.

Each question below is answered separately:

| Question | Why it matters |
|---|---|
| Q1. Are the >300 W readings real board input power? | Hardware protection: transient current at the connectors and the power supply |
| Q2. How long do real excursions last (electrical duration), as opposed to how long the sensor reports them (sampling duration)? | A few milliseconds and a few hundred milliseconds are very different hardware stresses |
| Q3. Does the long-window average (≥ 10 s) actually stay at the cap? | Thermal load, and whether the cap is being enforced at all |
| Q4. Are the X1 energy figures trustworthy? | Energy is PROVISIONAL until then |

**A point from the public sources** (`PUBLIC-SOURCES-RDNA4-PPT.md`):
- On RDNA4, hwmon `power1_average` is the firmware's `AverageSocketPower`: **socket (GPU package) power, not total board power**. The firmware's `AverageTotalBoardPower` exists but is not exposed.
- So the 210 W cap limits socket power. Board input power, which adds memory, voltage regulator losses and fan, is higher by an amount nobody has measured.
- If the hardware-protection intent is to keep the **board** at ≤ 210 W, the cap does not guarantee it, even when the sensor is accurate.
- The firmware enforces each PPT limit on a low-pass-filtered value, with a "time constant of LPF in ms". Above-cap readings shorter than that constant are expected by design. The RDNA4 constants are not public.

## 2. What the existing data already establishes (read-only, no added GPU load)

**1. The reported value is not a long-window average.** (`window_bound.py`, `window-bound.json`)
- Every reading above 330 W sits between ordinary neighbours: at most 237 W, about 0.12 s away on each side.
- Suppose `power1_average` were a running average over a window W longer than that spacing. Consecutive readings would then share all but a 0.12 s slice. Taking true power ≥ 0, the slice that differs would need a mean power of at least:

  | W | Minimum mean power over that ~0.12 s slice, across all 69 readings > 330 W |
  |---|---|
  | 0.25 s | 255 – 641 W |
  | 0.5 s | 510 – 1,281 W |
  | 1 s | 1,019 – 2,563 W |
  | 2 s | 2,038 – 5,126 W |

  The 1 s and 2 s rows are physically implausible for this board.
- **So "firmware averaging over ≥ 0.5–1 s" does not explain the readings; the data contradicts it.** The readings are short-window values, whether real or artefact.

**2. The reported value refreshes on a millisecond scale.**
- A passive 10 s burst read at idle took about 2,240 reads at about 4 ms spacing. The value changed 1,005 times, often at consecutive reads.
- So the refresh interval is ≤ about 4 ms at idle. This is not yet measured under load.
- Each launcher sample (every ~0.12 s) is therefore close to a **snapshot of a few milliseconds**. It is not a mean over the 0.12 s interval.
- The window behind `AverageSocketPower` is not publicly documented. The driver reads it from a cached copy of the firmware metrics table.

**3. Consequences for duration (Q2).**
- **Sensor sampling duration:** one excursion reading represents the sensor's own window of a few ms (length not publicly documented; ≤ about 4 ms between refreshes, observed at idle), seen once per 0.12 s.
- **What "one sample" means:** "one sample above 300 W" means "at one snapshot instant, the short-window value exceeded 300 W". It does not mean the excursion lasted 0.12 s.
- **Upper bound on electrical duration:** below about 0.24 s, since no excursion appears at two consecutive reads.
- **Lower bound:** none from our data.
- **Duty-cycle estimate,** under random sampling phase: the fraction of snapshots above 300 W estimates the fraction of time the short-window value is above 300 W.

  | Run | Snapshots above 300 W |
  |---|---|
  | n4096-c20 | 1.5 % |
  | n4096-c8 | 0.4 % |
  | n = 1024 | ≤ 0.01 % |

  Phase-locking between the workload and the sampler could bias this.
- **The earlier 1 s and 0.5 s rolling maxima (243 W and 268 W) are mostly sampling noise.** They are means of only 4–8 millisecond-snapshots, not 1 s or 0.5 s averages of power. Only the ≥ 10 s means, of 80 or more snapshots, are meaningful estimates of average power: 212.8 W at 60 s and 220 W at 10 s.

**4. What the existing data cannot establish.**
- **Q1:** a single on-board sensor cannot check itself.
- **Q2's lower bound.**
- **Q3:** whether the snapshot mean is unbiased.

## 3. Proposed method

### Tier 0: passive and software-only (no added GPU load; can proceed now)

- **T0-a.** Repeat the refresh-interval burst read while the model-serving service is running ordinary inference, if it happens. This covers the sensor's behaviour under load without generating any.
- **T0-b.** Log the 20-minute passive observation of the card: power, fan, junction temperature, busy percentage and clock.
  - If ordinary inference shows the same isolated >300 W snapshots, the behaviour is a property of the card and firmware under load, not of the Atlas workload.
  - If ordinary inference shows none, the behaviour is tied to the Atlas workload pattern.
- Tier 0 **cannot decide Q1**: it is still one sensor.

### Tier 1: independent electrical reference (decisive for Q1–Q4; needs equipment and a short authorized workload)

**Instrument.** An inline measurement of the board's input power on every source:
- the auxiliary 12 V connector(s), by an inline adapter or a DC current clamp per conductor bundle;
- the PCIe slot, by a measurement riser.

Requirements:
- **Sampling rate ≥ 10 kHz**, to resolve the electrical duration at about 0.1 ms;
- logged with timestamps on the same host clock as the hwmon reads.

Fallbacks if no slot riser is available:
- Measure the auxiliary connector alone. Slot power is limited by specification to 75 W at 12 V plus 3.3 V, so any discrepancy larger than 75 W is still decidable.
- A secondary source reports under 8 W of slot draw on boards of this class. If that holds, the auxiliary connector alone carries almost all the power.
- **An AC wall meter (≈ 1 Hz) answers Q3 and Q4 only**, through the system-level difference between load and idle, corrected for power-supply efficiency. It cannot answer Q1 or Q2.

Equipment would be a purchase or loan. The project restrictions exclude purchases without approval, so this is an **owner decision**.

**Workload.** One short replay of an already-run configuration that produced the readings: the G-n4096-d2-c8 amortized loop, 5 minutes, at the existing 210 W cap.
- **No new stress test,** no change of power limit, cooling or firmware.
- It is a deliberate GPU workload, so it needs **owner authorization**.
- Alternative, if T0-b shows the behaviour under ordinary inference: measure during ordinary inference only, with no Atlas load.

**Synchronisation.**
- hwmon is read at the fastest passive rate (about 4 ms) during the replay, with the host clock.
- The reference logger timestamps on the same host, or a marker is recorded on both: for example, the replay's start and stop, which appear as sharp edges in both traces.

**Pre-registered analysis and decision rules** (to be frozen before the measurement):

| Measure | Computation | Decision |
|---|---|---|
| Spike agreement (Q1) | For every hwmon reading > 300 W: reference power averaged over the sensor's window ending at that read | **REAL** if ≥ 90 % agree within ±10 % (or ±25 W). **ARTEFACT** if ≥ 90 % have reference < 250 W. Otherwise **MIXED**: report both and do not resume unchanged. |
| Electrical duration (Q2) | From the 10 kHz reference: distribution of contiguous intervals above 300 W and above 330 W; their rate per second; energy above 210 W per second | Reported as a distribution. Compared with the board's documented transient tolerance and with the power supply's rating. |
| Long-window average (Q3) | Reference (board) and hwmon (socket) means over 10, 30 and 60 s windows, at load and at idle | Board power is reported directly against the owner's protection limit. The socket reading is judged consistent if (board − socket) is stable between windows, within ±5 % of board power, and plausible against the idle offset. The cap is enforced if the socket 30–60 s means are ≤ 210 W × 1.05. |
| Energy validity (Q4) | Recompute E_net per unit for the replayed point from the reference (board) and from hwmon (socket) | X1 energy figures are released from PROVISIONAL as **socket-level** energy only if the Q3 consistency holds. A board-level figure for the replayed point is reported alongside. If Q3 fails, the figures are withdrawn. |

### What each outcome would mean

| Outcome | Interpretation | Recommended action |
|---|---|---|
| ARTEFACT, long-window agreement | Telemetry spikes are not electrical; the cap is enforced; energy is usable | Resume unchanged; energy from 10 s windows is valid |
| REAL, millisecond durations, long-window ≤ cap | Normal-looking millisecond transients with a working cap | Owner decision against the hardware limits; resume with the cap, or add a guard |
| REAL, durations ≥ 0.1 s, or long-window above the cap | The cap does not hold the board to 210 W | Do not resume sustained runs until the owner reviews it; consider a software guard on 10 s means |
| MIXED or not decidable | — | Report; no resumption on that basis |

## 4. Boundaries (keeps this from becoming an open-ended detour)

- One passive Tier 0 pass, then **one** Tier 1 session of 5 minutes of load, only if the owner approves both the equipment and the replay.
- No other experiments, no tuning, no search for causes inside firmware.
- If Tier 1 is not approved, the investigation stops at INCONCLUSIVE. Energy figures stay PROVISIONAL.
- Track C/A/B decisions do not depend on energy: the C-P1 timing ratios are clock-based and paired. The owner can therefore decide on resuming timing-only work separately from this question.
