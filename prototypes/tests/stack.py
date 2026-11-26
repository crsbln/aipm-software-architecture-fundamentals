"""Start and stop the real prototype processes for the tests.

Each component runs as its own uvicorn process on a test port, with its
database in a fresh temporary folder, exactly as a person would run it.
"""
import os
import subprocess
import sys
import time
from pathlib import Path

import httpx

ROOT = Path(__file__).resolve().parent.parent

# name: (folder, uvicorn target, port)
COMPONENTS = {
    "monolith": (ROOT / "monolith", "app:app", 18000),
    "frontend": (ROOT / "multi-service" / "frontend", "server:app", 18100),
    "booking": (ROOT / "multi-service" / "booking_api", "app:app", 18101),
    "notification": (ROOT / "multi-service" / "notification_api", "app:app", 18102),
}
VARIANTS = {
    "monolith": ["monolith"],
    "multi-service": ["notification", "booking", "frontend"],
}


def url(name: str) -> str:
    return f"http://127.0.0.1:{COMPONENTS[name][2]}"


class Stack:
    """All processes of one variant."""

    def __init__(self, variant: str, data_dir: Path):
        self.variant = variant
        self.data_dir = data_dir
        self.procs: dict[str, subprocess.Popen] = {}
        self.env = dict(
            os.environ,
            DATA_DIR=str(data_dir),
            NOTIFY_URL=url("notification"),
            BOOKING_URL=url("booking"),
            FRONTEND_ORIGIN=url("frontend").replace("127.0.0.1", "localhost"),
        )

    # Where the page, the booking API and the confirmation feed live.
    @property
    def page(self) -> str:
        return url("monolith" if self.variant == "monolith" else "frontend")

    @property
    def api(self) -> str:
        return url("monolith" if self.variant == "monolith" else "booking") + "/api"

    @property
    def feed(self) -> str:
        if self.variant == "monolith":
            return url("monolith") + "/api/confirmations"
        return url("notification") + "/confirmations"

    def start(self, name: str) -> float:
        """Start one component; return seconds until /health answered."""
        folder, target, port = COMPONENTS[name]
        t0 = time.perf_counter()
        self.procs[name] = subprocess.Popen(
            [sys.executable, "-m", "uvicorn", target, "--port", str(port),
             "--host", "127.0.0.1", "--log-level", "warning"],
            cwd=folder, env=self.env,
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        for _ in range(200):
            try:
                if httpx.get(f"{url(name)}/health", timeout=0.5).status_code == 200:
                    return time.perf_counter() - t0
            except httpx.HTTPError:
                pass
            time.sleep(0.05)
        raise RuntimeError(f"{name} did not start")

    def stop(self, name: str) -> None:
        p = self.procs.pop(name, None)
        if p:
            p.terminate()
            p.wait(timeout=10)

    def start_all(self) -> dict[str, float]:
        return {n: self.start(n) for n in VARIANTS[self.variant]}

    def stop_all(self) -> None:
        for n in list(self.procs):
            self.stop(n)
