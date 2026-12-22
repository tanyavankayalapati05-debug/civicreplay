# CivicReplay in Docker

Run Docker Desktop in Linux container mode. From the repository root, start the service with the following commands in PowerShell.

    docker compose up --build --wait
    docker compose ps
    docker compose exec -T web python -c "import os; print(os.getuid())"
    py check_container.py --require-data

Open http://127.0.0.1:8002/dashboard/ or http://127.0.0.1:8002/dashboard/insights.html. The API docs are at http://127.0.0.1:8002/docs. The server binds to loopback on the host. The separate port lets you keep the original server on 8001.

The container serves the UI and read-only API. The Windows scheduled job continues collecting data. Compose mounts the existing data and dashboard/areas directories read-only. Individual captures stay on the host. The charts change after successful syncs and a page refresh. Rebuild after code or UI edits.

On a fresh clone create the data directory with New-Item -ItemType Directory -Force data. The area directory should be tracked. Use py check_container.py without --require-data until both cities have captures. The GitHub workflow tests startup without a local capture history. It does not publish images or deploy the dashboard.

    docker compose logs --tail 60 web
    docker compose down

If data looks missing, check the project path, file sharing in Docker Desktop, and whether a manual sync succeeded. On Windows, if an SQLite database is temporarily busy during a write, retry once the sync completes. Do not change the database mounts to writable to work around a read problem. Port 8002 must be free. Docker health only verifies HTTP liveness.
