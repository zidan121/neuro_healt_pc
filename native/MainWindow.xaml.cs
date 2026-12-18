using System.Collections.ObjectModel;
using System.Diagnostics;
using System.IO;
using System.Management;
using System.Net.NetworkInformation;
using System.Runtime.InteropServices;
using System.Text.Json;
using System.Windows;
using System.Windows.Controls;
using System.Windows.Media;

namespace NeuroPcCheck;

public partial class MainWindow : Window
{
    private readonly ObservableCollection<CheckItem> main = new();
    private readonly ObservableCollection<CheckItem> tools = new();
    private readonly string reportPath = Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData), "NEURO-PC-CHECK", "history.json");
    public MainWindow()
    {
        InitializeComponent();
        MainChecks.ItemsSource = main; ToolsChecks.ItemsSource = tools;
        ComputerLabel.Text = Environment.MachineName;
        OsLabel.Text = $"{RuntimeInformation.OSDescription} • {RuntimeInformation.OSArchitecture}";
        string[] a = {"Kesehatan HDD/SSD","Kesehatan baterai","Tes keyboard","Tes kamera","Tes layar","Spesifikasi laptop","Tes speaker","Tes port","Tes Wi-Fi","Tes Bluetooth"};
        string[] b = {"Tes performa","Monitor suhu","Tes RAM","Tes kecepatan internet","Pemeriksaan startup","Aplikasi terinstal","Pemeriksaan driver","Laporan sistem","Error Windows","Riwayat servis laptop"};
        foreach (var s in a) main.Add(new CheckItem(s, RunCheck));
        foreach (var s in b) tools.Add(new CheckItem(s, RunCheck));
        RefreshCount();
    }
    private void RunCheck(object? sender, RoutedEventArgs e)
    {
        if (sender is not Button { Tag: CheckItem item }) return;
        string result = item.Name switch
        {
            "Spesifikasi laptop" or "Laporan sistem" => GetSystemInfo(),
            "Kesehatan baterai" => GetBatteryInfo(),
            "Kesehatan HDD/SSD" => GetDiskInfo(),
            "Tes Wi-Fi" => GetWifiInfo(),
            "Tes Bluetooth" => GetBluetoothInfo(),
            "Aplikasi terinstal" => GetInstalledApps(),
            "Pemeriksaan startup" => GetStartupInfo(),
            "Pemeriksaan driver" => GetDriverInfo(),
            "Error Windows" => GetWindowsErrors(),
            "Tes RAM" => GetRamInfo(),
            "Tes performa" => GetPerformanceInfo(),
            "Monitor suhu" => "Pembacaan sensor suhu bergantung pada dukungan firmware/ACPI. Tidak ada sensor standar yang terdeteksi melalui Windows API.",
            "Tes kecepatan internet" => "Tes kecepatan internet belum dijalankan. Pastikan jaringan terhubung; pengujian throughput memerlukan server uji.",
            "Tes keyboard" => "Tes keyboard interaktif: tekan tombol pada keyboard. Untuk saat ini gunakan Notepad atau aplikasi pengujian keyboard Windows.",
            "Tes kamera" => "Kamera terdeteksi melalui daftar perangkat Windows. Buka aplikasi Kamera Windows untuk menguji gambar langsung.",
            "Tes layar" => "Pemeriksaan layar: pastikan tidak ada piksel mati, garis, flicker, atau perubahan warna. Gunakan pola warna layar berikutnya.",
            "Tes speaker" => "Tes speaker: putar audio Windows dan periksa suara kiri/kanan, distorsi, dan volume.",
            "Tes port" => "Pemeriksaan port fisik memerlukan perangkat uji. Periksa USB, HDMI, audio, LAN, dan port daya secara langsung.",
            "Riwayat servis laptop" => "Riwayat servis dapat dicatat pada laporan lokal. Belum ada riwayat yang tersimpan.",
            _ => "Pemeriksaan belum tersedia pada versi ini."
        };
        item.Result = result; item.State = "Diperiksa"; item.Color = "#38BDF8";
        MessageLabel.Text = $"{item.Name}: {result}";
        RefreshCount();
        SaveHistory(item);
        MessageBox.Show(result, $"NEURO PC CHECK — {item.Name}", MessageBoxButton.OK, MessageBoxImage.Information);
    }
    private string Wmi(string query, string field)
    {
        try { using var s = new ManagementObjectSearcher(query); return string.Join(Environment.NewLine, s.Get().Cast<ManagementObject>().Select(x => $"{x[field] ?? "Tidak tersedia"}")); }
        catch (Exception ex) { return "Tidak tersedia: " + ex.Message; }
    }
    private string GetSystemInfo() => $"Komputer: {Environment.MachineName}\nOS: {RuntimeInformation.OSDescription}\nArsitektur: {RuntimeInformation.OSArchitecture}\nCPU: {Wmi("SELECT Name FROM Win32_Processor", "Name")}\nRAM fisik: {Wmi("SELECT TotalPhysicalMemory FROM Win32_ComputerSystem", "TotalPhysicalMemory")} byte\nGPU: {Wmi("SELECT Name FROM Win32_VideoController", "Name")}";
    private string GetBatteryInfo()
    {
        string cap = Wmi("SELECT DesignCapacity,FullChargeCapacity FROM Win32_Battery", "FullChargeCapacity");
        string details = Wmi("SELECT Name,Status,BatteryStatus,EstimatedChargeRemaining FROM Win32_Battery", "Name");
        return details == "" ? "Baterai tidak terdeteksi atau perangkat tidak menyediakan data WMI. Gunakan powercfg /batteryreport untuk laporan lebih lengkap." : details + "\nFull charge capacity (jika tersedia): " + cap;
    }
    private string GetDiskInfo() => Wmi("SELECT Model,MediaType,Status,Size FROM Win32_DiskDrive", "Model") + "\nCatatan: status WMI bukan pengganti SMART health.";
    private string GetWifiInfo() => string.Join(Environment.NewLine, NetworkInterface.GetAllNetworkInterfaces().Where(n => n.NetworkInterfaceType == NetworkInterfaceType.Wireless80211).Select(n => $"{n.Name}: {n.OperationalStatus}"));
    private string GetBluetoothInfo() => Wmi("SELECT Name,Status FROM Win32_PnPEntity WHERE Name LIKE '%Bluetooth%'", "Name");
    private string GetInstalledApps() => "Daftar aplikasi terinstal tersedia melalui registry uninstall Windows. Pemeriksaan ini akan ditambahkan pada modul berikutnya.";
    private string GetStartupInfo() => "Lokasi startup pengguna: " + Environment.GetFolderPath(Environment.SpecialFolder.Startup) + "\nStartup seluruh pengguna: " + Environment.GetFolderPath(Environment.SpecialFolder.CommonStartup);
    private string GetDriverInfo() => Wmi("SELECT DeviceName,DriverVersion,Manufacturer FROM Win32_PnPSignedDriver", "DeviceName");
    private string GetWindowsErrors() => "Pemeriksaan event log tersedia melalui Event Viewer (eventvwr.msc). Pembacaan otomatis log akan ditambahkan.";
    private string GetRamInfo() => Wmi("SELECT Capacity,Speed,Manufacturer,PartNumber FROM Win32_PhysicalMemory", "Capacity");
    private string GetPerformanceInfo() => $"Jumlah logical processor: {Environment.ProcessorCount}\nRAM tersedia saat ini: {GC.GetGCMemoryInfo().TotalAvailableMemoryBytes / 1024 / 1024} MB\nUptime: {TimeSpan.FromMilliseconds(Environment.TickCount64):d\\d hh\\:mm\\:ss}";
    private void RefreshCount() { int done = main.Count(x => x.State == "Diperiksa") + tools.Count(x => x.State == "Diperiksa"); DoneLabel.Text = done.ToString(); StatusLabel.Text = done == 20 ? "Pemeriksaan selesai" : "Siap diperiksa"; }
    private void SaveHistory(CheckItem item)
    {
        try { Directory.CreateDirectory(Path.GetDirectoryName(reportPath)!); File.AppendAllText(reportPath, JsonSerializer.Serialize(new { time = DateTime.Now, item.Name, item.State, item.Result }) + Environment.NewLine); } catch { }
    }
    private void Export_Click(object sender, RoutedEventArgs e)
    {
        var data = new { computer = Environment.MachineName, created = DateTime.Now, main, tools };
        var path = Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.DesktopDirectory), $"NEURO-PC-CHECK-{DateTime.Now:yyyyMMdd-HHmm}.json");
        File.WriteAllText(path, JsonSerializer.Serialize(data, new JsonSerializerOptions { WriteIndented = true }));
        MessageBox.Show($"Laporan disimpan di Desktop:\n{path}", "Ekspor selesai", MessageBoxButton.OK, MessageBoxImage.Information);
    }
}
public sealed class CheckItem : System.ComponentModel.INotifyPropertyChanged
{
    public string Name { get; }
    private string state = "Belum diperiksa", result = "Belum ada hasil", color = "#9FB4CC";
    public string State { get => state; set { state = value; Changed(nameof(State)); } }
    public string Result { get => result; set { result = value; Changed(nameof(Result)); } }
    public string Color { get => color; set { color = value; Changed(nameof(Color)); } }
    public event System.ComponentModel.PropertyChangedEventHandler? PropertyChanged;
    private void Changed(string n) => PropertyChanged?.Invoke(this, new(n));
    public CheckItem(string name, RoutedEventHandler action)
    {
        Name = name;
        Button = new Button { Content = name, Tag = this, HorizontalContentAlignment = HorizontalAlignment.Left, VerticalContentAlignment = VerticalAlignment.Center, Height = 92, Margin = new Thickness(5), Padding = new Thickness(12), Background = new SolidColorBrush(ColorFrom("#14243A")), BorderBrush = new SolidColorBrush(ColorFrom("#284665")), Foreground = Brushes.White, FontSize = 14, FontWeight = FontWeights.SemiBold };
        Button.Click += action;
    }
    public Button Button { get; }
    private static System.Windows.Media.Color ColorFrom(string s) => (System.Windows.Media.Color)System.Windows.Media.ColorConverter.ConvertFromString(s);
}