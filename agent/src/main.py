"""NEURO PC CHECK portable Windows agent.
Read-only inventory. Writes a local JSON report; does not upload telemetry.
"""
from __future__ import annotations
import json
import os
import platform
import socket
import subprocess
from datetime import datetime, timezone
from pathlib import Path

SCHEMA = "neuro-pc-check-report/v1"

def powershell_json(command: str):
    try:
        result = subprocess.run(
            ["powershell", "-NoProfile", "-NonInteractive", "-Command", command],
            capture_output=True, text=True, timeout=20,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)
        )
        if result.returncode != 0 or not result.stdout.strip():
            return None
        return json.loads(result.stdout)
    except Exception:
        return None

def collect_windows():
    if platform.system() != "Windows":
        return {"warning": "Agent ini dirancang untuk Windows."}
    computer = powershell_json("Get-CimInstance Win32_ComputerSystem | Select-Object Manufacturer,Model,Name,TotalPhysicalMemory | ConvertTo-Json -Compress")
    cpu = powershell_json("Get-CimInstance Win32_Processor | Select-Object Name,NumberOfCores,NumberOfLogicalProcessors,MaxClockSpeed | ConvertTo-Json -Compress")
    os_info = powershell_json("Get-CimInstance Win32_OperatingSystem | Select-Object Caption,Version,BuildNumber,OSArchitecture,LastBootUpTime,FreePhysicalMemory,TotalVisibleMemorySize | ConvertTo-Json -Compress")
    disks = powershell_json("Get-CimInstance Win32_DiskDrive | Select-Object Model,MediaType,Size,Status,InterfaceType | ConvertTo-Json -Compress")
    video = powershell_json("Get-CimInstance Win32_VideoController | Select-Object Name,DriverVersion,AdapterRAM | ConvertTo-Json -Compress")
    battery = powershell_json("Get-CimInstance Win32_Battery | Select-Object Name,EstimatedChargeRemaining,BatteryStatus,DesignCapacity,FullChargeCapacity | ConvertTo-Json -Compress")
    memory_modules = powershell_json("Get-CimInstance Win32_PhysicalMemory | Select-Object Manufacturer,PartNumber,Capacity,Speed | ConvertTo-Json -Compress")
    return {
        "computer": computer, "cpu": cpu, "os": os_info,
        "physical_disks": disks, "graphics": video,
        "battery": battery, "memory_modules": memory_modules,
        "note": "WMI/CIM values depend on hardware, firmware, permissions, and driver support. Missing values are not proof of failure."
    }

def main():
    report = {
        "schema": SCHEMA,
        "product": "NEURO PC CHECK Agent",
        "agent_version": "0.1.0",
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "system": {
            "computer_name": socket.gethostname(),
            "platform": platform.platform(),
            "architecture": platform.machine(),
            "python_version": platform.python_version()
        },
        "hardware": collect_windows(),
        "privacy": {
            "read_only": True,
            "uploaded": False,
            "contains_personal_files": False
        },
        "limitations": [
            "SMART health and temperature are not inferred from generic disk status.",
            "Battery design/full-charge capacity may be unavailable from firmware.",
            "GPU memory values may be inaccurate on some systems.",
            "A qualified technician should verify suspected hardware faults."
        ]
    }
    output = Path.cwd() / "diagnostic-report.json"
    output.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    print("\nNEURO PC CHECK Agent")
    print("====================")
    print("Computer :", report["system"]["computer_name"])
    print("Platform :", report["system"]["platform"])
    print("Report   :", output)
    print("\nPemeriksaan selesai. File JSON tersimpan lokal.")
    input("\nTekan Enter untuk keluar...")

if __name__ == "__main__":
    main()
