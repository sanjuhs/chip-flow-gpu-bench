# AES from verification to routed Nangate45 GDS

One CPU-placement run and one CUDA-placement run used the same A40 host, OpenROAD binary, four CPU threads, AES RTL, platform and 0.82 ns clock constraint. Each run started in an empty work directory. Both passed the AES-128 known-answer test.

| Metric | CPU placement | CUDA placement |
|---|---:|---:|
| Icarus log creation to final GDS write | 575.266 s | 576.417 s |
| Main global-placement step | 29.20 s | 27.34 s |
| Detailed routing | 389.02 s | 390.77 s |
| Routed wirelength | 222,102 µm | 222,322 µm |
| Final standard-cell instance area | 19,092.9 µm² | 19,091.1 µm² |
| Worst setup slack | −0.008228 ns | −0.007094 ns |
| Worst hold slack | +0.104092 ns | +0.105510 ns |
| Detailed-router violations | 0 | 0 |
| Separate flat KLayout DRC | 66.164 s | 66.226 s |
| Antenna markers in that deck | 4 | 3 |
| Sum of separately timed verification-to-GDS and flat DRC | 641.430 s | 642.642 s |

The GPU-enabled path took 1.15 seconds longer to produce a routed GDS in this pair. Both layouts missed setup timing and had antenna markers. The platform has no configured LVS deck. This experiment gives a time to GDS and a separate DRC result. Time to a timing- and DRC-clean AES layout remains undetermined.

The JSON in each arm includes the full ORFS final metrics, detailed-route metrics, GDS hash, start and end timestamps and per-stage wall time and peak host memory. The KLayout output includes every marker and the hash of the checked GDS. The initial deep-mode CPU check was stopped in FEOL after 361 seconds. The completed DRC results above use the same flat-mode deck on both layouts. On a separate M4 Pro the same CPU GDS also gave four flat-mode antenna markers. Peak GPU memory was not instrumented in this campaign.

[CPU sample](1-cpu.json) · [GPU sample](1-gpu.json) · [CPU layout markers](flat-cpu/result.json) · [GPU layout markers](flat-gpu/result.json) · [Download both routed GDS files](layouts/) · [Mac cross-check](mac-drc-crosscheck/)
