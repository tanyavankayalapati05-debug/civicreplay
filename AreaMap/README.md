# CivicReplay area map

From the existing CivicReplay folder, run:

    .\.venv\Scripts\python.exe .\AreaMap\areas.py

The script adds a navigation link once to dashboard/index.html and copies Leaflet and the map page to dashboard/areas. Your existing dashboard styles and databases are left alone. The map is available at /dashboard/areas/ on the existing server. Run the command again after new captures. Reload the map page to see updated results.

The collector asks each city's public 311 endpoint for coordinates for up to 2,000 IDs with the most recently stored versions. The lookup runs separately from historical captures, so locations reflect the later lookup. It skips missing, conflicting or out-of-range results using broad geographic bounds, not municipal boundaries. Each displayed cell covers 0.02 degrees of latitude and longitude, approximately 2 km per side. Coordinates shown in the list are approximate cell centers. Cells with fewer than three unique requests are omitted. This reduces disclosure, but is not a formal privacy guarantee. Neither addresses nor individual coordinates are saved in map files. Street tiles from OpenStreetMap require internet. Counts are sample volumes and do not measure service quality.

If collection fails, the previous successful map and its update time stay available. If no file exists, the page explains the missing map. For a public repository exclude generated dashboard/areas/*.json files from commits.

Run tests from the repository root with .\.venv\Scripts\python.exe -m unittest discover -s AreaMap -v

To remove the extension, delete the Area map anchor in dashboard/index.html and remove AreaMap and dashboard/areas. The bundled Leaflet 1.9.4 license is in LICENSE.

## Named areas, issue filters and comparisons

Run areas.py again after installing this version. Use View as of to pick an ending capture and Compare from to select an earlier capture. A blank start means a single snapshot. The issue menu includes types meeting the three-request threshold in at least one square at some capture. Individual issue counts below three are omitted even when the full square is visible.

The display uses up to the latest ten local captures and a fixed sample of up to 2,000 most recently versioned IDs per city. For each capture we use the most recent known version through that capture. Missing rows are carried forward. An increase may reflect sampling. A decrease for one issue may reflect reclassification. Closed records remain counted. The map cannot establish historical movement or an area's resolution rate.

The center of each grid square is matched to polygons from Dallas Neighborhood Associations and Chicago Community Areas. See labels.py for the source endpoints. The name describes only the center, not all requests within that square. Unmatched areas retain coordinates. The collector still works without the boundary service.

## 3D viewer

Extract City3D into the project and run .\.venv\Scripts\python.exe .\City3D\install.py from the project root. This replaces AreaMap source and the static area viewer. Back up custom map edits before installing. Existing history files are reused. Run AreaMap/areas.py after new captures.

Open /dashboard/areas/ in a WebGL-capable browser with internet access. Wheel or pinch to zoom. Right-drag to tilt or rotate. Downtown resets the perspective. Show all areas returns to the city overview. Select a row to inspect the area. Open flat.html for the legacy map.

MapLibre GL JS renders OpenFreeMap Bright vector tiles based on OpenStreetMap data. Building heights are modeled and may be estimates. Photos shows city scenes with credits in images/ATTRIBUTION.md. Google Street View opens an external viewer for the approximate cell center or map center. Imagery may be unavailable or out of date. Neither feature shows incident evidence.
