"""NEURO PC CHECK portable Windows agent.

Read-only hardware inventory. Creates a local JSON file and never uploads telemetry.
Some Windows firmware/drivers do not expose SMART, battery capacity, or thermal sensors.
"""
from __future__ import annotations

import json
import platform
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import socket
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

SCHEMA = "neuro-pc-check-report/v1"
AGENT_VERSION = "0.5.0"
BATTERY_AGENT_PORT = 8765
ALLOWED_ORIGINS = {"https://zidan121.github.io", "http://localhost:8000", "http://127.0.0.1:8000"}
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


def collect_battery_live() -> dict:
    """Read detailed battery telemetry from Windows ACPI/WMI classes."""
    # SELECT * is intentional: some ACPI WMI providers reject property projections.
    charge = powershell_json(
        "Get-CimInstance Win32_Battery -ErrorAction SilentlyContinue | Select-Object * | ConvertTo-Json -Depth 5 -Compress"
    )
    static = powershell_json(
        "Get-CimInstance -Namespace root/wmi -ClassName BatteryStaticData -ErrorAction SilentlyContinue | Select-Object * | ConvertTo-Json -Depth 5 -Compress"
    )
    full = powershell_json(
        "Get-CimInstance -Namespace root/wmi -ClassName BatteryFullChargedCapacity -ErrorAction SilentlyContinue | Select-Object * | ConvertTo-Json -Depth 5 -Compress"
    )
    state = powershell_json(
        "Get-CimInstance -Namespace root/wmi -ClassName BatteryStatus -ErrorAction SilentlyContinue | Select-Object * | ConvertTo-Json -Depth 5 -Compress"
    )
    cycles = powershell_json(
        "Get-CimInstance -Namespace root/wmi -ClassName BatteryCycleCount -ErrorAction SilentlyContinue | Select-Object * | ConvertTo-Json -Depth 5 -Compress"
    )
    temperature = powershell_json(
        "Get-CimInstance -Namespace root/wmi -ClassName BatteryTemperature -ErrorAction SilentlyContinue | Select-Object * | ConvertTo-Json -Depth 5 -Compress"
    )
    runtime = powershell_json(
        "Get-CimInstance -Namespace root/wmi -ClassName BatteryRuntime -ErrorAction SilentlyContinue | Select-Object * | ConvertTo-Json -Depth 5 -Compress"
    )
    def first(value: Any) -> dict:
        items = as_list(value)
        return items[0] if items and isinstance(items[0], dict) else {}
    c, d, f, st, cy, temp, rt = map(first, (charge, static, full, state, cycles, temperature, runtime))
    def numeric(value: Any) -> float | None:
        try:
            return float(value) if value not in (None, "") else None
        except (TypeError, ValueError):
            return None
    designed = numeric(d.get("DesignedCapacity")) or numeric(c.get("DesignCapacity"))
    charged = numeric(f.get("FullChargedCapacity"))
    remaining = numeric(st.get("RemainingCapacity"))
    voltage = numeric(st.get("Voltage"))
    charge_rate = numeric(st.get("ChargeRate"))
    discharge_rate = numeric(st.get("DischargeRate"))
    rate = charge_rate if charge_rate not in (None, 0) else (-discharge_rate if discharge_rate is not None else None)
    health = round(charged / designed * 100, 1) if designed and charged is not None and designed > 0 else None
    cycle_count = numeric(cy.get("CycleCount"))
    status_code = c.get("BatteryStatus")
    status_names = {
        1: "Discharging", 2: "AC connected", 3: "Fully charged",
        4: "Low", 5: "Critical", 6: "Charging", 7: "Charging high",
        8: "Charging low", 9: "Charging critical", 10: "Undefined",
        11: "Partially charged"
    }
    chemistry = d.get("Chemistry") or c.get("Chemistry")
    chemistry_names = {1: "Other", 2: "Unknown", 3: "Lead Acid", 4: "Nickel Cadmium",
                       5: "Nickel Metal Hydride", 6: "Lithium-ion", 7: "Zinc Air", 8: "Lithium Polymer"}
    manufacture_date = d.get("ManufactureDate") or c.get("ManufactureDate")
    manufacturer = d.get("ManufactureName") or d.get("ManufacturerName") or c.get("Manufacturer")
    serial_number = d.get("SerialNumber") or c.get("SerialNumber")
    designed_voltage = numeric(d.get("DesignedVoltage")) or numeric(c.get("DesignVoltage"))
    temperature_raw = numeric(temp.get("Temperature"))
    # BatteryTemperature is reported in tenths of a Kelvin by the ACPI battery class.
    temperature_c = round(temperature_raw / 10 - 273.15, 1) if temperature_raw and temperature_raw > 1000 else None
    estimated_runtime = numeric(c.get("EstimatedRunTime")) or numeric(rt.get("EstimatedRunTime"))
    return {
        "detected": bool(c or d or f or st),
        "name": d.get("DeviceName") or c.get("Name"),
        "manufacturer": manufacturer,
        "serial_number": serial_number,
        "manufacture_date": manufacture_date,
        "device_id": c.get("DeviceID"),
        "chemistry_code": chemistry,
        "chemistry": chemistry_names.get(chemistry, str(chemistry) if chemistry not in (None, "") else None),
        "unique_id": d.get("UniqueID"),
        "configured_capacity_mwh": numeric(d.get("ConfiguredCapacity")),
        "designed_voltage_mv": designed_voltage,
        "charge_percent": c.get("EstimatedChargeRemaining"),
        "battery_status_code": status_code,
        "battery_status": status_names.get(status_code, c.get("Status") or "Tidak diketahui"),
        "charging": st.get("Charging"),
        "discharging": st.get("Discharging"),
        "power_online": st.get("PowerOnline"),
        "critical": st.get("Critical"),
        "remaining_capacity_mwh": remaining,
        "design_capacity_mwh": designed,
        "full_charge_capacity_mwh": charged,
        "health_percent": health,
        "wear_percent": round(100 - health, 1) if health is not None else None,
        "voltage_mv": voltage,
        "voltage_v": round(voltage / 1000, 2) if voltage is not None else None,
        "charge_rate_mw": charge_rate,
        "discharge_rate_mw": discharge_rate,
        "rate_mw": rate,
        "rate_w": round(rate / 1000, 2) if rate is not None else None,
        "cycle_count": int(cycle_count) if cycle_count is not None else None,
        "low_battery_capacity_1_mwh": numeric(d.get("DefaultAlert1")),
        "low_battery_capacity_2_mwh": numeric(d.get("DefaultAlert2")),
        "critical_bias": numeric(d.get("CriticalBias")),
        "temperature_c": temperature_c,
        "estimated_runtime_seconds": estimated_runtime * 60 if estimated_runtime is not None else None,
        "source": "Windows WMI / ACPI firmware",
        "note": "WMI membaca properti lengkap dari kelas baterai. Sebagian nilai tetap bergantung pada dukungan firmware dan driver."
    }


class BatteryRequestHandler(BaseHTTPRequestHandler):
    def _cors(self) -> None:
        origin = self.headers.get("Origin", "")
        if origin in ALLOWED_ORIGINS:
            self.send_header("Access-Control-Allow-Origin", origin)
            self.send_header("Vary", "Origin")
            self.send_header("Access-Control-Allow-Methods", "GET, OPTIONS")
            self.send_header("Access-Control-Allow-Headers", "Content-Type")
            self.send_header("Access-Control-Allow-Private-Network", "true")

    def do_OPTIONS(self) -> None:
        self.send_response(204)
        self._cors()
        self.end_headers()

    def do_GET(self) -> None:
        if self.path not in ("/api/status", "/api/battery"):
            self.send_error(404)
            return
        if self.path == "/api/status":
            payload = {"ok": True, "product": "NEURO PC CHECK Agent", "agent_version": AGENT_VERSION}
        else:
            payload = {"ok": True, "generated_at": datetime.now(timezone.utc).isoformat(), "battery": collect_battery_live()}
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(200)
        self._cors()
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, fmt: str, *args: Any) -> None:
        return


def run_local_battery_server() -> None:
    server = ThreadingHTTPServer(("127.0.0.1", BATTERY_AGENT_PORT), BatteryRequestHandler)
    server.daemon_threads = True
    print("\\nLocal battery bridge aktif: http://127.0.0.1:8765")
    print("Biarkan jendela Agent terbuka saat menggunakan fitur Kesehatan Baterai.")
    print("Tekan Ctrl+C untuk menghentikan Agent.")
    try:
        server.serve_forever(poll_interval=0.5)
    except KeyboardInterrupt:
        print("\\nMenghentikan NEURO PC CHECK Agent...")
    finally:
        server.server_close()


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
        "agent_version": AGENT_VERSION,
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
    run_local_battery_server()


if __name__ == "__main__":
    main()
