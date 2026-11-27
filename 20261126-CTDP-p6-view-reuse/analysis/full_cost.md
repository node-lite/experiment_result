# Complete-cost (口径 B) for P6

CTDP 8-profile complete prep, measured from an empty out/CAS on the same host:
`discover 12.173 + resolve 7.448 + normalize 0.575 + aggregate 0.412 + prefetch 211.674 + warm-cache 173.881 + validate 91.179 = 497.342 s`
(prefetch payload 916,044,288 bytes / 8,189 artifacts).

| Method | Prep (s) | Online (s) | Full (s) | Note |
|---|---:|---:|---:|---|
| P0-R | 0 | 315.995 | 315.995 | native downloads in view prep |
| P2-R | 0 | 218.983 | 218.983 | native downloads in view prep |
| P3-R | 497.342 | 240.877 | 738.219 | CTDP complete prep + eager view reuse |
| P6 | 497.342 | 223.035 | 720.377 | CTDP complete prep + pipelined view reuse |
| P4 old | 839.254 | 582.377 | 1421.631 | reference only; 10-profile prep, no reuse |
| P3 old | 839.254 | 639.294 | 1478.548 | reference only; 10-profile prep, no reuse |

Ratios:
- P6 full / P2-R full = 3.290x (P2-R is 3.29x faster than P6)
- P6 full / P0-R full = 2.280x (P0-R is 2.28x faster than P6)
- P6 full vs P3-R full: P6 is 1.0248x (only 2.4% better)
- P6 full vs old P4 full: 1.97x
