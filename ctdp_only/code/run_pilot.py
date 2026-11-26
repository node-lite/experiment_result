from __future__ import annotations

import argparse, json, os, random, shutil, statistics, subprocess, sys, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
from proxy import CountingProxy
import runner
from runner import (BASE, CACHES, CTDP_OUT, LOGS, RESULTS, WORK, InstallRunner,
                    RegistryBundle, load_profiles, du_bytes)

METHODS = ["B0", "B1", "B2", "M"]


def hardware() -> dict:
    def sh(cmd: str) -> str:
        try:
            return subprocess.run(cmd, shell=True, capture_output=True, text=True, timeout=20).stdout.strip()
        except Exception:
            return ""
    return {
        "hostname": os.uname().nodename,
        "cpu_count": os.cpu_count(),
        "cpu_model": sh("lscpu | grep 'Model name' | head -1").split(":", 1)[-1].strip(),
        "memory_kb": int(sh("grep MemTotal /proc/meminfo").split()[1]),
        "disk": sh(f"df -h {BASE} | tail -1"),
        "kernel": os.uname().release,
        "python": sys.version.split()[0],
        "node_18": sh(f"{runner.NODE_BINS['18']}/node -v"),
        "node_20": sh(f"{runner.NODE_BINS['20']}/node -v"),
        "node_22": sh(f"{runner.NODE_BINS['22']}/node -v"),
        "npm_18": sh(f"{runner.NODE_BINS['18']}/npm -v"),
        "npm_20": sh(f"{runner.NODE_BINS['20']}/npm -v"),
        "npm_22": sh(f"{runner.NODE_BINS['22']}/npm -v"),
        "docker": sh("docker ps 2>&1 | head -1"),
        "unshare": sh("unshare --mount true 2>&1"),
        "filesystem": sh(f"stat -f -c %T {BASE}"),
    }


def code_versions() -> dict:
    out = {}
    for name, path in (("CTDP", "/mnt/Data/xingkun/node-lite/CTDP"),
                       ("NodeLite-Schduler", "/mnt/Data/xingkun/node-lite/NodeLite-Schduler"),
                       ("experiment_result", "/mnt/Data/xingkun/node-lite/experiment_result")):
        out[name] = {
            "head": subprocess.run(["git", "-C", path, "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip(),
            "branch": subprocess.run(["git", "-C", path, "rev-parse", "--abbrev-ref", "HEAD"], capture_output=True, text=True).stdout.strip(),
            "dirty": subprocess.run(["git", "-C", path, "status", "--porcelain"], capture_output=True, text=True).stdout.strip()[:500],
        }
    out["pilot_code_sha256"] = {p.name: __import__("hashlib").sha256(p.read_bytes()).hexdigest()
                                for p in Path(__file__).parent.glob("*.py")}
    return out


def ctdp_prep_records() -> list[dict]:
    stages = CTDP_OUT.parent / "logs" / "ctdp_prep" / "stages.jsonl"
    rows = []
    if stages.exists():
        for line in open(stages):
            r = json.loads(line)
            rows.append({"method": "M", "stage": r["stage"], "wall_ms": r["wall_ms"],
                         "external_rx_bytes": r.get("rx_bytes"), "external_tx_bytes": r.get("tx_bytes"),
                         "success": r["rc"] == 0, "rc": r["rc"], "source": "stages.jsonl"})
    return rows


def storage_summary() -> dict:
    def du(p: Path) -> dict:
        return {"logical": du_bytes(p), "blocks": du_bytes(p, True)} if p.exists() else {"logical": 0, "blocks": 0}
    warm = {}
    if (CTDP_OUT / "warm-cache.json").exists():
        warm = json.load(open(CTDP_OUT / "warm-cache.json"))
    return {
        "cas": du(CTDP_OUT / "cas"),
        "ctdp_native_cache": du(CTDP_OUT / "native-cache"),
        "b1_cache": du(CACHES / "B1"),
        "b2_cache": du(CACHES / "B2"),
        "m_fallback_cache": du(CACHES / "M"),
        "warm_cache_managers": len(warm.get("managers", [])) if isinstance(warm, dict) else 0,
    }


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--run-id", default="pilot-1")
    ap.add_argument("--seed", type=int, default=20261126)
    ap.add_argument("--rounds", type=int, default=2)
    ap.add_argument("--methods", default="B0,B1,B2,M")
    ap.add_argument("--profiles", default="")
    args = ap.parse_args()
    methods = [m.strip() for m in args.methods.split(",") if m.strip()]
    profiles = load_profiles()
    if args.profiles:
        keep = {p.strip() for p in args.profiles.split(",")}
        profiles = [p for p in profiles if p.profile_id in keep or p.safe_id in keep]
    rng = random.Random(args.seed)
    order = list(profiles)
    rng.shuffle(order)

    run_dir = WORK / args.run_id
    if run_dir.exists():
        shutil.rmtree(run_dir)
    (LOGS / "runner" / args.run_id).mkdir(parents=True, exist_ok=True)
    RESULTS.mkdir(exist_ok=True)
    json.dump({"seed": args.seed, "methods": methods, "rounds": args.rounds,
               "method_order": methods, "concurrency": 1, "timeout_s": 1800,
               "order": [p.profile_id for p in order],
               "seed_policy": "random.Random(seed).shuffle over the pilot profile list; same order all methods/rounds",
               "cache_policy": {"B0": "empty cache per task, deleted after",
                                "B1": "shared native cache per PM/version, starts empty per run",
                                "B2": "prewarmed shared native cache, starts empty per run",
                                "M": "CTDP native caches + local CAS registry"},
               "profiles": len(order)},
              open(BASE / "run_config.json", "w"), indent=1)
    json.dump(hardware(), open(BASE / "hardware.json", "w"), indent=1)
    json.dump(code_versions(), open(BASE / "code_versions.json", "w"), indent=1)
    json.dump({"seed": args.seed, "order": [p.profile_id for p in order]},
              open(Path(__file__).parent.parent / "workload_order.json", "w"), indent=1)

    proxy = CountingProxy()
    prep: list[dict] = ctdp_prep_records()
    installs: list[dict] = []
    failures: list[dict] = []
    batches: list[dict] = []
    try:
        for method in methods:
            print(f"=== method {method}", flush=True)
            if method in {"B1", "B2"}:
                shutil.rmtree(CACHES / method, ignore_errors=True)
            registry = None
            if method == "M":
                registry = RegistryBundle()
                print(f"M registry {registry.url} artifacts={len(registry.artifacts)}", flush=True)
            engine = InstallRunner(method, args.run_id, proxy=proxy, registry=registry)
            if method == "B2":
                # one-time native prewarm: run each profile's real install, keep cache, discard outputs
                b0 = time.perf_counter()
                for i, p in enumerate(order):
                    rec = engine.run_task(p, 0, i)
                    rec["phase"] = "prewarm"
                    prep.append({"method": "B2", "stage": "prewarm", "profile_id": p.profile_id,
                                 "wall_ms": rec["install_to_ready_ms"],
                                 "external_network_bytes": rec.get("external_network_bytes"),
                                 "ready": rec["ready"], "record": rec})
                    print(f"  prep {p.safe_id} {rec['install_to_ready_ms']/1000:.1f}s ready={rec['ready']}", flush=True)
                batches.append({"method": "B2", "round": 0, "phase": "prewarm",
                                "batch_wall_ms": (time.perf_counter() - b0) * 1000, "task_count": len(order)})
            for round_no in range(1, args.rounds + 1):
                bstart = time.perf_counter()
                for i, p in enumerate(order):
                    rec = engine.run_task(p, round_no, i)
                    rec["seed"] = args.seed
                    rec["phase"] = "install"
                    installs.append(rec)
                    if not rec["ready"]:
                        failures.append({"method": method, "round": round_no, "profile_id": p.profile_id,
                                         "reason": "install_or_ready_failed", "record": rec})
                    print(f"  r{round_no} {i:02d} {p.safe_id} {rec['install_to_ready_ms']/1000:.1f}s "
                          f"ready={rec['ready']} net={rec.get('external_network_bytes',0)/1e6:.1f}MB", flush=True)
                batches.append({"method": method, "round": round_no, "phase": "install",
                                "batch_wall_ms": (time.perf_counter() - bstart) * 1000, "task_count": len(order)})
            if registry is not None:
                registry.close()
    finally:
        proxy.close()

    with open(BASE / "install_runs.jsonl", "w") as f:
        for r in installs:
            f.write(json.dumps(r) + "\n")
    with open(BASE / "preparation_runs.jsonl", "w") as f:
        for r in prep:
            f.write(json.dumps(r) + "\n")
    with open(BASE / "failures.jsonl", "w") as f:
        for r in failures:
            f.write(json.dumps(r) + "\n")
    with open(BASE / "batches.jsonl", "w") as f:
        for r in batches:
            f.write(json.dumps(r) + "\n")
    json.dump(storage_summary(), open(BASE / "storage_runs.json", "w"), indent=1)
    print("DONE", len(installs), "installs", len(failures), "failures", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
