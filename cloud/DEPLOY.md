# CivicReplay public snapshot

Run from the project root after a successful Dallas and Chicago auto-sync.

    .\.venv\Scripts\python.exe cloud\prepare.py

The export reads local SQLite in read-only mode. The compressed JSON is intended for a public demonstration and contains public service categories, departments, statuses, dates, run statistics, approximate map cells, and selected sync metadata. IDs are replaced with aliases. No addresses, individual coordinates, original IDs, raw logs or local database files are copied. Rare combinations can still be recognizable. Inspect the snapshot before publishing. Do not use nonpublic sources. The public application and its API allow visitors to read the exported data.

Commit render.yaml and the files in cloud/ including the generated snapshot.json.gz. Do not commit data/. Sign in to Render and connect GitHub with access only to this private repository. Use New > Blueprint, select the civicreplay repository and main branch, then review render.yaml. Select Free for the web service. Do not proceed with a paid plan unless you want it. No disk, database, secret or payment is required by this configuration. Use the assigned onrender.com URL. Test /api/v1/health, /dashboard/, /dashboard/areas/ and /dashboard/insights.html. Check Dallas and Chicago separately.

The build recreates the read-only snapshot inside the Docker image. It is separate from the Windows collector. The site's age and comparison calculations refer to the export time. The free service can sleep. It is not an always-on collector. To update the public demo, rerun the export, commit the updated bundle and use Manual Deploy > Deploy latest commit. Repeated manual deploys consume build minutes. The dashboard theme is applied only during cloud build. The regular Docker Compose configuration is unchanged.

Optional local rehearsal before publishing

    docker build -f cloud/Dockerfile -t civicreplay-demo .
    docker run --rm -p 127.0.0.1:8010:10000 civicreplay-demo

Use http://127.0.0.1:8010/ and press Ctrl+C to stop. Do not use --restore on your laptop. That option is intended only for the fresh image build.
