# NEURO PC CHECK

Cyber-dark, browser-based laptop and desktop diagnostics with an optional portable Windows companion.

## Current features
- Dedicated 20-check laptop inspection workspace (`features.html`): the 10 core checks and 10 additional diagnostic/service tools.
- Interactive keyboard, camera preview, screen color, speaker tone, Wi-Fi status, supported Bluetooth device discovery, port checklist, and service history.
- Local checklist status, progress summary, JSON export, and print-to-PDF.
- Responsive Cyber Dark dashboard.
- Browser-visible device information (with browser privacy limitations).
- Quick diagnostics for browser, memory hints, storage quota, WebGL, battery API, and network status.
- Lightweight JavaScript compute benchmark.
- Local JSON report export and print-to-PDF.
- Import interface for the portable Agent JSON report.
- Read-only Windows Agent v0.4.0: WMI/CIM inventory, disk reliability telemetry, battery capacity, RAM modules, graphics, ACPI zones, network adapters, Wi-Fi interface report, Bluetooth devices, problem devices, startup entries, installed applications, and recent System error events.

## Run locally
Because this is a static website, you can open `index.html` in a browser. For best results, use a local static server:

```bash
python -m http.server 8000
```

Then open http://localhost:8000.

## Publish with GitHub Pages
1. Open repository **Settings → Pages**.
2. Under **Build and deployment**, choose **Deploy from a branch**.
3. Select branch `main` and folder `/ (root)`.
4. Save and wait for GitHub Pages to publish.
5. The expected site URL is https://zidan121.github.io/neuro_healt_pc/.

## Build the portable Windows Agent
On a Windows development PC with Python installed:

```bat
cd agent
build-portable.bat
```

The executable will be created at `agent/dist/NEURO-PC-CHECK-Agent.exe`. The build output is not committed automatically. The Agent writes `diagnostic-report.json` in its current working directory.

## Important accuracy and privacy notes
- Browsers intentionally restrict access to detailed hardware data. CPU model, physical RAM capacity, SMART health, temperature sensors, and battery wear are not universally accessible to a static website.
- The browser benchmark is a simple relative test, not a certified hardware benchmark.
- Missing telemetry is reported as unavailable, not healthy or faulty.
- The Windows Agent performs read-only inventory and saves data locally. It does not upload reports.
- Review the JSON report before sharing it; computer names and hardware inventory can be identifying.

## Roadmap
1. Validate browser diagnostics on common browsers.
2. Validate Windows Agent v0.4.0 inventories on real hardware; add safe, evidence-based interpretations for the 20 checks.
3. Add trustworthy health scoring only when sufficient evidence exists.
4. Add report comparison and guided upgrade recommendations.


## Download the portable Windows Agent
A GitHub Actions workflow builds the Windows executable whenever files under `agent/` change. Open the repository's **Actions** tab, select **Build Portable Windows Agent**, open the latest successful run, and download the `NEURO-PC-CHECK-Agent-Windows` artifact. The artifact is a ZIP containing the EXE and is retained for 30 days.

## Build and download the full portable application

The **NEURO PC CHECK Portable App** bundles the dashboard, 20-check workspace, CSS, and JavaScript into a single Windows executable. It starts a local-only web server on 127.0.0.1 and opens the interface in the default browser. It does not install a service or upload diagnostic data.

1. Open the repository **Actions** tab.
2. Select **Build NEURO PC CHECK Portable App** and open the latest successful run.
3. Download the artifact **NEURO-PC-CHECK-Portable-Windows**.
4. Extract the ZIP and run `NEURO-PC-CHECK.exe`.
5. Keep its console window open while using the app. Press Ctrl+C in that window to close it.

The portable app uses the browser's supported hardware APIs. Checks that require Windows-only hardware access (for example SMART disk health or detailed battery wear) remain unavailable until a separate native diagnostic module is added.


## Desktop app scope
The portable desktop application opens directly on the **20 Pemeriksaan** workspace. It does not show the separate overview/dashboard. The executable uses an embedded WebView2 window and serves the bundled checklist locally.
