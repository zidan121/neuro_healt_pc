using Microsoft.Win32;
using System.Collections.ObjectModel;
using System.Diagnostics;
using System.IO;
using System.Management;
using System.Net.NetworkInformation;
using System.Runtime.InteropServices;
using System.Text.Json;
using System.Windows;
using System.Windows.Controls;
using System.Windows.Input;
using System.Windows.Media;
using System.Windows.Threading;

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
        foreach (var s in a) main.Add(new CheckItem(s));
        foreach (var s in b) tools.Add(new CheckItem(s));
        RefreshCount();
    }

    private void RunCheck(object? sender, RoutedEventArgs e)
    {
        if (sender is not Button { Tag: CheckItem item }) return;
        string result;
        switch (item.Name)
        {
            case "Tes keyboard":
                var keyboard = new KeyboardTestWindow(); keyboard.Owner = this; keyboard.ShowDialog();
                result = keyboard.ResultText; break;
            case "Tes layar":
                var screen = new ScreenTestWindow(); screen.Owner = this; screen.ShowDialog();
                result = screen.ResultText; break;
            case "Tes speaker":
                System.Media.SystemSounds.Asterisk.Play();
                System.Media.SystemSounds.Beep.Play();
                result = "Dua nada uji Windows telah diputar. Pastikan suara terdengar jelas dan tidak pecah."; break;
            case "Tes kamera":
                result = "Kamera Windows akan dibuka untuk pratinjau langsung. Aplikasi native ini belum menyematkan stream kamera internal.";
                try { Process.Start(new ProcessStartInfo("microsoft.windows.camera:") { UseShellExecute = true }); } catch { result += "\\nAplikasi Kamera Windows tidak dapat dibuka."; }
                break;
            default: result = item.Name switch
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
                "Monitor suhu" => GetTemperatureInfo(),
                "Tes kecepatan internet" => GetInternetInfo(),
                "Tes port" => GetPortInfo(),
                "Riwayat servis laptop" => GetServiceHistory(),
                _ => "Pemeriksaan belum tersedia."
            }; break;
        }
        item.Result = result; item.State = "Diperiksa";
        MessageLabel.Text = $"{item.Name}: {result.Replace(Environment.NewLine, " ")}";
        RefreshCount(); SaveHistory(item);
        MessageBox.Show(result, $"NEURO PC CHECK — {item.Name}", MessageBoxButton.OK, MessageBoxImage.Information);
    }

    private static string Query(string query, string scope = @"\\.\\root\\cimv2")
    {
        try { using var search = new ManagementObjectSearcher(new ManagementScope(scope), new ObjectQuery(query)); using var rows = search.Get(); return string.Join(Environment.NewLine, rows.Cast<ManagementObject>().Select(x => string.Join(" | ", x.Properties.Cast<PropertyData>().Where(p => p.Value != null).Select(p => $"{p.Name}: {p.Value}")))); }
        catch (Exception ex) { return "Data tidak tersedia: " + ex.Message; }
    }
    private string GetSystemInfo() => $"Komputer: {Environment.MachineName}\nOS: {RuntimeInformation.OSDescription}\nArsitektur: {RuntimeInformation.OSArchitecture}\nCPU:\n{Query("SELECT Name,NumberOfCores,NumberOfLogicalProcessors FROM Win32_Processor")}\nRAM:\n{Query("SELECT TotalPhysicalMemory FROM Win32_ComputerSystem")}\nGPU:\n{Query("SELECT Name,DriverVersion FROM Win32_VideoController")}";
    private string GetBatteryInfo()
    {
        var battery = Query("SELECT Name,Status,BatteryStatus,EstimatedChargeRemaining,DesignCapacity,FullChargeCapacity FROM Win32_Battery");
        try {
            var path = Path.Combine(Path.GetTempPath(), "neuro-battery-report.html");
            using var p = Process.Start(new ProcessStartInfo("powercfg", $"/batteryreport /output \"{path}\"") { CreateNoWindow = true, UseShellExecute = false });
            p?.WaitForExit(8000);
            return battery + "\nLaporan baterai Windows: " + (File.Exists(path) ? path : "tidak berhasil dibuat") + "\nCatatan: kapasitas penuh dan desain tidak disediakan oleh semua firmware.";
        } catch { return battery; }
    }
    private string GetDiskInfo()
    {
        var disks = Query("SELECT Model,MediaType,Status,Size,PNPDeviceID FROM Win32_DiskDrive");
        var smart = Query("SELECT InstanceName,PredictFailure,Reason FROM MSStorageDriver_FailurePredictStatus", @"\\.\\root\\wmi");
        return "Perangkat disk:\n" + disks + "\nSMART (jika firmware menyediakan):\n" + smart + "\nStatus WMI tidak selalu sama dengan persentase kesehatan SSD.";
    }
    private string GetWifiInfo() => string.Join(Environment.NewLine, NetworkInterface.GetAllNetworkInterfaces().Where(n => n.NetworkInterfaceType == NetworkInterfaceType.Wireless80211).Select(n => $"{n.Name}: {n.OperationalStatus} • {n.Speed / 1_000_000} Mbps link"));
    private string GetBluetoothInfo() => Query("SELECT Name,Status,PNPDeviceID FROM Win32_PnPEntity WHERE Name LIKE '%Bluetooth%'");
    private string GetInstalledApps()
    {
        var lines = new List<string>();
        foreach (var hive in new[] { Registry.LocalMachine, Registry.CurrentUser })
        foreach (var view in new[] { RegistryView.Registry64, RegistryView.Registry32 })
        try {
            using var baseKey = RegistryKey.OpenBaseKey(hive == Registry.LocalMachine ? RegistryHive.LocalMachine : RegistryHive.CurrentUser, view);
            using var key = baseKey.OpenSubKey(@"SOFTWARE\\Microsoft\\Windows\\CurrentVersion\\Uninstall");
            if (key == null) continue;
            foreach (var sub in key.GetSubKeyNames()) using (var app = key.OpenSubKey(sub)) { var name = app?.GetValue("DisplayName")?.ToString(); if (!string.IsNullOrWhiteSpace(name)) lines.Add(name); }
        } catch { }
        return string.Join(Environment.NewLine, lines.Distinct().OrderBy(x => x));
    }
    private string GetStartupInfo()
    {
        var lines = new List<string>();
        foreach (var hive in new[] { Registry.CurrentUser, Registry.LocalMachine })
        try { using var k = hive.OpenSubKey(@"SOFTWARE\\Microsoft\\Windows\\CurrentVersion\\Run"); if (k != null) foreach (var n in k.GetValueNames()) lines.Add($"{n}: {k.GetValue(n)}"); } catch { }
        lines.Add("Folder startup pengguna: " + Environment.GetFolderPath(Environment.SpecialFolder.Startup));
        return string.Join(Environment.NewLine, lines);
    }
    private string GetDriverInfo() => Query("SELECT DeviceName,DriverVersion,Manufacturer,IsSigned FROM Win32_PnPSignedDriver");
    private string GetWindowsErrors() => Query("SELECT TimeGenerated,SourceName,EventCode,Message FROM Win32_NTLogEvent WHERE Logfile='System' AND Type='Error'");
    private string GetRamInfo() => Query("SELECT Capacity,Speed,Manufacturer,PartNumber,DeviceLocator FROM Win32_PhysicalMemory") + "\nCatatan: ini inventaris RAM, bukan tes stres memori.";
    private string GetPerformanceInfo() => $"Logical processor: {Environment.ProcessorCount}\nRAM tersedia untuk runtime: {GC.GetGCMemoryInfo().TotalAvailableMemoryBytes / 1024 / 1024} MB\nUptime: {TimeSpan.FromMilliseconds(Environment.TickCount64):d\\d hh\\:mm\\:ss}\nCPU:\n{Query("SELECT LoadPercentage FROM Win32_Processor")}";
    private string GetTemperatureInfo()
    {
        var raw = Query("SELECT CurrentTemperature,InstanceName FROM MSAcpi_ThermalZoneTemperature", @"\\.\\root\\wmi");
        if (raw.Contains("Data tidak tersedia")) return raw + "\nSensor suhu CPU/GPU sering tidak diekspos melalui ACPI.";
        return raw + "\nNilai ACPI adalah suhu zona termal, bukan selalu suhu CPU/GPU.";
    }
    private string GetInternetInfo()
    {
        try { using var ping = new Ping(); var r = ping.Send("1.1.1.1", 3000); return $"Ping 1.1.1.1: {r.Status}, {r.RoundtripTime} ms.\nIni tes latensi, bukan pengukuran bandwidth Mbps."; }
        catch (Exception ex) { return "Tes ping gagal: " + ex.Message; }
    }
    private string GetPortInfo() => Query("SELECT Name,Status,PNPDeviceID FROM Win32_PnPEntity WHERE PNPClass='USB' OR Name LIKE '%Ethernet%' OR Name LIKE '%High Definition Audio%'");
    private string GetServiceHistory() => File.Exists(reportPath) ? File.ReadAllText(reportPath) : "Belum ada pemeriksaan yang tercatat pada perangkat ini.";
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
    private string state = "Belum diperiksa", result = "Belum ada hasil";
    public string State { get => state; set { state = value; Changed(nameof(State)); } }
    public string Result { get => result; set { result = value; Changed(nameof(Result)); } }
    public event System.ComponentModel.PropertyChangedEventHandler? PropertyChanged;
    private void Changed(string n) => PropertyChanged?.Invoke(this, new(n));
    public CheckItem(string name) => Name = name;
}

public sealed class KeyboardTestWindow : Window
{
    private readonly TextBlock display = new() { FontSize = 22, TextWrapping = TextWrapping.Wrap, Margin = new Thickness(20) };
    private readonly HashSet<Key> pressed = new();
    public string ResultText { get; private set; } = "Tes keyboard ditutup.";
    public KeyboardTestWindow()
    {
        Title = "Tes Keyboard — NEURO PC CHECK"; Width = 850; Height = 520; WindowStartupLocation = WindowStartupLocation.CenterOwner; Background = new SolidColorBrush(Color.FromRgb(10,16,32)); Foreground = Brushes.White;
        var root = new StackPanel(); root.Children.Add(new TextBlock { Text = "TEKAN TOMBOL KEYBOARD", FontSize = 24, FontWeight = FontWeights.Bold, Foreground = Brushes.DeepSkyBlue, Margin = new Thickness(20,20,20,0) });
        root.Children.Add(new TextBlock { Text = "Tombol yang terdeteksi akan tercatat. Tekan Escape untuk menutup.", Margin = new Thickness(20,8,20,0) }); root.Children.Add(display);
        var close = new Button { Content = "Selesai", Width = 120, HorizontalAlignment = HorizontalAlignment.Right, Margin = new Thickness(20) }; close.Click += (_,_) => Close(); root.Children.Add(close); Content = root;
        PreviewKeyDown += OnDown; PreviewKeyUp += OnUp;
    }
    private void OnDown(object sender, KeyEventArgs e) { if (e.Key == Key.Escape) { Close(); return; } var k = e.Key == Key.System ? e.SystemKey : e.Key; pressed.Add(k); display.Text = "Tombol terdeteksi:\n" + string.Join(", ", pressed.OrderBy(x => x.ToString()).Select(x => x.ToString())); e.Handled = true; }
    private void OnUp(object sender, KeyEventArgs e) { }
}

public sealed class ScreenTestWindow : Window
{
    private readonly string[] colors = { "#FFFFFF","#000000","#FF0000","#00FF00","#0000FF","#00FFFF","#FF00FF","#FFFF00","#808080","#202020","#C0C0C0" };
    private int index;
    public string ResultText { get; private set; } = "Tes layar ditutup.";
    private readonly TextBlock label = new() { FontSize = 20, Foreground = Brushes.Gray, HorizontalAlignment = HorizontalAlignment.Center, VerticalAlignment = VerticalAlignment.Center };
    public ScreenTestWindow()
    {
        Title = "Tes Layar — NEURO PC CHECK"; WindowStyle = WindowStyle.None; WindowState = WindowState.Maximized; Background = Brushes.White; Cursor = System.Windows.Input.Cursors.None; Content = label; SetColor();
        PreviewKeyDown += OnPreviewKeyDown; MouseLeftButtonDown += (_,_) => Next();
    }
    private void SetColor() { Background = (Brush)new BrushConverter().ConvertFromString(colors[index])!; label.Text = $"{index+1}/{colors.Length} • Klik / panah kanan untuk lanjut • Escape keluar"; label.Foreground = index is 0 or 3 or 5 or 7 ? Brushes.Black : Brushes.White; }
    private void Next() { index = (index + 1) % colors.Length; SetColor(); }
    private void OnPreviewKeyDown(object sender, KeyEventArgs e) { if (e.Key == Key.Escape) Close(); else if (e.Key == Key.Right || e.Key == Key.Space) Next(); else if (e.Key == Key.Left) { index = (index - 1 + colors.Length) % colors.Length; SetColor(); } }
}
