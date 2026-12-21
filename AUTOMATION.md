# Scheduled 311 updates

Install Area Replay and its prerequisites first. From the project folder in Windows PowerShell run the following commands separately. Only enable the task after both cities complete the manual run.

    .\.venv\Scripts\python.exe auto_sync.py run
    .\.venv\Scripts\python.exe auto_sync.py enable
    .\.venv\Scripts\python.exe auto_sync.py status

Enable registers CivicReplay-311 in Windows Task Scheduler under your signed-in account. The triggers are midnight, 6 am, noon and 6 pm local time, including on battery. Missed runs can start later when the PC is available. The task does not wake the computer. It requires an internet connection and an active sign-in. VS Code and the web server may be closed. Keep the project and virtual environment in place. Reopen or refresh the dashboard after a successful update. A task can run for up to 45 minutes.

    .\.venv\Scripts\python.exe auto_sync.py disable
    schtasks.exe /Change /TN CivicReplay-311 /ENABLE

Disable prevents future starts. To remove the task entirely, delete CivicReplay-311 in Task Scheduler. If the task already exists, check its action path before re-enabling. To change folders, remove the old task and register again.

The runner calls the existing incremental sync with a 12-hour initial window, 60-minute overlap and a limit of 60 pages of 500 records per city. It cannot recover changes that never appeared in a capture. A long gap can exhaust that limit. See INCREMENTAL.md for catch-up options. Avoid concurrent manual collectors. Repeated automatic runs use an OS file lock. Each successful database commit is independent of the subsequent map refresh. An unusable map response or failed map write leaves the previous file in place. Partial location coverage may still change counts. Map files show the most recent ten captures. Existing source and area limits apply.

The last completed attempt is printed by status. The local data/auto-sync.jsonl file records the outcomes of completed attempts. Check Task Scheduler for missed starts, crashes or timeouts. A stage of capture or map identifies the failed step. A complete result with zero updates is valid. Data and logs grow over time. Keep data/ and dashboard/areas/*.json out of Git.
