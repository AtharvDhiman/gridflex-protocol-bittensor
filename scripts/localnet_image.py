"""Install the official local Subtensor binary into a private WSL directory from its OCI image."""

import hashlib
import json
import os
import shutil
import tarfile
import tempfile
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import Request, urlopen

IMAGE = os.getenv("GRIDFLEX_NODE_IMAGE", "raofoundation/subtensor")
TAG = os.getenv("GRIDFLEX_NODE_TAG", "v501")
ACCEPT = ", ".join(
    (
        "application/vnd.oci.image.index.v1+json",
        "application/vnd.oci.image.manifest.v1+json",
        "application/vnd.docker.distribution.manifest.list.v2+json",
        "application/vnd.docker.distribution.manifest.v2+json",
    )
)
ARTIFACTS = {"node-subtensor": "node-subtensor", "localnet.json": "localnet.json"}


def main():
    root = Path(os.getenv("GRIDFLEX_LOCALNET_PATH", str(Path.home() / ".local/share/gridflex/localnet-v501")))
    root.mkdir(parents=True, exist_ok=True)
    query = urlencode({"service": "ghcr.io", "scope": f"repository:{IMAGE}:pull"})
    with urlopen(f"https://ghcr.io/token?{query}", timeout=30) as response:
        token = json.load(response)["token"]

    def request(endpoint):
        return urlopen(
            Request(
                f"https://ghcr.io/v2/{IMAGE}/{endpoint}",
                headers={"Authorization": f"Bearer {token}", "Accept": ACCEPT},
            ),
            timeout=90,
        )

    with request(f"manifests/{TAG}") as response:
        digest = response.headers["Docker-Content-Digest"]
        manifest = json.load(response)
    if "manifests" in manifest:
        digest = next(
            item["digest"]
            for item in manifest["manifests"]
            if item.get("platform", {}).get("architecture") == "amd64"
            and item["platform"]["os"] == "linux"
        )
        with request(f"manifests/{digest}") as response:
            manifest = json.load(response)
    todo = dict(ARTIFACTS)
    for layer in reversed(manifest["layers"]):
        name = layer["digest"]
        print("Inspecting image layer", name, layer["size"], flush=True)
        with tempfile.TemporaryFile() as raw:
            with request(f"blobs/{name}") as response:
                verifier = hashlib.sha256()
                while chunk := response.read(1024 * 1024):
                    verifier.update(chunk)
                    raw.write(chunk)
                if name != "sha256:" + verifier.hexdigest():
                    raise RuntimeError("Image layer digest mismatch")
            raw.seek(0)
            with tarfile.open(fileobj=raw, mode="r:*") as archive:
                for info in archive:
                    path = Path(info.name).name
                    if path not in todo or not info.isfile():
                        continue
                    destination = root / todo.pop(path)
                    with archive.extractfile(info) as source, destination.open("wb") as output:
                        shutil.copyfileobj(source, output)
                    destination.chmod(0o700 if path.endswith("node-subtensor") else 0o600)
        if not todo:
            break
    if "node-subtensor" in todo:
        raise RuntimeError("Node binary missing from official image")
    evidence = {
        "image": f"ghcr.io/{IMAGE}:{TAG}",
        "digest": digest,
        "binary_sha256": hashlib.file_digest((root / "node-subtensor").open("rb"), "sha256").hexdigest(),
    }
    (root / "image-evidence.json").write_text(json.dumps(evidence, indent=2))
    print(evidence, flush=True)


if __name__ == "__main__":
    main()
