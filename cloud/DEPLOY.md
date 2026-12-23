# Publishing city data

The Render Blueprint follows main for configuration. Its web service builds the dedicated civic-data branch. Create that branch from the reviewed application commit before syncing the Blueprint. Keep it free of manual edits. The workflow replaces its single generated snapshot commit with a lease to avoid accumulating copies of a large binary. The original sample stays on main.

## Enable collection

1. Create a random key on your own computer. On Windows PowerShell the command below puts the key on your clipboard. Store it in a password manager and in GitHub under Settings → Secrets and variables → Actions → Secrets as CIVIC_SYNC_KEY. Never commit it or paste it into a message.

    py -c "import base64, secrets; print(base64.urlsafe_b64encode(secrets.token_bytes(32)).decode(), end='')" | Set-Clipboard

2. In the Variables tab add CIVIC_SYNC with the value enabled. Run Refresh city snapshots from Actions on main. Check the collection and publication jobs. Check Render for a successful deployment from civic-data and compare the publication time with the workflow.
3. The schedule targets 00:23, 06:23, 12:23 and 18:23 UTC. Runs can be delayed. Set CIVIC_SYNC to disabled to pause. Check GitHub Actions usage, artifact storage and Render build minutes before enabling. Keep spending limits at zero for a no-cost demo.

## Recovery and limitations

The first cloud run starts a new series. The demo IDs in the original sample cannot safely be matched to city IDs. Future runs restore both SQLite databases and the sync log from the preceding successful run using an authenticated encrypted artifact. The key stays in Actions. Protect main and review workflow edits before merging. Only the sanitized export is published. Categories, dates, departments and approximate map cells can still be identifying in combination.

If either city or its map fails, the last published data remains available. Check Actions first. Failed attempts do not appear in the public log. Encrypted checkpoints expire after four days and depend on the key. If a checkpoint expires or cannot be decrypted, restore from a trusted backup before resuming. The export stops at 40 MB. This is a bounded portfolio demonstration, not a permanent archive. Plan durable database storage for extended operation.

For a local export, run python auto_sync.py run, python cloud/prepare.py and python cloud/validate.py in sequence from the project root. Never commit the data folder or state.bin.
