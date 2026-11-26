"""Build the CTDP-only experiment tables from raw records."""
from __future__ import annotations

import csv, hashlib, json, math, statistics
from pathlib import Path

BASE = Path("/mnt/Data/xingkun/node-lite/ctdp_only")
MANIFEST = Path("/mnt/Data/xingkun/node-lite/CTDP/experiments/ctdp_only/profile_manifest.jsonl")
CTDP_OUT = BASE / "ctdp-out"
OUT = BASE / "analysis"
OUT.mkdir(exist_ok=True)


def jl(path: Path) -> list[dict]:
    return [json.loads(l) for l in open(path)] if path.exists() else []


def pct(values: list[float], q: float) -> float:
    if not values:
        return 0.0
    values = sorted(values)
    k = (len(values) - 1) * q
    lo, hi = int(math.floor(k)), int(math.ceil(k))
    return values[lo] + (values[hi] - values[lo]) * (k - lo)


def parse_deps(path: str | None, pm: str) -> set[str]:
    if not path or not Path(path).exists():
        return set()
    text = Path(path).read_text(errors="ignore")
    out: set[str] = set()
    if pm == "npm":
        try:
            data = json.loads(text)
        except Exception:
            return set()
        def walk(node, name=None):
            if isinstance(node, dict):
                ver = node.get("version")
                if name and isinstance(ver, str):
                    out.add(f"{name}@{ver}")
                for k, v in node.items():
                    if k in ("dependencies", "devDependencies", "optionalDependencies", "peerDependencies"):
                        if isinstance(v, dict):
                            for dep, entry in v.items():
                                walk(entry, dep)
        walk(data)
    elif pm == "pnpm":
        try:
            data = json.loads(text)
        except Exception:
            return set()
        def walk(node, name=None):
            if isinstance(node, dict):
                ver = node.get("version")
                if name and isinstance(ver, str):
                    out.add(f"{name}@{ver}")
                for k, v in node.items():
                    walk(v, k)
            elif isinstance(node, list):
                for item in node:
                    walk(item, name)
        walk(data)
    elif pm == "yarn":
        if text.lstrip().startswith("{") and '"value"' in text[:200]:
            for line in text.splitlines():
                try:
                    obj = json.loads(line)
                except Exception:
                    continue
                val = obj.get("value")
                if isinstance(val, str) and "@npm:" in val:
                    name, ver = val.split("@npm:", 1)
                    out.add(f"{name}@{ver}")
        else:
            for line in text.splitlines():
                try:
                    obj = json.loads(line)
                except Exception:
                    continue
                for tree in (obj.get("data", {}) or {}).get("trees", []) if obj.get("type") == "tree" else []:
                    name = tree.get("name")
                    if isinstance(name, str) and "@" in name:
                        out.add(name)
    elif pm == "bun":
        for line in text.splitlines():
            line = line.strip().strip("├└│─ ")
            if "@" in line and not line.startswith("/") and " " not in line:
                out.add(line)
    return out


def main() -> int:
    profiles = {json.loads(l)["profile_id"]: json.loads(l) for l in open(MANIFEST)}
    installs = jl(BASE / "install_runs.jsonl")
    batches = jl(BASE / "batches.jsonl")
    prep = jl(BASE / "preparation_runs.jsonl")
    storage = json.load(open(BASE / "storage_runs.json")) if (BASE / "storage_runs.json").exists() else {}
    run_cfg = json.load(open(BASE / "run_config.json")) if (BASE / "run_config.json").exists() else {}
    prefetch = json.load(open(CTDP_OUT / "prefetch.json")) if (CTDP_OUT / "prefetch.json").exists() else {}
    resolution = json.load(open(CTDP_OUT / "resolution.json")) if (CTDP_OUT / "resolution.json").exists() else {}
    validation = json.load(open(CTDP_OUT / "validation.json")) if (CTDP_OUT / "validation.json").exists() else {}
    stages = jl(BASE / "logs" / "ctdp_prep" / "stages.jsonl")

    # ---------- lockfile provenance ----------
    with open(OUT / "lockfile_provenance.jsonl", "w") as f:
        for p in resolution.get("profiles", []):
            f.write(json.dumps({
                "profile_id": p.get("profile_id"), "dependency_root": p.get("dependency_root"),
                "package_manager": p.get("package_manager"), "package_manager_version": p.get("package_manager_version"),
                "resolution_mode": p.get("resolution_mode"), "resolution_source": p.get("resolution_source"),
                "source_lockfile": p.get("source_lockfile"), "resolved_lockfile": p.get("resolved_lockfile"),
                "source_lockfile_sha256": p.get("source_lockfile_sha256"),
                "resolved_lockfile_sha256": p.get("resolved_lockfile_sha256"),
                "lockfile_changed": p.get("lockfile_changed"), "command": p.get("command"),
                "tool_version": p.get("tool_version"), "resolve_elapsed_ms": p.get("resolve_elapsed_ms"),
                "exit_code": p.get("exit_code"),
            }) + "\n")

    # ---------- artifact dedup / cross-PM ----------
    arts = prefetch.get("artifacts", [])
    profile_pm = {}
    for pid, p in profiles.items():
        for r in p["roots"]:
            profile_pm[(pid, r["dependency_root"])] = r["package_manager"]
    bytes_after = sum(a.get("size_bytes") or 0 for a in arts)
    bytes_before = sum((a.get("size_bytes") or 0) * (a.get("reference_count") or 1) for a in arts)
    cross_pm = []
    for a in arts:
        pms = {profile_pm.get((ref.get("profile_id"), ref.get("dependency_root")))
               for ref in a.get("referenced_by", [])}
        pms.discard(None)
        if len(pms) >= 2:
            cross_pm.append({"artifact_id": a.get("artifact_id"), "name": a.get("name"), "version": a.get("version"),
                             "size_bytes": a.get("size_bytes"), "pms": sorted(pms),
                             "reference_count": a.get("reference_count")})
    dedup = {
        "profiles": len(profiles), "dependency_roots": sum(len(p["roots"]) for p in profiles.values()),
        "dependency_references": sum(a.get("reference_count") or 0 for a in arts),
        "unique_artifacts": len(arts),
        "bytes_before": bytes_before, "bytes_after": bytes_after,
        "dedup_ratio": 1 - bytes_after / bytes_before if bytes_before else None,
        "cross_pm_artifacts": len(cross_pm), "cross_pm_bytes": sum(x["size_bytes"] or 0 for x in cross_pm),
        "cross_pm_examples": sorted(cross_pm, key=lambda x: -(x["size_bytes"] or 0))[:20],
        "integrity_failures": prefetch.get("integrity_failures"),
        "prefetch_downloaded_bytes": prefetch.get("downloaded_bytes"),
    }
    json.dump(dedup, open(OUT / "artifact_dedup.json", "w"), indent=1)

    # ---------- prep ----------
    m_stage_ms = {s["stage"]: s["wall_ms"] for s in stages}
    m_offline_ms = sum(m_stage_ms.values())
    b2_prep = next((b for b in batches if b.get("method") == "B2" and b.get("phase") == "prewarm"), None)
    b2_prep_ms = b2_prep["batch_wall_ms"] if b2_prep else sum(p.get("wall_ms", 0) for p in prep if p.get("method") == "B2")
    b2_prep_net = sum((p.get("record", {}) or {}).get("external_network_bytes", 0) or 0
                      for p in prep if p.get("method") == "B2" and p.get("stage") == "prewarm")
    m_prep_net = prefetch.get("downloaded_bytes", 0) or 0
    prep_by_method = {"B0": 0.0, "B1": 0.0, "B2": b2_prep_ms, "M": m_offline_ms}
    prep_net = {"B0": 0, "B1": 0, "B2": b2_prep_net, "M": m_prep_net}

    # ---------- batches ----------
    batch = {(b["method"], b["round"]): b["batch_wall_ms"] for b in batches}
    installs_by = {}
    for r in installs:
        installs_by.setdefault((r["method"], r["round"]), []).append(r)

    # ---------- main results ----------
    methods = [m for m in ("B0", "B1", "B2", "M") if any(k[0] == m for k in batch)]
    main_rows = []
    for m in methods:
        r1 = batch.get((m, 1), 0) / 1000
        r2 = batch.get((m, 2), 0) / 1000
        rows = installs_by.get((m, 1), []) + installs_by.get((m, 2), [])
        net = sum(r.get("external_network_bytes", 0) or 0 for r in rows) + prep_net[m]
        if m == "B0":
            store = 0
        elif m == "B1":
            store = (storage.get("b1_cache", {}) or {}).get("logical", 0)
        elif m == "B2":
            store = (storage.get("b2_cache", {}) or {}).get("logical", 0)
        else:
            store = sum((storage.get(k, {}) or {}).get("logical", 0) for k in ("cas", "ctdp_native_cache", "m_fallback_cache"))
        ready = sum(1 for r in rows if r.get("ready"))
        main_rows.append({"method": m, "offline_prep_s": prep_by_method[m] / 1000,
                          "round1_batch_s": r1, "round2_batch_s": r2,
                          "total_2rounds_s": prep_by_method[m] / 1000 + r1 + r2,
                          "internet_bytes": net, "persistent_storage_bytes": store,
                          "ready": ready, "attempted": len(rows)})
    with open(OUT / "main_results.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(main_rows[0])); w.writeheader(); w.writerows(main_rows)

    # ---------- per PM ----------
    pm_rows = []
    for m in methods:
        for rnd in (1, 2):
            rows = installs_by.get((m, rnd), [])
            by = {}
            for r in rows:
                by.setdefault(r.get("package_manager"), []).append(r)
            for pm, rs in sorted(by.items()):
                vals = [r.get("install_to_ready_ms", 0) for r in rs]
                pm_rows.append({"method": m, "round": rnd, "package_manager": pm, "n": len(vals),
                                "p50_ms": statistics.median(vals) if vals else 0,
                                "p95_ms": pct(vals, 0.95), "success": sum(1 for r in rs if r.get("ready"))})
    with open(OUT / "per_pm_results.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(pm_rows[0])); w.writeheader(); w.writerows(pm_rows)

    # ---------- speedup / amortization ----------
    mr = {r["method"]: r for r in main_rows}
    speed_rows = []
    if "M" in mr:
        for b in ("B0", "B1", "B2"):
            if b not in mr:
                continue
            speed_rows.append({
                "baseline": b, "method": "M",
                "online_r1_speedup": mr[b]["round1_batch_s"] / mr["M"]["round1_batch_s"] if mr["M"]["round1_batch_s"] else None,
                "online_r2_speedup": mr[b]["round2_batch_s"] / mr["M"]["round2_batch_s"] if mr["M"]["round2_batch_s"] else None,
                "total_2rounds_speedup": mr[b]["total_2rounds_s"] / mr["M"]["total_2rounds_s"] if mr["M"]["total_2rounds_s"] else None,
                "internet_reduction_pct": (1 - mr["M"]["internet_bytes"] / mr[b]["internet_bytes"]) * 100 if mr[b]["internet_bytes"] else None,
                "storage_ratio_M_over_baseline": mr["M"]["persistent_storage_bytes"] / mr[b]["persistent_storage_bytes"] if mr[b]["persistent_storage_bytes"] else None,
            })
    with open(OUT / "speedup.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(speed_rows[0])); w.writeheader(); w.writerows(speed_rows)

    amort = []
    for b in ("B0", "B1", "B2"):
        if b not in mr or "M" not in mr:
            continue
        for m in (b, "M"):
            cum = mr[m]["offline_prep_s"]
            amort.append({"baseline": b, "method": m, "k_rounds": 0, "cumulative_s": cum})
            for rnd in (1, 2):
                cum += mr[m][f"round{rnd}_batch_s"]
                amort.append({"baseline": b, "method": m, "k_rounds": rnd, "cumulative_s": cum})
    with open(OUT / "amortization.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(amort[0])); w.writeheader(); w.writerows(amort)

    # ---------- correctness ----------
    ref = {}
    for r in installs:
        if r["method"] == "B0" and r["round"] == 1:
            ref[r["profile_id"]] = r
    corr = []
    for r in installs:
        snap = r.get("dependency_snapshot", {}) or {}
        pm = r.get("package_manager")
        deps = parse_deps(snap.get("stdout_path"), pm)
        h = hashlib.sha256("\n".join(sorted(deps)).encode()).hexdigest() if deps else None
        ref_r = ref.get(r["profile_id"])
        ref_deps = parse_deps((ref_r or {}).get("dependency_snapshot", {}).get("stdout_path"), pm) if ref_r else set()
        corr.append({"profile_id": r["profile_id"], "method": r["method"], "round": r["round"],
                     "package_manager": pm, "ready": r.get("ready"),
                     "dep_count": len(deps), "dep_hash": h,
                     "ref_dep_count": len(ref_deps),
                     "matches_reference": (deps == ref_deps) if (deps and ref_deps) else None})
    with open(OUT / "correctness.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(corr[0])); w.writeheader(); w.writerows(corr)

    # ---------- per profile ----------
    with open(OUT / "per_profile.csv", "w", newline="") as f:
        w = csv.writer(f); w.writerow(["profile_id", "package_manager", "method", "round",
                                       "install_to_ready_ms", "ready", "dep_count", "matches_reference", "external_network_bytes"])
        corr_key = {(c["profile_id"], c["method"], c["round"]): c for c in corr}
        for r in installs:
            c = corr_key.get((r["profile_id"], r["method"], r["round"]), {})
            w.writerow([r["profile_id"], r.get("package_manager"), r["method"], r["round"],
                        r.get("install_to_ready_ms"), r.get("ready"), c.get("dep_count"),
                        c.get("matches_reference"), r.get("external_network_bytes")])
    # outlier check: same profile/method, one round > 3x the other
    outliers = []
    for r in installs:
        if r["round"] != 2:
            continue
        other = next((x for x in installs if x["profile_id"] == r["profile_id"] and x["method"] == r["method"] and x["round"] == 1), None)
        if other and other.get("install_to_ready_ms") and r.get("install_to_ready_ms", 0) > 3 * other["install_to_ready_ms"]:
            outliers.append({"profile_id": r["profile_id"], "method": r["method"], "round1_ms": other["install_to_ready_ms"],
                             "round2_ms": r.get("install_to_ready_ms")})
    json.dump(outliers, open(OUT / "outliers.json", "w"), indent=1)

    # ---------- network / storage ----------
    with open(OUT / "network_runs.csv", "w", newline="") as f:
        w = csv.writer(f); w.writerow(["method", "round", "profile_id", "external_network_bytes", "request_count", "hosts"])
        for r in installs:
            w.writerow([r["method"], r["round"], r["profile_id"], r.get("external_network_bytes", 0),
                        r.get("external_request_count", 0), "|".join(r.get("external_hosts", []) or [])])
    with open(OUT / "storage_runs.csv", "w", newline="") as f:
        w = csv.writer(f); w.writerow(["component", "logical_bytes", "block_bytes"])
        for k, v in storage.items():
            if isinstance(v, dict) and "logical" in v:
                w.writerow([k, v.get("logical", 0), v.get("blocks", 0)])

    # ---------- summary json ----------
    summary = {
        "run_config": run_cfg, "main": main_rows, "speedup": speed_rows,
        "amortization": amort, "dedup": {k: dedup[k] for k in dedup if k != "cross_pm_examples"},
        "ctdp_stages": stages, "ctdp_validation": {
            "success": validation.get("success_count"), "external_artifact_miss": validation.get("external_artifact_miss_count"),
            "native_failure": validation.get("native_or_system_dependency_failure_count"),
            "other_failure": validation.get("other_failure_count"),
        },
        "correctness": {"total": len(corr), "ready": sum(1 for c in corr if c["ready"]),
                        "deps_compared": sum(1 for c in corr if c["matches_reference"] is not None),
                        "matches": sum(1 for c in corr if c["matches_reference"])},
    }
    summary["outliers"] = json.load(open(OUT / "outliers.json")) if (OUT / "outliers.json").exists() else []
    # ---------- common successful subset (exclude profiles whose dependency set differs) ----------
    bad_profiles = sorted({c["profile_id"] for c in corr if c.get("matches_reference") is False})
    common_profiles = [p for p in profiles if p not in bad_profiles]
    common_rows = []
    for m in methods:
        r1 = batch.get((m, 1), 0); r2 = batch.get((m, 2), 0)
        for rnd, key in ((1, "r1"), (2, "r2")):
            rows = installs_by.get((m, rnd), [])
            bad_wall = sum(x.get("task_wall_ms", 0) for x in rows if x["profile_id"] in bad_profiles)
            if rnd == 1: r1 -= bad_wall
            else: r2 -= bad_wall
        rows = [x for x in installs_by.get((m, 1), []) + installs_by.get((m, 2), []) if x["profile_id"] not in bad_profiles]
        net = sum(r.get("external_network_bytes", 0) or 0 for r in rows) + prep_net[m]
        if m == "B0": store = 0
        elif m == "B1": store = (storage.get("b1_cache", {}) or {}).get("logical", 0)
        elif m == "B2": store = (storage.get("b2_cache", {}) or {}).get("logical", 0)
        else: store = sum((storage.get(k, {}) or {}).get("logical", 0) for k in ("cas", "ctdp_native_cache", "m_fallback_cache"))
        common_rows.append({"method": m, "profiles": len(common_profiles),
                            "offline_prep_s": prep_by_method[m] / 1000,
                            "round1_batch_s": r1 / 1000, "round2_batch_s": r2 / 1000,
                            "total_2rounds_s": prep_by_method[m] / 1000 + (r1 + r2) / 1000,
                            "internet_bytes": net, "persistent_storage_bytes": store,
                            "ready": sum(1 for r in rows if r.get("ready")), "attempted": len(rows)})
    with open(OUT / "main_results_common.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(common_rows[0])); w.writeheader(); w.writerows(common_rows)
    cm = {r["method"]: r for r in common_rows}
    common_speed = []
    if "M" in cm:
        for b in ("B0", "B1", "B2"):
            if b not in cm: continue
            common_speed.append({"baseline": b, "profiles": cm["M"]["profiles"],
                "online_r1_speedup": cm[b]["round1_batch_s"] / cm["M"]["round1_batch_s"],
                "online_r2_speedup": cm[b]["round2_batch_s"] / cm["M"]["round2_batch_s"],
                "total_2rounds_speedup": cm[b]["total_2rounds_s"] / cm["M"]["total_2rounds_s"],
                "internet_reduction_pct": (1 - cm["M"]["internet_bytes"] / cm[b]["internet_bytes"]) * 100 if cm[b]["internet_bytes"] else None,
                "storage_ratio_M_over_baseline": cm["M"]["persistent_storage_bytes"] / cm[b]["persistent_storage_bytes"] if cm[b]["persistent_storage_bytes"] else None})
    with open(OUT / "speedup_common.csv", "w", newline="") as f:
        if common_speed:
            w = csv.DictWriter(f, fieldnames=list(common_speed[0])); w.writeheader(); w.writerows(common_speed)
    summary["common_subset"] = {"excluded_profiles": bad_profiles, "profiles": len(common_profiles),
                                "main": common_rows, "speedup": common_speed}

    json.dump(summary, open(OUT / "summary.json", "w"), indent=1)
    print(json.dumps({k: summary[k] for k in ("main", "speedup", "ctdp_validation", "correctness")}, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
