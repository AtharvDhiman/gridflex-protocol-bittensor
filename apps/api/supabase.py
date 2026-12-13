import os

import httpx


class SupabaseStore:
    def __init__(self):
        self.url = os.environ["GRIDFLEX_SUPABASE_URL"].rstrip("/")
        self.key = os.environ["GRIDFLEX_SUPABASE_SERVICE_KEY"]

    def rpc(self, action, payload):
        response = httpx.post(
            f"{self.url}/rest/v1/rpc/gf_{action}",
            json=payload,
            headers={"apikey": self.key, "Authorization": f"Bearer {self.key}"},
            timeout=8,
        )
        if response.status_code == 409:
            raise ValueError("Idempotency key already used for another payload")
        response.raise_for_status()
        return response.json()

    def scenarios(self, owner):
        return self.rpc("list_scenarios", {"p_owner": owner})

    def save(self, owner, data):
        return self.rpc("save_scenario", {"p_owner": owner, "p_data": data})

    def enqueue(self, owner, kind, data, key):
        return self.rpc("enqueue", {"p_owner": owner, "p_kind": kind, "p_data": data, "p_key": key})

    def get(self, owner, job):
        return self.rpc("get_job", {"p_owner": owner, "p_job": job})

    def claim(self, lease=240, job=None):
        return self.rpc("claim", {"p_lease": lease, "p_job": job})

    def complete(self, job, token, result, success=True):
        return self.rpc("finish", {"p_job": job, "p_token": token, "p_result": result, "p_ok": success})
