"""NEURO PC CHECK portable Windows agent.

Read-only hardware inventory. Creates a local JSON file and never uploads telemetry.
Some Windows firmware/drivers do not expose SMART, battery capacity, or thermal sensors.
"""
from __future__ import annotations

import json
import platform
import socket
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

SCHEMA = "neuro-pc-check-report/v1"
HIDDEN = getattr(subprocess, "CREATE_NO_WINDOW", 0)


def powershell_json(command: str, timeout: int = 25) -> Any:
    """Run a read-only PowerShell query and decode its JSON output."""
    try:
        result = subprocess.run(
            ["powershell.exe", "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "RemoteSigned", "-Command", command],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout,
            creationflags=HIDDEN,
        )
        if result.returncode != 0 or not result.stdout.strip():
            return None
        return json.loads(result.stdout.lstrip("\ufeff"))
    except (OSError, subprocess.SubprocessError, json.JSONDecodeError):
        return None


def as_list(value: Any) -> list:
    if value is None:
        return []
    return value if isinstance(value, list) else [value]


def collect_windows() -> dict:
    if platform.system() != "Windows":
        return {"warning": "Agent ini dirancang untuk Windows."}

    computer = powershell_json(
        "Get-CimInstance Win32_ComputerSystem | Select-Object Manufacturer,Model,Name,TotalPhysicalMemory | ConvertTo-Json -Compress"
    )
    cpu = powershell_json(
        "Get-CimInstance Win32_Processor | Select-Object Name,NumberOfCores,NumberOfLogicalProcessors,MaxClockSpeed | ConvertTo-Json -Compress"
    )
    os_info = powershell_json(
        "Get-CimInstance Win32_OperatingSystem | Select-Object Caption,Version,BuildNumber,OSArchitecture,LastBootUpTime,FreePhysicalMemory,TotalVisibleMemorySize | ConvertTo-Json -Compress"
    )
    disks = powershell_json(
        "Get-CimInstance Win32_DiskDrive | Select-Object Model,MediaType,Size,Status,InterfaceType | ConvertTo-Json -Compress"
    )
    physical_disks = powershell_json(
        "Get-PhysicalDisk -ErrorAction SilentlyContinue | Select-Object FriendlyName,MediaType,HealthStatus,OperationalStatus,Size,BusType | ConvertTo-Json -Compress"
    )
    # Optional; many USB bridges and storage drivers do not expose reliability counters.
    disk_reliability = powershell_json(
        "Get-PhysicalDisk -ErrorAction SilentlyContinue | ForEach-Object { $disk = $_; try { $counter = Get-StorageReliabilityCounter -PhysicalDisk $disk -ErrorAction Stop; [pscustomobject]@{ disk = ($disk | Select-Object FriendlyName,MediaType,BusType,Size); Temperature = $counter.Temperature; Wear = $counter.Wear; PowerOnHours = $counter.PowerOnHours; ReadErrorsTotal = $counter.ReadErrorsTotal; WriteErrorsTotal = $counter.WriteErrorsTotal; Available = $true } } catch { [pscustomobject]@{ disk = ($disk | Select-Object FriendlyName,MediaType,BusType,Size); Available = $false } } } | ConvertTo-Json -Depth 4 -Compress"
    )
    volumes = powershell_json(
        "Get-Volume -ErrorAction SilentlyContinue | Where-Object DriveLetter | Select-Object DriveLetter,FileSystemLabel,FileSystem,DriveType,HealthStatus,Size,SizeRemaining | ConvertTo-Json -Compress"
    )
    motherboard = powershell_json(
        "Get-CimInstance Win32_BaseBoard | Select-Object Manufacturer,Product,Version | ConvertTo-Json -Compress"
    )
    bios = powershell_json(
        "Get-CimInstance Win32_BIOS | Select-Object Manufacturer,SMBIOSBIOSVersion,ReleaseDate | ConvertTo-Json -Compress"
    )
    video = powershell_json(
        "Get-CimInstance Win32_VideoController | Select-Object Name,DriverVersion,AdapterRAM,VideoModeDescription | ConvertTo-Json -Compress"
    )
    battery = powershell_json(
        "Get-CimInstance Win32_Battery -ErrorAction SilentlyContinue | Select-Object Name,EstimatedChargeRemaining,BatteryStatus | ConvertTo-Json -Compress"
    )
    battery_static = powershell_json(
        "Get-CimInstance -Namespace root/wmi -ClassName BatteryStaticData -ErrorAction SilentlyContinue | Select-Object DesignedCapacity,DesignedVoltage,Chemistry | ConvertTo-Json -Compress"
    )
    battery_full = powershell_json(
        "Get-CimInstance -Namespace root/wmi -ClassName BatteryFullChargedCapacity -ErrorAction SilentlyContinue | Select-Object FullChargedCapacity | ConvertTo-Json -Compress"
    )
    battery_status = powershell_json(
        "Get-CimInstance -Namespace root/wmi -ClassName BatteryStatus -ErrorAction SilentlyContinue | Select-Object RemainingCapacity,Charging,Discharging,PowerOnline,Voltage | ConvertTo-Json -Compress"
    )
    memory_modules = powershell_json(
        "Get-CimInstance Win32_PhysicalMemory | Select-Object Manufacturer,PartNumber,Capacity,Speed,ConfiguredClockSpeed,FormFactor | ConvertTo-Json -Compress"
    )
    # ACPI zones are not necessarily CPU core temperatures.
    raw_thermal = powershell_json(
        "Get-CimInstance -Namespace root/wmi -ClassName MSAcpi_ThermalZoneTemperature -ErrorAction SilentlyContinue | Select-Object InstanceName,CurrentTemperature | ConvertTo-Json -Compress"
    )

    network_adapters = powershell_json(
        "Get-NetAdapter -ErrorAction SilentlyContinue | Select-Object Name,InterfaceDescription,Status,MacAddress,LinkSpeed,MediaType | ConvertTo-Json -Compress"
    )
    wifi_profiles = powershell_json(
        "netsh wlan show interfaces | Out-String | ConvertTo-Json -Compress"
    )
    bluetooth_devices = powershell_json(
        "Get-PnpDevice -Class Bluetooth -ErrorAction SilentlyContinue | Select-Object FriendlyName,Status,InstanceId | ConvertTo-Json -Compress"
    )
    problem_devices = powershell_json(
        "Get-PnpDevice -ErrorAction SilentlyContinue | Where-Object { $_.Status -ne 'OK' } | Select-Object Class,FriendlyName,Status,Problem,InstanceId | ConvertTo-Json -Compress"
    )
    startup_items = powershell_json(
        "Get-CimInstance Win32_StartupCommand -ErrorAction SilentlyContinue | Select-Object Name,Command,Location,User | ConvertTo-Json -Compress"
    )
    installed_apps = powershell_json(
        "$paths = @('HKLM:\\Software\\Microsoft\\Windows\\CurrentVersion\\Uninstall\\*','HKLM:\\Software\\WOW6432Node\\Microsoft\\Windows\\CurrentVersion\\Uninstall\\*','HKCU:\\Software\\Microsoft\\Windows\\CurrentVersion\\Uninstall\\*'); Get-ItemProperty $paths -ErrorAction SilentlyContinue | Where-Object DisplayName | Select-Object DisplayName,DisplayVersion,Publisher,InstallDate | Sort-Object DisplayName | ConvertTo-Json -Compress"
    )
    system_errors = powershell_json(
        "Get-WinEvent -FilterHashtable @{LogName='System'; Level=1,2; StartTime=(Get-Date).AddDays(-7)} -MaxEvents 30 -ErrorAction SilentlyContinue | Select-Object TimeCreated,Id,LevelDisplayName,ProviderName,Message | ConvertTo-Json -Depth 3 -Compress"
    )
    thermal_zones = []
    for zone in as_list(raw_thermal):
        try:
            raw = float(zone.get("CurrentTemperature"))
            thermal_zones.append({
                "source": "ACPI thermal zone",
                "instance": zone.get("InstanceName"),
                "celsius": round(raw / 10.0 - 273.15, 1),
                "warning": "Bukan pembacaan suhu CPU core yang terjamin."
            })
        except (TypeError, ValueError, AttributeError):
            continue

    return {
        "computer": computer,
        "cpu": cpu,
        "os": os_info,
        "physical_disks": as_list(physical_disks),
        "disk_inventory": as_list(disks),
        "disk_reliability": as_list(disk_reliability),
        "volumes": as_list(volumes),
        "motherboard": motherboard,
        "bios": bios,
        "graphics": as_list(video),
        "battery": as_list(battery),
        "battery_static": as_list(battery_static),
        "battery_full_charge": as_list(battery_full),
        "battery_status": as_list(battery_status),
        "memory_modules": as_list(memory_modules),
        "thermal_zones": thermal_zones,
        "network_adapters": as_list(network_adapters),
        "wifi_interface_report": wifi_profiles,
        "bluetooth_devices": as_list(bluetooth_devices),
        "problem_devices": as_list(problem_devices),
        "startup_items": as_list(startup_items),
        "installed_apps": as_list(installed_apps),
        "recent_system_errors": as_list(system_errors),
        "note": (
            "WMI/CIM values depend on hardware, firmware, Windows version, and driver support. "
            "Missing values are unknown, not proof of failure. Generic disk HealthStatus is not a full SMART diagnosis."
        )
    }


def main() -> None:
    report = {
        "schema": SCHEMA,
        "product": "NEURO PC CHECK Agent",
        "agent_version": "0.4.0",
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "system": {
            "computer_name": socket.gethostname(),
            "platform": platform.platform(),
            "architecture": platform.machine(),
        },
        "hardware": collect_windows(),
        "privacy": {
            "read_only": True,
            "uploaded": False,
            "contains_personal_files": False,
            "serial_numbers_included": False,
        },
        "limitations": [
            "SMART/reliability counters are optional and may be unavailable, especially through USB bridges.",
            "ACPI thermal zones are not guaranteed to represent CPU core temperature.",
            "Battery design/full-charge capacity may be unavailable from firmware.",
            "GPU memory values reported by WMI may be inaccurate on some systems.",
            "Storage reliability counters are optional telemetry, not a complete SMART self-test or guarantee of drive health.",
            "Volume free space is logical filesystem capacity and is not the same as physical drive health.",
            "Installed application and startup inventories may omit per-user or packaged applications depending on Windows permissions.",
            "Recent System event log entries are clues for technician review, not proof that a component is defective.",
            "A full RAM diagnostic requires the Windows Memory Diagnostic or another dedicated memory test; this Agent only inventories RAM modules.",
            "No component is declared healthy or faulty solely because a field is missing.",
            "Review the JSON before sharing it; it includes a computer name and hardware inventory."
        ]
    }
    app_dir = Path(sys.executable).resolve().parent if getattr(sys, "frozen", False) else Path(__file__).resolve().parent
    output = app_dir / "diagnostic-report.json"
    output.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    print("\nNEURO PC CHECK Agent")
    print("====================")
    print("Computer :", report["system"]["computer_name"])
    print("Platform :", report["system"]["platform"])
    print("Report   :", output.resolve())
    print("\nPemeriksaan selesai. File JSON tersimpan lokal.")
    input("\nTekan Enter untuk keluar...")


if __name__ == "__main__":
    main()
