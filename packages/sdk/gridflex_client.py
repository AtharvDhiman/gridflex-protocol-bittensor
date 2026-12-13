"""Minimal SDK for consuming a GridFlex API."""

import httpx


class GridFlex:
    def __init__(self, base_url="http://127.0.0.1:8000", token=None):
        headers = {"Authorization": f"Bearer {token}"} if token else {}
        self.http = httpx.Client(base_url=base_url, headers=headers, timeout=12)

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.http.close()

    def send(self, method, path, **kwargs):
        response = self.http.request(method, "/api/v1/" + path, **kwargs)
        response.raise_for_status()
        return response.json()

    def status(self):
        return self.send("GET", "network/status")

    def submit(self, scenario, idempotency_key):
        return self.send(
            "POST", "simulations", json=scenario, headers={"Idempotency-Key": idempotency_key}
        )

    def simulation(self, job_id):
        return self.send("GET", f"simulations/{job_id}")

    def forecast(self, model, observations):
        return self.send("POST", f"forecasts/{model}", json={"features": observations})
