# CivicReplay

Track changes in Dallas and Chicago 311 service requests.

[Open the dashboard](https://civicreplay.onrender.com/) · [Explore Insights](https://civicreplay.onrender.com/dashboard/insights.html) · [Try the API](https://civicreplay.onrender.com/docs)

A streetlight complaint can appear open in two reports even if it closed and reopened between them. CivicReplay preserves the changes it observes, so you can inspect the history behind a status or a summary count.

![Dallas dashboard with 5,511 observed requests across 11 captures](docs/screens/desktop-overview.jpg)

## Try the demo

1. Choose Dallas or Chicago and open **Requests**. Select a request to inspect its recorded history.
2. Open **Changes** and choose two captures. Compare how many requests were first observed with how many existing requests changed.
3. Check **Collection history** (**History** on mobile) for gaps in coverage. Open **Insights** to see whether the available captures support a comparison.

On a phone, open the [dashboard](https://civicreplay.onrender.com/dashboard/) and choose **Add to Home Screen** from Safari’s Share menu or Chrome’s menu on Android. City records require a connection. If a page cannot load, reconnect and tap **Try again**.

## An example from Chicago

Between captures 6 and 7 in the December 22, 2026 sample, CivicReplay saw 427 requests for the first time and recorded 174 updates to existing requests. Of those updates, 36 moved from the open group to the closed group. Counting all 174 as resolutions would overstate what happened. The closed group also includes cancellations.

In **Insights**, drag the timeline to a capture and select a comparison period. It counts every recorded transition in the interval, including changes that cancel each other out by the end.

![Chicago transitions between two captures, with the preceding intervals shown below](docs/screens/desktop-range.jpg)

<details>
<summary>See the mobile views</summary>

<p>
<img src="docs/screens/phone-overview.jpg" width="23%" alt="Dallas city selector">
<img src="docs/screens/phone-requests.jpg" width="23%" alt="Request search and filters">
<img src="docs/screens/phone-insights.jpg" width="23%" alt="Chicago insights">
<img src="docs/screens/phone-range.jpg" width="23%" alt="Chicago comparison controls and results">
</p>

</details>

Screenshots show the December 22 sample. [City photograph credits](dashboard/images/ATTRIBUTION.md) · [Request explorer](docs/screens/desktop-requests.jpg) · [Chicago overview](docs/screens/desktop-insights.jpg)

## Coverage

The original sample contains 5,511 Dallas requests and 12,998 Chicago requests. These counts describe the sample collected by CivicReplay. Cities publish different categories and statuses, so the totals alone cannot tell you which city responds faster.

Demo IDs replace municipal request numbers. Check the publication time on the site. The [scheduled collector](cloud/DEPLOY.md) can publish a new snapshot every six hours once configured. After inactivity, the free Render instance can take a minute to wake up.

## How it works

```mermaid
flowchart TD
    D[Dallas 311] --> A[City-specific adapters]
    C[Chicago 311] --> A
    A --> I[Incremental collector]
    I --> S[(SQLite history per city)]
    S --> R[Change detection and replay]
    S --> H[Analytics and collection health]
    R --> F[Read-only FastAPI endpoints]
    H --> F
    F --> U[Dashboard and area maps]
```

The collector runs separately from the web server. A dashboard visit reads saved observations without calling either city. The cloud image restores a prepared snapshot during the Docker build.

### Decisions that affect the results

| Situation | How CivicReplay handles it |
| --- | --- |
| Several records share an update timestamp | Keyset pagination uses a tie-breaker to continue through the batch. |
| A page fails mid-collection | The checkpoint stays at the last committed window so the collector can retry. |
| The next capture repeats a request | An unchanged record adds no new version. |
| A request disappears from a limited result set | Its history remains intact. Absence alone does not prove deletion. |
| A status goes from open to closed and back to open | Replay can count both observed transitions even when the endpoints match. |
| Too few comparable time windows exist | Insights shows the counts and defers the statistical comparison. |

CivicReplay can only reconstruct changes it captured. A transition that happened entirely between observations may be invisible. A city's closure label also cannot establish that a physical repair was completed.

## Run the portfolio snapshot locally

With Docker running, open a terminal in the repository root. These commands use the same Dockerfile as the public demo and require the prepared snapshot in the checkout.

```sh
docker build -f cloud/Dockerfile -t civicreplay-demo .
docker run --rm -p 127.0.0.1:8001:10000 civicreplay-demo
```

Open [the local dashboard](http://127.0.0.1:8001/) or [interactive API documentation](http://127.0.0.1:8001/docs). Press Ctrl+C to stop the container.

## Run the tests

From the repository root in Windows PowerShell, use Python 3.12 to match the cloud image.

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-api.txt
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

Tests cover duplicate prevention, checkpoint recovery, isolation between cities, replay of reverted changes, and missing observations.

To reproduce the screenshots, install Google Chrome and the optional Playwright package with `python -m pip install playwright`, then run `python docs/demo.py`. This check visits the public demo at 1440 and 390 pixels wide and writes the images to `docs/screens/`. It requires at least two saved captures per city.

## Explore the implementation

- [Collector](COLLECTOR.md) and [city adapters](sources.py) — retrieval, retries and source-specific fields
- [Replay engine](replay.py) — historical comparisons and request-level evidence
- [Insights](INSIGHTS.md) — collection health and statistical comparisons
- [REST API](API.md) — local setup and endpoint reference
- [Cloud build](cloud/Dockerfile) and [Render Blueprint](render.yaml) — deployment configuration

## Data sources

[City of Dallas Open Data](https://www.dallasopendata.com/d/4n3h-rfqm) · [Chicago Data Portal](https://data.cityofchicago.org/d/v6vf-nfxy)

CivicReplay is an independent project by Tanya Vankayalapati. Use the official city services to submit a request or check its current status.
