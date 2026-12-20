"""Exercise the live release boundary in an isolated directory. No production edits."""
from hashlib import sha256
import json
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]


def run():
    with TemporaryDirectory(prefix="moc-replay-") as tmp:
        root = Path(tmp)
        for area in ["config","warehouse","pipeline"]:
            shutil.copytree(ROOT/area, root/area)
        site = root / "site"
        site.mkdir()
        shutil.copyfile(ROOT/"site/states.js",site/"states.js")
        lock = root / "config/cms.lock.json"
        src = json.loads(lock.read_bytes())
        for e in src["editions"]:
            dst = root / e["path"]
            dst.parent.mkdir(parents=True,exist_ok=True)
            shutil.copyfile(ROOT/e["path"],dst)

        def command(*flags, failure=None):
            p = subprocess.run([sys.executable,"-B","pipeline/build.py",*flags],cwd=root,
                               capture_output=True,text=True,timeout=150)
            if failure:
                if not p.returncode or failure not in p.stderr:
                    raise AssertionError(p.stderr or "Invalid release accepted")
            elif p.returncode:
                raise AssertionError(p.stderr)
            return p.stdout

        command()
        selected = site / "release.js"
        before = selected.read_bytes()
        prefix = b"window.MOC_RELEASE = "
        parsed = json.loads(before[len(prefix):-2])
        current = json.loads((ROOT/"site/release.js").read_bytes()[len(prefix):-2])
        for field in ("id","series","reasons","editions","checks"):
            if parsed[field]!=current[field]:
                raise AssertionError("Clean build differs on "+field)
        for e in src["editions"]:
            p = Path("site/data") / parsed["id"] / (str(e["year"])+".js")
            if (root/p).read_bytes()!=(ROOT/p).read_bytes():
                raise AssertionError("Recreated shard disagrees with "+str(p))
        stamp = selected.stat().st_mtime_ns
        command()
        # A corrupted source in the copy must not even trigger promotion on an existing release.
        target = root / src["editions"][0]["path"]
        target.write_bytes(target.read_bytes()+b"broken")
        command(failure="differs from lock")
        shutil.copyfile(ROOT/src["editions"][0]["path"],target)
        # A new generation that fails a SQL gate must leave the previous selection untouched.
        gate = root / "warehouse/checks.sql"
        gate.write_text("SELECT 'deliberate failure' AS problem, 1 AS failures",encoding="utf-8")
        command(failure="SQL checks failed")
        if selected.read_bytes()!=before or selected.stat().st_mtime_ns!=stamp:
            raise AssertionError("Replay or failure replaced the last good release")
        shutil.copyfile(ROOT/"warehouse/checks.sql",gate)
        # Recover from a missing active browser file using the already verified bundle.
        selected.rename(site/"held.js")
        command()
        if selected.read_bytes()!=before:
            raise AssertionError("Restored bytes differ")
        command("--check")
        print("Clean rebuild, identical replay, corrupt input, failed SQL and pointer recovery passed.",
              parsed["id"],sha256(before).hexdigest()[:16])


if __name__=="__main__":
    run()
