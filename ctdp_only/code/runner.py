"""CTDP-only experiment InstallRunner (Pilot).

Methods:
  B0 fresh install (empty cache per task)
  B1 shared native PM cache
  B2 prewarmed native PM cache
  M  CTDP (global CAS + local registry + CTDP native caches)
All methods use the same real install commands from the SWE-smith profile data,
the same Node version, the same PM version and the same profile order.
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any

BASE = Path("/mnt/Data/xingkun/node-lite/ctdp_only")
NODE_LITE = Path("/mnt/Data/xingkun/node-lite")
CTDP = NODE_LITE / "CTDP"
PILOT_DIR = CTDP / "experiments" / "ctdp_only"
SOURCES = BASE / "sources"
TOOLS = BASE / "tools" / "pm"
WORK = BASE / "work"
CACHES = BASE / "caches"
LOGS = BASE / "logs"
RESULTS = BASE / "results"
CTDP_OUT = BASE / "ctdp-out"
sys.path.insert(0, str(CTDP / "src"))

NODE_BINS = {
    "18": NODE_LITE / "pilot" / "toolchain" / "node-v18.20.8-linux-x64" / "bin",
    "20": NODE_LITE / "pilot" / "toolchain" / "node-v20.19.5-linux-x64" / "bin",
    "22": Path("/home/xingkun/.local/bin"),
}
PM_PREFIX = {
    ("pnpm", None, "9.15.0"): TOOLS / "pnpm",
    ("yarn", "classic", "1.22.22"): TOOLS / "yarn-classic",
    ("yarn", "berry", "3.2.3"): TOOLS / "yarn-berry-3",
    ("yarn", "berry", "4.10.3"): TOOLS / "yarn-berry-4",
    ("bun", None, "1.3.7"): TOOLS / "bun-1.3",
    ("bun", None, "1.2.18"): TOOLS / "bun-1.2",
}


def sh(cmd: list[str] | str, cwd: Path | None = None, env: dict[str, str] | None = None,
       timeout: float | None = None, shell: bool = False) -> subprocess.CompletedProcess:
    return subprocess.run(cmd, cwd=str(cwd) if cwd else None, env=env, shell=shell,
                          capture_output=True, text=True, timeout=timeout)


def du_bytes(path: Path, blocks: bool = False) -> int:
    if not path.exists():
        return 0
    flag = "-s" if blocks else "-sb"
    out = sh(["du", flag, "--block-size=1" if blocks else "", str(path)]).stdout if False else None
    cmd = ["du", "-s", "--block-size=1", str(path)] if blocks else ["du", "-sb", str(path)]
    try:
        out = subprocess.run(cmd, capture_output=True, text=True).stdout.strip()
        return int(out.split()[0]) if out else 0
    except Exception:
        return 0


@dataclass
class Profile:
    profile_id: str
    safe_id: str
    owner: str
    repo: str
    commit: str
    git_url: str
    node_version: str | None
    package_manager: str
    package_manager_version: str | None
    roots: list[dict[str, Any]]
    install_commands: list[str]


def load_profiles() -> list[Profile]:
    rows = [json.loads(l) for l in open(PILOT_DIR / "profile_manifest.jsonl")]
    return [Profile(r["profile_id"], r["safe_profile_id"], r["owner"], r["repo"], r["commit"],
                    r["git_url"], r["node_version"], r["package_manager"], r["package_manager_version"],
                    r["roots"], r["install_commands"]) for r in rows]


def node_bin(profile: Profile) -> Path:
    return NODE_BINS.get(str(profile.node_version) or "20", NODE_BINS["20"])


def pm_key(root: dict[str, Any]) -> tuple[str, str | None, str | None]:
    return (root["package_manager"], root.get("package_manager_variant"), root.get("package_manager_version"))


def make_wrappers(run_id: str) -> Path:
    """Create a bin dir with wrappers for every PM needed by the pilot."""
    bin_dir = WORK / run_id / "bin"
    bin_dir.mkdir(parents=True, exist_ok=True)
    for (pm, variant, version), prefix in PM_PREFIX.items():
        target = prefix / "node_modules" / ".bin" / pm
        if not target.exists():
            continue
        name = f"{pm}-{variant or 'default'}-{version}"
        wrapper = bin_dir / name
        wrapper.write_text(f'#!/bin/sh\nexec "{target}" "$@"\n')
        wrapper.chmod(0o755)
    return bin_dir


def wrapper_for(pm: str, root: dict[str, Any], bin_dir: Path) -> Path | None:
    name = f"{pm}-{root.get('package_manager_variant') or 'default'}-{root.get('package_manager_version')}"
    p = bin_dir / name
    return p if p.exists() else None


def pmbin_for(run_id: str, root: dict[str, Any], bin_dir: Path) -> Path:
    """A per-PM-version bin dir exposing the executable under its plain name."""
    pm = root["package_manager"]
    name = f"{pm}-{root.get('package_manager_variant') or 'default'}-{root.get('package_manager_version')}"
    pmbin = WORK / run_id / "pmbin" / name
    pmbin.mkdir(parents=True, exist_ok=True)
    target = bin_dir / name
    link = pmbin / pm
    if target.exists():
        if link.exists() or link.is_symlink():
            link.unlink()
        link.symlink_to(target)
    return pmbin


class RegistryBundle:
    def __init__(self) -> None:
        from nodelite_deps.registry import LocalArtifactRegistry, load_prefetched_artifacts
        from nodelite_deps.validation import _artifact_maps, _rewrite_package_json, _rewrite_json_lock, _rewrite_text_lock
        self.artifacts = load_prefetched_artifacts(CTDP_OUT)
        self.registry = LocalArtifactRegistry(CTDP_OUT, self.artifacts)
        self.by_source, self.by_package = _artifact_maps(self.artifacts)
        self._rewrite_package_json = _rewrite_package_json
        self._rewrite_json_lock = _rewrite_json_lock
        self._rewrite_text_lock = _rewrite_text_lock

    @property
    def url(self) -> str:
        return self.registry.base_url

    def rewrite(self, ws: Path) -> None:
        for path in ws.rglob("package.json"):
            if "node_modules" in path.parts or ".git" in path.parts:
                continue
            self._rewrite_package_json(path, self.registry, self.by_source, self.by_package)
        for name, kind in (("package-lock.json", "json"), ("npm-shrinkwrap.json", "json"),
                           ("pnpm-lock.yaml", "text"), ("yarn.lock", "text"),
                           ("bun.lock", "text")):
            for path in ws.rglob(name):
                if "node_modules" in path.parts or ".git" in path.parts:
                    continue
                if kind == "json":
                    self._rewrite_json_lock(path, self.registry, self.by_source, self.by_package)
                else:
                    self._rewrite_text_lock(path, self.registry, self.by_source, self.by_package)

    def local_request_stats(self, since: int = 0) -> dict[str, Any]:
        reqs = self.registry.request_log()
        window = reqs[since:]
        return {"local_requests": len(window),
                "local_200": sum(1 for r in window if r.get("status") == 200),
                "local_404": sum(1 for r in window if r.get("status") == 404)}

    def close(self) -> None:
        self.registry.close()


class InstallRunner:
    def __init__(self, method: str, run_id: str, proxy=None, registry: RegistryBundle | None = None):
        self.method = method
        self.run_id = run_id
        self.proxy = proxy
        self.registry = registry
        self.bin_dir = make_wrappers(run_id)
        self.warm = None
        if registry is not None:
            from nodelite_deps.validation import _cache_root
            self._cache_root = _cache_root
            self.warm = json.load(open(CTDP_OUT / "warm-cache.json")) if (CTDP_OUT / "warm-cache.json").exists() else {"managers": []}
        self.log_root = LOGS / "runner" / run_id / method
        self.log_root.mkdir(parents=True, exist_ok=True)
        self.resolution = {}
        res_path = CTDP_OUT / "resolution.json"
        if res_path.exists():
            for item in json.load(open(res_path)).get("profiles", []):
                self.resolution[(item.get("profile_id"), item.get("dependency_root"))] = item

    # -- caches ---------------------------------------------------------
    def cache_dir(self, profile: Profile, root: dict[str, Any], round_no: int) -> Path:
        pm, variant, version = pm_key(root)
        if self.method == "B0":
            return WORK / self.run_id / self.method / f"cache-{profile.safe_id}-{root['dependency_root'].replace('/','_')}-r{round_no}"
        if self.method in {"B1", "B2"}:
            return CACHES / self.method / f"{pm}-{variant or 'default'}-{version or 'default'}"
        # M: native cache created by CTDP warm-cache
        try:
            path = self._cache_root(self.warm, pm, variant, version, CTDP_OUT)
        except Exception:
            path = CACHES / "M" / f"{pm}-{variant or 'default'}-{version or 'default'}"
        path.mkdir(parents=True, exist_ok=True)
        return path

    # -- config ---------------------------------------------------------
    def write_config(self, root_dir: Path, root: dict[str, Any], cache: Path) -> None:
        pm, variant, version = pm_key(root)
        is_m = self.method == "M"
        if pm == "npm":
            if is_m:
                with open(root_dir / ".npmrc", "a") as fh:
                    fh.write(f"\nregistry={self.registry.url}\n")
        elif pm == "pnpm":
            with open(root_dir / ".npmrc", "a") as fh:
                fh.write(f"\nstore-dir={cache}\n")
                if is_m:
                    fh.write(f"registry={self.registry.url}\n")
        elif pm == "yarn" and variant == "classic":
            with open(root_dir / ".yarnrc", "a") as fh:
                if is_m:
                    fh.write(f'\nregistry "{self.registry.url}"\n')
        elif pm == "yarn" and variant == "berry":
            with open(root_dir / ".yarnrc.yml", "a") as fh:
                fh.write(f"\ncacheFolder: {cache}\nenableGlobalCache: false\n")
                if is_m:
                    fh.write(f"npmRegistryServer: {self.registry.url}\nunsafeHttpWhitelist:\n  - 127.0.0.1\n")
        elif pm == "bun":
            cfg = root_dir / "bunfig.toml"
            text = cfg.read_text() if cfg.exists() else ""
            text += f'\n[install]\ncacheDir = "{cache}"\n'
            if is_m:
                text += f'registry = "{self.registry.url}"\n'
            cfg.write_text(text)

    def env_for(self, profile: Profile, root: dict[str, Any], cache: Path, pmbin: Path | None = None) -> dict[str, str]:
        env = dict(os.environ)
        node_dir = node_bin(profile)
        env["PATH"] = f"{node_dir}:{pmbin or self.bin_dir}:{env.get('PATH','')}"
        env["NODELITE_NODE_BIN"] = str(node_dir)
        env["npm_config_cache"] = str(cache)
        env["npm_config_userconfig"] = "/dev/null"
        env["npm_config_fund"] = "false"
        env["npm_config_audit"] = "false"
        env["npm_config_offline"] = "false"
        env["npm_config_prefer_offline"] = "false"
        env["PNPM_CONFIG_OFFLINE"] = "false"
        env["YARN_CACHE_FOLDER"] = str(cache)
        env["YARN_ENABLE_GLOBAL_CACHE"] = "false"
        env["YARN_ENABLE_TELEMETRY"] = "0"
        env["BUN_INSTALL_CACHE_DIR"] = str(cache)
        env["CI"] = "1"
        env["NO_COLOR"] = "1"
        env["TERM"] = "dumb"
        env["GIT_TERMINAL_PROMPT"] = "0"
        if self.proxy is not None:
            env.update({"HTTP_PROXY": self.proxy.url, "HTTPS_PROXY": self.proxy.url,
                        "http_proxy": self.proxy.url, "https_proxy": self.proxy.url,
                        "ALL_PROXY": self.proxy.url, "all_proxy": self.proxy.url,
                        "NO_PROXY": "127.0.0.1,localhost", "no_proxy": "127.0.0.1,localhost"})
        if self.method == "M":
            env["npm_config_registry"] = self.registry.url
        else:
            env["npm_config_registry"] = "https://registry.npmjs.org"
        return env

    # -- execute --------------------------------------------------------
    def run_task(self, profile: Profile, round_no: int, order_index: int) -> dict[str, Any]:
        task_start_perf = time.perf_counter()
        task_start_wall = time.time()
        task_dir = WORK / self.run_id / self.method / f"r{round_no}" / f"{order_index:02d}-{profile.safe_id}"
        ws = task_dir / "ws"
        log_dir = self.log_root / f"r{round_no}" / f"{order_index:02d}-{profile.safe_id}"
        log_dir.mkdir(parents=True, exist_ok=True)
        if task_dir.exists():
            shutil.rmtree(task_dir)
        ws.mkdir(parents=True)
        record: dict[str, Any] = {
            "schema_version": 1, "run_id": self.run_id, "seed": None, "method": self.method,
            "round": round_no, "order_index": order_index, "profile_id": profile.profile_id,
            "repo_commit": profile.commit, "node_version": profile.node_version,
            "package_manager": profile.package_manager, "pm_version_requested": profile.package_manager_version,
            "dependency_roots": [r["dependency_root"] for r in profile.roots],
            "commands": [], "timeout": False, "ready": False, "correctness_status": "unknown",
        }
        # workspace
        ws_start = time.perf_counter()
        subprocess.run(["cp", "-a", f"{SOURCES / profile.safe_id}/.", str(ws)], check=True)
        workspace_before_install_ms = (time.perf_counter() - ws_start) * 1000
        record["workspace_materialize_ms"] = workspace_before_install_ms
        for root in profile.roots:
            rec = self.resolution.get((profile.profile_id, root["dependency_root"]), {})
            resolved = rec.get("resolved_lockfile")
            if not rec.get("source_lockfile") and resolved:
                src = CTDP_OUT / "projects" / profile.safe_id / resolved
                if src.exists():
                    target = ws if root["dependency_root"] == "." else ws / root["dependency_root"]
                    target.mkdir(parents=True, exist_ok=True)
                    shutil.copy(src, target / Path(resolved).name)
                    record.setdefault("canonical_locks", []).append({"field": "resolved_lockfile",
                                                                     "sha256": rec.get("resolved_lockfile_sha256"),
                                                                     "name": Path(resolved).name})
        if self.method == "M":
            self.registry.rewrite(ws)
        # proxy snapshot at task start
        proxy_idx = self.proxy.snapshot() if self.proxy else 0
        registry_idx = len(self.registry.registry.request_log()) if self.registry is not None else 0
        install_start = time.perf_counter()
        root_results = []
        all_ok = True
        for root in profile.roots:
            root_dir = ws if root["dependency_root"] == "." else ws / root["dependency_root"]
            root_dir.mkdir(parents=True, exist_ok=True)
            cache = self.cache_dir(profile, root, round_no)
            cache.mkdir(parents=True, exist_ok=True)
            self.write_config(root_dir, root, cache)
            pmbin = pmbin_for(self.run_id, root, self.bin_dir)
            env = self.env_for(profile, root, cache, pmbin)
            before = {"logical": du_bytes(cache), "blocks": du_bytes(cache, True)}
            root_rec = {"dependency_root": root["dependency_root"], "cache_before": before, "commands": []}
            for cmd in root["install_commands"]:
                name = f"{root['dependency_root'].replace('/','__')}-{len(root_rec['commands']):02d}"
                out_path = log_dir / f"{name}.stdout.log"
                err_path = log_dir / f"{name}.stderr.log"
                t0 = time.perf_counter()
                try:
                    with open(out_path, "w") as out_f, open(err_path, "w") as err_f:
                        proc = subprocess.run(["sh", "-lc", cmd], cwd=str(ws), env=env,
                                              stdout=out_f, stderr=err_f, timeout=1800)
                    rc = proc.returncode
                except subprocess.TimeoutExpired:
                    rc = 124
                    record["timeout"] = True
                elapsed = (time.perf_counter() - t0) * 1000
                root_rec["commands"].append({"command": cmd, "exit_code": rc, "install_ms": elapsed,
                                             "stdout": str(out_path), "stderr": str(err_path)})
                if rc != 0:
                    all_ok = False
                    break
            after = {"logical": du_bytes(cache), "blocks": du_bytes(cache, True)}
            root_rec["cache_after"] = after
            root_rec["cache_bytes_added"] = after["logical"] - before["logical"]
            root_rec["node_modules_bytes"] = du_bytes(root_dir / "node_modules") if (root_dir / "node_modules").exists() else 0
            root_rec["node_modules_present"] = (root_dir / "node_modules").exists()
            root_results.append(root_rec)
            if not all_ok:
                break
        ready_time = time.perf_counter()
        record["install_to_ready_ms"] = (ready_time - install_start) * 1000
        record["workspace_to_ready_ms"] = (ready_time - ws_start) * 1000
        record["roots"] = root_results
        # network
        if self.proxy is not None:
            conns = self.proxy.since(proxy_idx)
            record["external_network_bytes"] = sum(c.up + c.down for c in conns)
            record["external_upload_bytes"] = sum(c.up for c in conns)
            record["external_download_bytes"] = sum(c.down for c in conns)
            record["external_request_count"] = len(conns)
            record["external_hosts"] = sorted({c.host for c in conns})[:20]
        if self.method == "M" and self.registry is not None:
            record.update(self.registry.local_request_stats(registry_idx))
            reqs = self.registry.registry.request_log()[registry_idx:]
            record["local_artifacts"] = sorted({r.get("artifact_id") for r in reqs if r.get("artifact_id")})
            record["local_request_paths"] = [{"path": r.get("path"), "status": r.get("status"),
                                              "artifact_id": r.get("artifact_id")} for r in reqs][:300]
        # verify + dependency snapshot
        record["exit_codes"] = [c["exit_code"] for r in root_results for c in r["commands"]]
        record["ready"] = bool(all_ok and root_results and all(r["node_modules_present"] or self._pnp_present(ws) for r in root_results))
        record["correctness_status"] = "ready" if record["ready"] else "failed"
        record["dependency_snapshot"] = self.snapshot_deps(profile, ws, env, log_dir)
        # cleanup
        cleanup_start = time.perf_counter()
        if self.method == "B0":
            for root in profile.roots:
                cache = self.cache_dir(profile, root, round_no)
                shutil.rmtree(cache, ignore_errors=True)
        shutil.rmtree(ws, ignore_errors=True)
        record["cleanup_ms"] = (time.perf_counter() - cleanup_start) * 1000
        record["task_wall_ms"] = (time.perf_counter() - task_start_perf) * 1000
        record["start_timestamp"] = time.strftime("%Y-%m-%dT%H:%M:%S%z", time.localtime(task_start_wall))
        record["end_timestamp"] = time.strftime("%Y-%m-%dT%H:%M:%S%z")
        return record

    @staticmethod
    def _pnp_present(ws: Path) -> bool:
        return (ws / ".pnp.cjs").exists() or (ws / ".pnp.js").exists()

    def snapshot_deps(self, profile: Profile, ws: Path, env: dict[str, str], log_dir: Path) -> dict[str, Any]:
        root = profile.roots[0]
        pm, variant, _ = pm_key(root)
        node_dir = node_bin(profile)
        if pm == "npm":
            cmd = [str(node_dir / "npm"), "ls", "--all", "--json", "--depth=Infinity"]
        elif pm == "pnpm":
            cmd = ["pnpm", "list", "--json", "--depth", "Infinity"]
        elif pm == "yarn" and variant == "classic":
            cmd = ["yarn", "list", "--json", "--silent"]
        elif pm == "yarn":
            cmd = ["yarn", "info", "--all", "--json"]
        elif pm == "bun":
            cmd = ["bun", "pm", "ls", "--json"]
        else:
            return {"supported": False}
        try:
            proc = subprocess.run(cmd, cwd=str(ws), env=env, capture_output=True, text=True, timeout=600)
        except Exception as e:
            return {"supported": False, "error": str(e)[:200]}
        path = log_dir / "dependency_snapshot.txt"
        path.write_text(proc.stdout)
        return {"supported": True, "command": cmd, "exit_code": proc.returncode,
                "stdout_path": str(path), "stdout_chars": len(proc.stdout)}
