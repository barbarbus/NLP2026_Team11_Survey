"""Verify the two-condition analysis in a fresh directory and archive its inputs."""
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import zipfile

BASE = Path(__file__).resolve().parent
FULL = BASE / "context_controls"
SHORT = BASE / "paired_controls"


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    previous_manifest = json.loads((SHORT / "Release_Manifest.json").read_text(encoding="utf8"))
    for name, expected in previous_manifest["sha256"].items():
        assert sha(BASE / name) == expected, name
    files = [BASE / n for n in ("Context_Control_Protocol.md", "Context_Control_Report.md",
                                "audit_context_controls.py", "run_context_controls.py",
                                "package_context_controls.py", "run_paired_controls.py",
                                "prepare_paired_controls.py", "run_v3.py", "Paired_Control_Protocol.md",
                                "Polarity_Followup_Protocol.md", "run_polarity_followup.py")]
    files += sorted(p for p in FULL.rglob("*.json") if p.name != "Release_Manifest.json")
    files += sorted(p for p in SHORT.rglob("*.json") if p.name not in {"nli_results.json", "Release_Manifest.json"})
    outputs = ["Context_Control_Report.md", "context_controls/summary.json"]
    with tempfile.TemporaryDirectory(dir=BASE.parent) as temp:
        root = Path(temp)
        for source in files:
            dest = root / source.relative_to(BASE)
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(source, dest)
        subprocess.run([sys.executable, "-X", "utf8", str(root / "audit_context_controls.py")],
                       check=True, stdout=subprocess.DEVNULL)
        assert all(sha(root / name) == sha(BASE / name) for name in outputs)
    manifest = FULL / "Release_Manifest.json"
    hashes = {p.relative_to(BASE).as_posix(): sha(p) for p in files}
    manifest.write_text(json.dumps({"verified_previous_release": True,
                                   "byte_identical_offline_replay": outputs, "sha256": hashes},
                                   ensure_ascii=False, indent=2) + "\n", encoding="utf8")
    archive = BASE.parent / "Team11_Full_Context_Controls_20261202.zip"
    with zipfile.ZipFile(archive, "w", zipfile.ZIP_DEFLATED) as bundle:
        for p in files + [manifest]:
            bundle.write(p, p.relative_to(BASE).as_posix())
    with zipfile.ZipFile(archive) as bundle:
        assert bundle.testzip() is None
        assert all(hashlib.sha256(bundle.read(name)).hexdigest() == expected for name, expected in hashes.items())
    print(f"Verified {len(files) + 1} files with byte-identical offline replay")


if __name__ == "__main__":
    main()
