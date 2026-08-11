"""
Locust Load Testing Script for CareerWave Dashboard Endpoints (locustfile.py)
Simulates concurrent user load against /api/cwi-dashboard and /api/master-dashboard.
Measures response latency under warm TTL cache vs cold cache (?force_refresh=true).
"""

from locust import HttpUser, task, between


class DashboardUser(HttpUser):
    wait_time = between(0.1, 0.5)

    @task(3)
    def test_cwi_dashboard_cache_hit(self):
        """Warm cache request to /api/cwi-dashboard."""
        with self.client.get("/api/cwi-dashboard", name="/api/cwi-dashboard (cache hit)", catch_response=True) as response:
            if response.status_code == 200:
                response.success()
            else:
                response.failure(f"Failed with status {response.status_code}")

    @task(3)
    def test_master_dashboard_cache_hit(self):
        """Warm cache request to /api/master-dashboard."""
        with self.client.get("/api/master-dashboard", name="/api/master-dashboard (cache hit)", catch_response=True) as response:
            if response.status_code == 200:
                response.success()
            else:
                response.failure(f"Failed with status {response.status_code}")

    @task(1)
    def test_master_dashboard_force_refresh(self):
        """Cold cache re-aggregation request via ?force_refresh=true."""
        with self.client.get("/api/master-dashboard?force_refresh=true", name="/api/master-dashboard (force refresh)", catch_response=True) as response:
            if response.status_code == 200:
                response.success()
            else:
                response.failure(f"Failed with status {response.status_code}")
