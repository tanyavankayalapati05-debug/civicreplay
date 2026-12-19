# Initial verification — December 17, 2026

Executed by the assistant in the project workspace using Python 3.12.16.

| Measurement | Run 1 | Run 2 |
| --- | ---: | ---: |
| API records fetched | 1000 | 1000 |
| Accepted | 1000 | 1000 |
| Rejected | 0 | 0 |
| Newly observed | 1000 | 0 |
| Changed | 0 | 0 |
| Unchanged | 0 | 1000 |
| Elapsed seconds (network and local processing) | 3.920 | 3.031 |

Database summary: 2 captures, 1000 distinct requests, 1000 stored versions.
These timings are single observations, not a benchmark or a guarantee.

Offline unit tests: 6/6 passed.
- Repeat observations do not create duplicate versions.
- Changed fields preserve prior observations.
- Repeated state transitions remain in history.
- Missing rows do not imply deletion.
- Malformed and duplicate-in-batch records are rejected.
- Address and coordinate fields are not retained.

Test change events use synthetic fixtures, not real historical service changes. No personal addresses, municipal records, or generated database are included in the distribution.
