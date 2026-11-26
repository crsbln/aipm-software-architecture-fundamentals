"""Start all three services of the multi-service prototype in one go.

    uv run python multi-service/run_all.py      (from the prototypes folder)

Then open http://localhost:8100. Ctrl+C stops all three.
To test the failure case, start the services one by one instead
(see README) and leave the notification API out.
"""
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).parent
SERVICES = [
    ("notification_api", "app:app", 8102),
    ("booking_api", "app:app", 8101),
    ("frontend", "server:app", 8100),
]

procs = []
try:
    for folder, target, port in SERVICES:
        procs.append(subprocess.Popen(
            [sys.executable, "-m", "uvicorn", target, "--port", str(port)],
            cwd=HERE / folder))
        print(f"started {folder} on http://localhost:{port}")
    print("open http://localhost:8100  (Ctrl+C to stop)")
    while True:
        time.sleep(1)
except KeyboardInterrupt:
    pass
finally:
    for p in procs:
        p.terminate()
