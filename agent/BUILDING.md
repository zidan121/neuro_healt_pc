# Building the portable Windows Agent

## Automated build (recommended)
Every push that changes a file under `agent/` starts the **Build Portable Windows Agent** workflow.

1. Open the repository Actions tab.
2. Open the latest successful **Build Portable Windows Agent** run.
3. Download the `NEURO-PC-CHECK-Agent-Windows` artifact.
4. Extract the ZIP and run `NEURO-PC-CHECK-Agent.exe`.
5. The Agent writes `diagnostic-report.json` beside the EXE, so it is easy to find after a double-click launch.
6. Import that JSON file into the website's Portable Agent page.

## Build locally
On Windows with Python installed:

```bat
cd agent
build-portable.bat
```

The output is `agent/dist/NEURO-PC-CHECK-Agent.exe`.

## Notes
- This is a read-only inventory tool. It does not upload the report.
- Some sensor values are not exposed by every PC, firmware, or driver.
- ACPI thermal-zone readings must not be treated as guaranteed CPU core temperatures.
- Review the report before sharing it because it includes a computer name and hardware inventory.
