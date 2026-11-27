# P2 + RG + CostDB Joint Pilot (W30)
Status: **PASS (Pilot)**. 30 real tasks, 8 profiles, 3 paired cold repeats, 4 groups = 12 batches / 360 task runs.

- J0 demand view reuse; J1 fixed first-need background prep; J2 J1+RG objects (0 cross-profile keys); J3 J2+CostDB dispatch.
- Key: J1 vs J0 median 107.6 s (1.39x); J2 vs J1 -2.7 s (noise, no RG hits); J3 vs J2 -2.3 s (noise); Wpair NOT EXERCISED (64 profiles, 64 repos, no same-repo pair).
- One axios task reference drift (old 102 failure set -> new 14); frozen for all groups and recomputed to 30/30.

Commands: `python3 run_joint.py --method J1 --repeat 1 --tasks 30`; `python3 summarize_joint.py`.
