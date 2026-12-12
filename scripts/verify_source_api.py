"""Verify import acceptance and health responsiveness against a live local server."""
import json
import os
import shutil
import socket
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import httpx


def main():
    root = Path(__file__).resolve().parents[1]
    with tempfile.TemporaryDirectory(prefix="manhwa-api-") as directory:
        temporary = Path(directory)
        projects = temporary / "projects"
        inbox = projects / "inbox"
        inbox.mkdir(parents=True)
        shutil.copyfile(root / "reports/phase_1_demo/synthetic_comic.zip", inbox / "comic.zip")
        with socket.socket() as listener:
            listener.bind(("127.0.0.1", 0))
            port = listener.getsockname()[1]
        environment = dict(os.environ)
        environment.update(
            MANHWA_PATHS__PROJECTS=str(projects),
            MANHWA_PATHS__DATABASE=str(temporary / "test.sqlite3"),
            MANHWA_LLM__PROVIDER="disabled",
        )
        with (temporary / "server.log").open("w") as output:
            process = subprocess.Popen(
                [sys.executable, "-m", "uvicorn", "app.main:app", "--port", str(port)],
                cwd=root, env=environment, stdout=output, stderr=output,
            )
            try:
                with httpx.Client(base_url=f"http://127.0.0.1:{port}", timeout=15, trust_env=False) as client:
                    for _ in range(100):
                        try:
                            client.get("/health").raise_for_status()
                            break
                        except httpx.ConnectError:
                            time.sleep(0.1)
                    else:
                        raise RuntimeError("Server startup timeout")
                    started = time.perf_counter()
                    response = client.post("/projects/import", json={"sources": ["comic.zip"]})
                    response.raise_for_status()
                    accepted_seconds = time.perf_counter() - started
                    episode = response.json()["episode_id"]
                    statuses = []
                    for _ in range(200):
                        client.get("/health").raise_for_status()
                        status = client.get(f"/episodes/{episode}").json()["status"]
                        statuses.append(status)
                        if status not in {"queued", "running"}:
                            break
                        time.sleep(0.05)
                    assert status == "completed_with_warnings"
                    assert "running" in statuses
                    manifest = client.get(f"/episodes/{episode}/manifest").json()
                    assert manifest["extraction"]["valid_pages"] == 101
                    result = {
                        "import_http_status": response.status_code,
                        "acceptance_seconds": accepted_seconds,
                        "health_checks_during_polling": len(statuses),
                        "observed_running": "running" in statuses,
                        "final_status": status, "valid_pages": 101,
                    }
                    (root / "reports/phase_1_demo/api_verification.json").write_text(
                        json.dumps(result, indent=2), encoding="utf-8"
                    )
                    print(json.dumps(result, indent=2))
            finally:
                process.terminate()
                process.wait(timeout=15)


if __name__ == "__main__":
    main()
