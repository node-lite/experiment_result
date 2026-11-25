"""Minimal reproducible executor for the NodeLite ordering pilot.

One task = materialize workspace at base commit + apply task patch +
materialize dependency view (install or warm attach) + run mocha tests.
All phases return monotonic wall-clock seconds.
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import time
from dataclasses import dataclass, field
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
NODE_BIN = ROOT / "toolchain" / "node-v18.20.8-linux-x64" / "bin"
NPM_CACHE = ROOT / "cache" / "npm"
REPOS = ROOT / "repos"


def env_for_node() -> dict[str, str]:
    env = dict(os.environ)
    env["PATH"] = f"{NODE_BIN}:{env.get('PATH','')}"
    env["npm_config_cache"] = str(NPM_CACHE)
    env["npm_config_fund"] = "false"
    env["npm_config_audit"] = "false"
    env["CI"] = "1"
    env["HUSKY"] = "0"
    env["NO_COLOR"] = "1"
    env["TERM"] = "dumb"
    return env


def run(cmd: list[str], cwd: Path, timeout: float | None = None) -> subprocess.CompletedProcess:
    return subprocess.run(
        cmd, cwd=str(cwd), env=env_for_node(), capture_output=True, text=True,
        timeout=timeout,
    )


@dataclass
class Task:
    instance_id: str
    profile_id: str
    repo_slug: str
    repo_name: str
    commit: str
    test_files: list[str]
    f2p: list[str]
    patch: str = ""
    patch_path: Path | None = None
    expected_failures: list[str] = field(default_factory=list)


class Executor:
    def __init__(self, work_root: Path, hot_root: Path, node_version: str = "18"):
        self.work_root = work_root
        self.hot_root = hot_root
        self.node_version = node_version
        self.hot_root.mkdir(parents=True, exist_ok=True)
        (self.hot_root / "profile").write_text("")
        self.patch_dir = ROOT / "state" / "patches"
        self.patch_dir.mkdir(parents=True, exist_ok=True)

    # -- state -----------------------------------------------------------------
    def reset(self) -> None:
        if self.hot_root.exists():
            shutil.rmtree(self.hot_root)
        self.hot_root.mkdir(parents=True, exist_ok=True)
        (self.hot_root / "profile").write_text("")
        if self.work_root.exists():
            shutil.rmtree(self.work_root)
        self.work_root.mkdir(parents=True, exist_ok=True)

    def hot_profile(self) -> str:
        try:
            return (self.hot_root / "profile").read_text().strip()
        except FileNotFoundError:
            return ""

    # -- phases ----------------------------------------------------------------
    def materialize_source(self, task: Task, ws: Path) -> float:
        start = time.perf_counter()
        repo = REPOS / task.repo_name
        ws.mkdir(parents=True, exist_ok=True)
        tar = subprocess.Popen(
            ["git", "-C", str(repo), "archive", "--format=tar", task.commit],
            stdout=subprocess.PIPE,
        )
        extract = subprocess.run(["tar", "-x", "-C", str(ws)], stdin=tar.stdout, env=env_for_node())
        tar.wait()
        if extract.returncode != 0 or tar.returncode != 0:
            raise RuntimeError(f"source extraction failed for {task.instance_id}")
        # husky/prepare hooks need a git repository
        subprocess.run(["git", "init", "-q", "."], cwd=str(ws), env=env_for_node(), check=True)
        patch_file = self.patch_dir / f"{task.instance_id}.patch"
        patch_file.write_text(task.patch)
        applied = subprocess.run(
            ["git", "apply", "--whitespace=nowarn", str(patch_file)],
            cwd=str(ws), env=env_for_node(), capture_output=True, text=True,
        )
        if applied.returncode != 0:
            raise RuntimeError(f"patch apply failed for {task.instance_id}: {applied.stderr[-400:]}")
        return time.perf_counter() - start

    def materialize_dependency(self, task: Task, ws: Path) -> tuple[float, str]:
        start = time.perf_counter()
        if self.hot_profile() == task.profile_id and (self.hot_root / "node_modules").is_dir():
            subprocess.run(
                ["cp", "-al", str(self.hot_root / "node_modules"), str(ws / "node_modules")],
                env=env_for_node(), check=True,
            )
            return time.perf_counter() - start, "warm_attach"
        (ws / ".husky").mkdir(exist_ok=True)
        proc = run(["npm", "install", "--offline", "--no-audit", "--no-fund"], ws, timeout=900)
        if proc.returncode != 0:
            raise RuntimeError(f"npm install failed for {task.instance_id}: {proc.stderr[-500:]}")
        # Promote this view to the single warm slot (capacity = 1, LRU).
        hot_nm = self.hot_root / "node_modules"
        if hot_nm.exists():
            shutil.rmtree(hot_nm)
        shutil.move(str(ws / "node_modules"), str(hot_nm))
        (self.hot_root / "profile").write_text(task.profile_id)
        # Re-link so the task can run against its view.
        subprocess.run(["cp", "-al", str(hot_nm), str(ws / "node_modules")], env=env_for_node(), check=True)
        return time.perf_counter() - start, "cold_install"

    def run_tests(self, task: Task, ws: Path) -> tuple[float, dict, str]:
        start = time.perf_counter()
        cmd = ["./node_modules/.bin/mocha"]
        cmd += task.test_files
        cmd += ["--reporter", "json", "--timeout", "30000", "--exit"]
        proc = run(cmd, ws, timeout=900)
        elapsed = time.perf_counter() - start
        payload = {"rc": proc.returncode, "tests": {}, "counts": {}, "stderr_tail": proc.stderr[-800:]}
        try:
            data = json.loads(proc.stdout[proc.stdout.index("{"):])
            for t in data.get("passes", []):
                payload["tests"][t.get("fullTitle", t.get("title", ""))] = "passed"
            for t in data.get("failures", []):
                payload["tests"][t.get("fullTitle", t.get("title", ""))] = "failed"
            payload["counts"] = data.get("stats", {})
        except Exception as error:  # pragma: no cover
            payload["parse_error"] = str(error)
        return elapsed, payload, proc.stdout

    def cleanup(self) -> float:
        start = time.perf_counter()
        for child in list(self.work_root.iterdir()):
            shutil.rmtree(child)
        return time.perf_counter() - start


def evaluate_expectation(task: Task, result: dict) -> dict:
    tests = result.get("tests", {})
    matched = {}
    for name in task.f2p:
        hits = {k: v for k, v in tests.items() if k == name or k.endswith(name) or name in k}
        matched[name] = sorted(set(hits.values()))
    ok = all("failed" in v for v in matched.values()) if matched else False
    return {"f2p_matched": matched, "expected_failure_ok": ok}
