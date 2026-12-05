# Resource accounting

Mark independently summed the metered job ledger. Clockwork used **1,184.680585052 metered compiler and analysis job CPU-seconds** against an authorization of **1,200 seconds**. The remaining balance was 15.319414948 seconds.

| Metered research jobs | Jobs | CPU-seconds |
|---|---:|---:|
| C0, attribution addendum and C2 | 77 | 869.727821229 |
| C3A | 40 | 314.952763823 |
| Total | 117 | 1,184.680585052 |

The three nonzero job exits were retained: package preparation, the initial conversion matcher and the initial C3A metrics parser. There were zero budget stops. C3A’s serialized job wall times sum to 320.7902 seconds. Its largest reported child maximum RSS was 442,964 KiB. This is a per-child statistic. [Sanitized job ledger](evidence/metered-jobs.csv)

This total excludes unmetered inspection, scripting, report preparation, AI computation and independent review. It is neither total compute consumption nor human labor. **No GPU workloads were executed during Clockwork.**

Publication preparation used a separate accounting ledger for the file projection, record checks, scanner and packaging. Document authoring, read-only attribution lookups and interactive inspection are outside that ledger. Publication work is excluded from the historical 1,184.680585052 seconds. Its measured portion is reported in the private handoff alongside the exact tree reviewed. There was no experimental replay during publication preparation.
