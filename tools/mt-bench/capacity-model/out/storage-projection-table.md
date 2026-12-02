| tenants | migrated history | month | bytes at rest (GB) | of which history (GB) | volume rule (GiB) | used of volume | 70 % alert at month | growth GB/month | months from alert to full |
|---|---|---|---|---|---|---|---|---|---|
| 1,000 | none | 1 | 11.5 | 0.0 | 110 | 10 % | 9.9 | 8.0 | 4.4 |
| 1,000 | none | 6 | 51.6 | 0.0 | 110 | 44 % | 9.9 | 8.0 | 4.4 |
| 1,000 | none | 12 | 99.8 | 0.0 | 110 | 84 % | 9.9 | 8.0 | 4.4 |
| 1,000 | 30 % × 3 y | 1 | 98.2 | 86.7 | 190 | 48 % | 6.6 | 8.0 | 7.6 |
| 1,000 | 30 % × 3 y | 6 | 138.3 | 86.7 | 190 | 68 % | 6.6 | 8.0 | 7.6 |
| 1,000 | 30 % × 3 y | 12 | 186.5 | 86.7 | 190 | 91 % | 6.6 | 8.0 | 7.6 |
| 1,000 | 50 % × 6 y | 1 | 300.5 | 289.0 | 410 | 68 % | 2.0 | 8.0 | 16.4 |
| 1,000 | 50 % × 6 y | 6 | 340.6 | 289.0 | 410 | 77 % | 2.0 | 8.0 | 16.4 |
| 1,000 | 50 % × 6 y | 12 | 388.8 | 289.0 | 410 | 88 % | 2.0 | 8.0 | 16.4 |
| 3,000 | none | 1 | 34.4 | 0.0 | 300 | 11 % | 8.9 | 24.1 | 4.0 |
| 3,000 | none | 6 | 154.8 | 0.0 | 300 | 48 % | 8.9 | 24.1 | 4.0 |
| 3,000 | none | 12 | 299.3 | 0.0 | 300 | 93 % | 8.9 | 24.1 | 4.0 |
| 3,000 | 30 % × 3 y | 1 | 294.5 | 260.1 | 540 | 51 % | 5.6 | 24.1 | 7.2 |
| 3,000 | 30 % × 3 y | 6 | 414.9 | 260.1 | 540 | 72 % | 5.6 | 24.1 | 7.2 |
| 3,000 | 30 % × 3 y | 12 | 559.4 | 260.1 | 540 | 96 % | 5.6 | 24.1 | 7.2 |
| 3,000 | 50 % × 6 y | 1 | 901.4 | 867.0 | 1190 | 71 % | 0.7 | 24.1 | 15.9 |
| 3,000 | 50 % × 6 y | 6 | 1021.8 | 867.0 | 1190 | 80 % | 0.7 | 24.1 | 15.9 |
| 3,000 | 50 % × 6 y | 12 | 1166.4 | 867.0 | 1190 | 91 % | 0.7 | 24.1 | 15.9 |

Per tenant-day growth 263.8 kB (entries 103.5, treatments 80.4, sealed device status 55.9, dead-space +10 %); hot device-status rows 3.42 MB per tenant (max), 2.73 MB (mean).

| validation point | label | predicted total (GB) | measured total (GB) | miss total | entries | treatments | sealed | hot | note |
|---|---|---|---|---|---|---|---|---|---|
| K5 rerun 3k restore (v0) | measured | 16.3 | 15.6 | +5 % | +7 % | +25 % | +13 % | -22 % | v0 per-row figures (lean freeze, R6-SEALCMP Loop-shaped, kind-scaled) |
| R6-PGSIZE at LOADED (v0) | measured | 16.3 | 15.5 | +5 % | +7 % | +26 % | +13 % | -22 % | v0; R6-PGSIZE is the refit source |
| K5 rerun 3k restore (refit) | measured | 15.5 | 15.6 | -1 % | -0 % | -0 % | +0 % | +0 % | refit on R6-PGSIZE; same fixture shape, so a repeatability check, not an independent test |
| L-DEEP 100 tenants (v0) | measured | 15.3 | 9.9 | +55 % | +74 % | +54 % | +3 % | +0 % | Loop-shaped; hot rows at the labs own 1.35 KB per row (its partitions are not the round-6 mix) |
| L-DEEP 100 tenants (refit) | measured | 13.9 | 9.9 | +40 % | +62 % | +23 % | -9 % | +0 % | Loop-shaped; hot rows at the labs own 1.35 KB per row (its partitions are not the round-6 mix) |
| paid run restore stage, size at LOADED | pending | 15.5 | pending | — | — | — | — | — | slot in with --paid-loaded BYTES (pg_database_size at LOADED) |
