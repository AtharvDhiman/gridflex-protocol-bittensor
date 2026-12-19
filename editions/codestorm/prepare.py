"""Stage a new, self-contained Serverpod app. Never deploy or copy account settings."""

import argparse
import hashlib
import json
import shutil
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
SOURCE = HERE / "server"
SITE = ROOT / "apps/web"
CASES = ROOT / "benchmarks/heldout/cases.jsonl"
EXPECTED = "03b994c237e3ffa6a024d5d375646c617198289b94168f896ce5c56e1ff6014e"
FILES = (
    "pubspec.yaml",
    "pubspec.lock",
    "bin/main.dart",
    "lib/src/dispatch.dart",
    "config/generator.yaml",
    "config/development.yaml",
    ".scloudignore",
    "web/lab/index.html",
    "web/lab/study.css",
    "web/lab/study.js",
)
PUBLIC = {
    "index.html",
    "index.txt",
    "__next.__PAGE__.txt",
    "__next._tree.txt",
    "404.html",
    "benchmarks.json",
    "browser-archive.json",
    "demo.json",
    "deployment-721.json",
    "gridflex-cover.jpg",
    "gridflex-mark.svg",
    "gridflex-testnet-721.mp4",
    "gridflex.en.vtt",
    "registration-721.json",
    "validation.json",
    "weights-721.json",
}
TREES = {
    "_next/static": {".css", ".js", ".mjs", ".ts", ".wasm", ".woff2"},
    "console": {".html", ".txt"},
    "compute": {".json", ".js", ".mjs", ".wasm", ".whl", ".zip"},
    "models": {".onnx", ".json"},
    "ort": {".wasm", ".mjs"},
}


def copy(src, dest, base):
    if not src.is_file() or src.resolve() != base.resolve() / src.relative_to(base):
        raise ValueError(f"Missing or redirected file {src}")
    dest.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(src, dest)


def include_browser(web):
    export = SITE / "out"
    for name in sorted(PUBLIC):
        copy(export / name, web / name, export)
    for folder, extensions in TREES.items():
        for src in sorted((export / folder).rglob("*")):
            if src.is_dir():
                continue
            rel = src.relative_to(export)
            if src.suffix not in extensions or any(s.startswith(".") for s in rel.parts):
                raise ValueError(f"Unexpected public file {rel}")
            copy(src, web / rel, export)
    for path in [
        "console/scenarios/index.html",
        "compute/dispatch-worker.mjs",
        "compute/v0.29.3/python_stdlib.zip",
        "models/registry.json",
    ]:
        if not (web / path).is_file():
            raise ValueError("Incomplete browser edition. Run npm run build:browser.")
    # This independent edition deliberately has no Supabase project.
    (web / "cloud.json").write_text("{}\n", encoding="utf-8")


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--compact", action="store_true", help="Link to the public browser simulator")
    cli.add_argument("--name", default="codestorm-app", help="Fresh directory name inside .runtime")
    options = cli.parse_args()
    if not options.name.startswith("codestorm-") or not options.name.replace("-", "").isalnum():
        cli.error("Choose a name like codestorm-app2")
    data = CASES.read_bytes().replace(b"\r\n", b"\n")
    if hashlib.sha256(data).hexdigest() != EXPECTED:
        raise ValueError("Unexpected study revision. Revalidate the measured results first.")
    dest = ROOT / ".runtime" / options.name
    dest.mkdir(parents=True, exist_ok=False)
    for filename in FILES:
        copy(SOURCE / filename, dest / filename, SOURCE)
    (dest / "assets").mkdir()
    (dest / "assets/cases.jsonl").write_bytes(data)
    web = dest / "web"
    copy(SITE / "public/gridflex-mark.svg", web / "lab/mark.svg", SITE)
    for name in ("Geist-Regular.woff2", "Geist-SemiBold.woff2", "OFL.txt"):
        copy(SITE / "app/fonts" / name, web / "lab" / name, SITE)
    copy(ROOT / "LICENSE", web / "LICENSE", ROOT)
    if options.compact:
        page = web / "lab/index.html"
        page.write_text(
            page.read_text(encoding="utf-8").replace(
                'href="/console/',
                'href="https://atharvdhiman-gridflex-protocol.static.hf.space/console/',
            ),
            encoding="utf-8",
        )
    else:
        include_browser(web)
    files = sorted(p for p in dest.rglob("*") if p.is_file())
    manifest = {
        p.relative_to(dest).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest() for p in files
    }
    dest.with_suffix(".manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    print(f"{dest}: {len(files)} files. The manifest is outside the server directory.")


if __name__ == "__main__":
    main()
