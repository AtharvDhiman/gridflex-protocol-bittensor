import argparse
import logging
import os
import time

import httpx

from apps.api.store import Store
from gridflex.scenarios import ScenarioSettings
from gridflex.simulation import run

log = logging.getLogger("gridflex.worker")


def execute(job, heavy=True):
    if job["kind"] == "simulation":
        return run(ScenarioSettings.model_validate(job["data"]), heavy=heavy)
    if job["kind"] == "adversarial":
        from gridflex.adversarial import suite

        return suite(heavy=heavy, case=job["data"].get("case"))
    if job["kind"] == "benchmark":
        from scripts.benchmark import benchmark

        return benchmark(job["data"]["count"])
    raise ValueError("unsupported job")


def process(store, job, heavy=True):
    if not job:
        return
    try:
        result = execute(job, heavy)
    except Exception:
        log.exception("job failed id=%s", job["id"])
        store.complete(job["id"], job["token"], {"error": "Job execution failed"}, False)
    else:
        store.complete(job["id"], job["token"], result)


class Remote:
    def __init__(self, url, key):
        if not url.startswith(("https://", "http://127.0.0.1:", "http://localhost:")):
            raise ValueError("worker transport requires HTTPS")
        self.client = httpx.Client(
            base_url=url.rstrip("/"), headers={"Authorization": f"Bearer {key}"}, timeout=8
        )

    def post(self, path, data):
        response = self.client.post("/api/v1/worker/" + path, json=data)
        response.raise_for_status()
        return response.json()

    def claim(self):
        return self.post("claim", {})

    def complete(self, job, token, result, success=True):
        return self.post("complete", {"job": job, "token": token, "result": result, "success": success})


def main():
    argparse.ArgumentParser(description="Run GridFlex simulation worker").parse_args()
    logging.basicConfig(level=logging.INFO)
    remote = os.getenv("GRIDFLEX_WORKER_URL")
    store = (
        Remote(remote, os.environ["GRIDFLEX_WORKER_TOKEN"])
        if remote
        else Store(os.getenv("GRIDFLEX_DB", ".runtime/gridflex.db"))
    )
    while True:
        try:
            job = store.claim()
            if job:
                log.info("claimed job=%s kind=%s", job["id"], job["kind"])
                process(store, job)
            else:
                time.sleep(3)
        except httpx.RequestError:
            log.warning("worker connection unavailable")
            time.sleep(8)


if __name__ == "__main__":
    main()
