# SKY130 ROM on one RunPod A40

The six JSON files contain one fresh run each, paired by number. The CPU and GPU labels select the OpenROAD global placement backend. Both arms use four CPU threads and run the same Icarus verification, implementation, KLayout DRC and LVS checks.

| Median time in seconds | CPU placement | CUDA placement |
|---|---:|---:|
| Verification through completed physical checks | 36.73 | 34.57 |
| Placement before I/O placement | 0.48 | 1.13 |
| Main global placement | 1.16 | 1.73 |
| Clock-tree synthesis | 7.61 | 7.75 |
| Detailed routing | 5.99 | 2.62 |
| KLayout DRC | 1.45 | 1.37 |
| LVS | 0.64 | 0.65 |

The first row uses the outer wall clock. Each other row is the median of the corresponding stage log’s elapsed time. These are selected stages. GPU placement produced a different layout, which also changed downstream routing time.

[Tool logs and reports](tool-logs.tar.gz) · [Machine-readable stage metrics and DRC marker databases](metrics-and-markers.tar.gz)
