"""Build and test one exact datavibes revision at a time, outside the public tree."""
import os
from pathlib import Path
import re
import shutil
import subprocess
from tempfile import TemporaryDirectory
import zipfile

from . import datavibes as dv, datavibes_import, dbt_replay

ROOT = dv.ROOT
WORK = ROOT / ".work"
CACHE = WORK / "datavibes-release"
REMOTE = f"https://github.com/{dv.ORIGIN}.git"
FAILURES = (OSError, ValueError, subprocess.SubprocessError, zipfile.BadZipFile)


def _git(*args, cwd=ROOT):
    return subprocess.check_output(
        ["git", "--no-replace-objects", *args], cwd=cwd, timeout=90, stderr=subprocess.PIPE,
        env={**os.environ, "GIT_TERMINAL_PROMPT": "0"},
    )


def head():
    result = _git("ls-remote", "--exit-code", REMOTE, "refs/heads/main").decode().strip()
    match = re.fullmatch(r"([0-9a-f]{40})\s+refs/heads/main", result)
    if not match:
        raise ValueError("Invalid datavibes main revision")
    return match[1]


def checkout(revision, dest, repo):
    """Use only Git objects. Never pull into a contributor's checkout or reuse dist/."""
    if not re.fullmatch("[0-9a-f]{40}", revision):
        raise ValueError("Invalid datavibes commit")
    cache = CACHE / "objects.git"
    if not (cache / "HEAD").is_file():
        cache.mkdir(parents=True, exist_ok=True)
        _git("init", "--bare", cwd=cache)
    # Keep a shallow copy for subsequent fallback, even if the sibling
    # repository is later moved or switched to a different branch.
    ref = "refs/poase/" + revision
    try:
        cached = _git("rev-parse", "--verify", ref, cwd=cache).decode().strip()
    except subprocess.CalledProcessError:
        cached = None
    if cached != revision:
        fetch = ("fetch", "--no-tags", "--depth=1")
        spec = f"{revision}:{ref}"
        if (repo / ".git").exists():
            try:
                _git(*fetch, str(repo), spec, cwd=cache)
            except subprocess.CalledProcessError:
                _git(*fetch, REMOTE, spec, cwd=cache)
        else:
            _git(*fetch, REMOTE, spec, cwd=cache)
    archive = dest.parent / "source.zip"
    _git("archive", "--format=zip", "--output=" + str(archive), revision, cwd=cache)
    with zipfile.ZipFile(archive) as source:
        source.extractall(dest)


def _extensions(source, destination):
    # The official build checks these bytes against its own version-specific pins.
    for path in source.glob("v*/wasm_eh/*.duckdb_extension.wasm"):
        target = destination / path.relative_to(source)
        if not target.exists():
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(path, target)


def runner(source, repo):
    pnpm = shutil.which("pnpm")
    if not pnpm:
        raise ValueError("Install the datavibes version of pnpm to validate the importer")
    _extensions(CACHE, source / ".work")
    _extensions(repo / ".work", source / ".work")
    subprocess.run([pnpm, "install", "--frozen-lockfile", "--ignore-scripts",
                    "--prefer-offline", "--reporter=append-only"], cwd=source,
                   check=True, timeout=180, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    subprocess.run(["node", "scripts/build.cjs"], cwd=source, check=True,
                   timeout=180, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    _extensions(source / ".work", CACHE)
    return source / "cli/datavibes.cjs"


def build_dbt(target, portable):
    """A bad POA:SE build cannot be repaired by switching editor versions."""
    dbt = WORK / "dbt-env" / ("Scripts/dbt.exe" if os.name == "nt" else "bin/dbt")
    executable = os.environ.get("POA_DBT") or (str(dbt) if dbt.is_file() else "dbt")
    subprocess.run([executable, "build", "--profiles-dir", ".", "--target-path", str(target),
                    "--log-path", str(target.parent / "dbt-logs")], cwd=ROOT / "dbt",
                   env={**os.environ, "DBT_SEND_ANONYMOUS_USAGE_STATS": "false"},
                   check=True, timeout=180)
    if dbt_replay.build(target, portable) != portable[dbt_replay.OUTPUT]:
        raise ValueError("Fresh dbt build differs from the reviewed browser replay")


def preflight(script):
    """Exercise the generated highlighter before installing or running the CLI."""
    check = r"""
const assert = require("node:assert/strict");
const source = require("node:fs").readFileSync(0, "utf8");
const tokens = [];
const controls = {
  datavibesEditor:{replaceWith(){}}, copy:{}, sql:{scrollLeft:7, scrollTop:21}, lines:{},
  paint:{replaceChildren(){tokens.length=0}, append(...parts){tokens.push(...parts)}}
};
const sandbox = {window:{}, document:{createElement:()=>({}), getElementById:id=>controls[id]}};
require("node:vm").runInNewContext(source, sandbox, {timeout:1000});
const {sql, lines, paint} = controls;
for (const text of ["SELECT 1", "SELECT :revenue::INT, ':quoted', \":identifier\" -- :ignored\n/* :skip */ :period.min, :period.max"]) {
  sql.value = text;
  sandbox.window.datavibes.paint();
  assert.equal(tokens.map(item=>item.textContent ?? item).join(""), text+"\n");
  assert.equal(lines.textContent, text.includes("\n") ? "1\n2" : "1");
  assert.deepEqual([lines.scrollTop, paint.scrollTop, paint.scrollLeft], [21,21,7]);
  const markers = tokens.filter(t=>t.className==="sql-marker").map(t=>t.textContent);
  const expected = source.includes("marker.endpoint") ? [":period.min",":period.max"] : [":period",":period"];
  assert.deepEqual(markers, text.includes("\n") && source.includes("markers(") ? [":revenue",...expected] : []);
}
"""
    try:
        subprocess.run(["node", "-e", check], input=script, check=True, timeout=10)
    except subprocess.CalledProcessError as exc:
        raise ValueError("datavibes SQL highlighting failed the editor preflight") from exc


def smoke(source, pages, offline):
    env = {**os.environ, "NODE_PATH": str(source / "node_modules"),
           "POA_RELEASE": str(pages), "MOC_SITE": str(offline / "site")}
    if os.name == "nt" and not (env.get("MOC_BROWSER") or env.get("DV_BROWSER")):
        edge = Path(os.environ.get("ProgramFiles(x86)", "")) / "Microsoft/Edge/Application/msedge.exe"
        if edge.is_file():
            env["MOC_BROWSER"] = str(edge)
    subprocess.run(["node", str(ROOT / "tests/datavibes-smoke.cjs")],
                   env=env, check=True, timeout=150)


def select(portable, stage, repo=None):
    """Allow one retry against the pin, including the same importer and both editions."""
    pin = dv.verify_public(portable)
    repo = (repo or ROOT.parent / "datavibes").resolve()
    WORK.mkdir(exist_ok=True)
    with TemporaryDirectory(dir=WORK, prefix="dv-") as folder:
        target = Path(folder) / "dbt-target"
        build_dbt(target, portable)
        try:
            latest = head()
        except FAILURES as exc:
            print(f"WARNING: datavibes lookup failed ({exc}). Revalidating pinned {pin}.", flush=True)
            latest = pin

        def attempt(revision):
            print("Validating datavibes", revision, flush=True)
            work = Path(folder) / ("pin" if revision == pin else "update")
            work.mkdir()
            source = work / "source"
            checkout(revision, source, repo)
            inputs = dv.editor_sources(lambda name: (source / name).read_bytes().decode("utf-8"))
            changes = dv.candidate(dv.bundle(revision, inputs), portable[dv.CATALOG])
            if revision == pin and any(portable[k] != v for k, v in changes.items()):
                raise ValueError("The checked-in editor differs from its pinned upstream build")
            preflight(changes[dv.JS])
            cli = runner(source, repo)
            scratch = work / "import"
            scratch.mkdir()
            datavibes_import.validate(cli, target, scratch)
            print("Official importer passed Maine and detected the $1 change.", flush=True)
            pages, offline, files = stage({**portable, **changes}, work)
            smoke(source, pages, offline)
            return changes, pages, files

        if latest != pin:
            try:
                return attempt(latest)
            except FAILURES as exc:
                print(f"WARNING: datavibes {latest} failed ({exc}). Revalidating pinned {pin}.", flush=True)
        return attempt(pin)
