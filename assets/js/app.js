(() => {
  "use strict";
  const $ = (s, root=document) => root.querySelector(s);
  const $$ = (s, root=document) => [...root.querySelectorAll(s)];
  const state = { lastScan: null, benchmark: null, importedAgent: null, selectedView: "overview" };
  const safe = v => (v === undefined || v === null || v === "" ? "Tidak tersedia" : String(v));
  const fmtBytes = n => { if (!Number.isFinite(n)) return "Tidak tersedia"; const u=["B","KB","MB","GB","TB"]; let i=0; while(n>=1024&&i<u.length-1){n/=1024;i++;} return n.toFixed(i?1:0)+" "+u[i]; };
  const platform = () => navigator.userAgentData?.platform || navigator.platform || "Unknown";
  const browserName = () => { const ua=navigator.userAgent; return ua.includes("Edg/")?"Microsoft Edge":ua.includes("Firefox/")?"Mozilla Firefox":ua.includes("Chrome/")?"Google Chrome":ua.includes("Safari/")?"Safari":"Browser"; };
  function showView(name) {
    const view = $("#view-"+name); if(!view) return;
    $$(".view").forEach(v=>v.classList.toggle("active",v===view));
    $$(".nav-item").forEach(b=>b.classList.toggle("active",b.dataset.view===name));
    $("#breadcrumbCurrent").textContent = name.charAt(0).toUpperCase()+name.slice(1);
    state.selectedView=name; window.scrollTo({top:0,behavior:"smooth"});
    if(name==="hardware") renderInfo();
    if(name==="report") renderReport();
    $("#sidebar").classList.remove("open");
  }
  function detectWebGL() {
    try { const c=document.createElement("canvas"); const gl=c.getContext("webgl")||c.getContext("experimental-webgl"); if(!gl)return {available:false,renderer:"Tidak tersedia"}; const ext=gl.getExtension("WEBGL_debug_renderer_info"); return {available:true,renderer:ext?gl.getParameter(ext.UNMASKED_RENDERER_WEBGL):"WebGL renderer disembunyikan browser"}; } catch { return {available:false,renderer:"Tidak tersedia"}; }
  }
  function collectInfo() {
    const conn=navigator.connection||navigator.mozConnection||navigator.webkitConnection;
    const mem=performance.memory;
    const gl=detectWebGL();
    return {
      generatedAt:new Date().toISOString(),
      source:"browser",
      device:{platform:platform(),userAgent:navigator.userAgent,language:navigator.language,online:navigator.onLine,browser:browserName(),deviceType:/Mobi|Android|iPhone|iPad/i.test(navigator.userAgent)?"Mobile browser":"Desktop-class browser"},
      cpu:{logicalProcessors:navigator.hardwareConcurrency||null},
      memory:{deviceMemoryGB:navigator.deviceMemory||null,jsHeapLimitBytes:mem?.jsHeapSizeLimit||null,jsHeapUsedBytes:mem?.usedJSHeapSize||null},
      display:{width:screen.width,height:screen.height,pixelRatio:window.devicePixelRatio||1,colorDepth:screen.colorDepth},
      storage:{quotaBytes:null,usageBytes:null},
      battery:null,
      graphics:gl,
      network:{online:navigator.onLine,effectiveType:conn?.effectiveType||null,downlinkMbps:conn?.downlink||null,rttMs:conn?.rtt||null},
      limitations:["Browser tidak memberikan akses umum ke suhu CPU, SMART SSD/HDD, kapasitas baterai aktual, detail RAM penuh, atau model GPU secara konsisten."]
    };
  }
  async function collectStorage(info) {
    if(navigator.storage?.estimate) { try { const e=await navigator.storage.estimate(); info.storage.quotaBytes=e.quota||null; info.storage.usageBytes=e.usage||null; } catch {} }
    return info;
  }
  async function collectBattery(info) {
    if(navigator.getBattery) {
      try { const b=await navigator.getBattery(); info.battery={level:Math.round(b.level*100),charging:b.charging,chargingTime:Number.isFinite(b.chargingTime)?b.chargingTime:null,dischargingTime:Number.isFinite(b.dischargingTime)?b.dischargingTime:null}; } catch {}
    }
    return info;
  }
  function setScanStatus(text,status="READY",progress=0) {
    const el=$("#scanStatus"); if(!el)return;
    el.querySelector("span:last-of-type").textContent=text;
    el.querySelector("b").textContent=status;
    $("#scanProgress").style.width=progress+"%";
  }
  async function runScan() {
    const buttons=[$("#startScan"),$("#quickScan"),$("#diagScan")].filter(Boolean);
    buttons.forEach(b=>b.disabled=true);
    setScanStatus("Collecting browser diagnostics…","SCANNING",20);
    await new Promise(r=>setTimeout(r,180));
    let info=collectInfo(); await collectStorage(info); await collectBattery(info);
    setScanStatus("Analyzing available information…","ANALYZING",75);
    await new Promise(r=>setTimeout(r,220));
    state.lastScan=info;
    saveState();
    updateSnapshot(info); renderDiagnostics(info); renderReport();
    setScanStatus("Pemeriksaan selesai","COMPLETE",100);
    $("#deviceGreeting").textContent="Pemeriksaan browser selesai";
    buttons.forEach(b=>b.disabled=false);
    if(state.selectedView==="overview") {}
    return info;
  }
  function updateSnapshot(info) {
    $("#platformValue").textContent=safe(info.device.platform);
    $("#platformSub").textContent=info.device.browser;
    $("#cpuValue").textContent=info.cpu.logicalProcessors?info.cpu.logicalProcessors+" threads":"—";
    $("#memoryValue").textContent=info.memory.deviceMemoryGB?info.memory.deviceMemoryGB+" GB*":"—";
    $("#screenValue").textContent=info.display.width+" × "+info.display.height;
    $("#cpuStatus").textContent=info.cpu.logicalProcessors?info.cpu.logicalProcessors+" logical processors":"Tidak tersedia";
    $("#ramStatus").textContent=info.memory.deviceMemoryGB?info.memory.deviceMemoryGB+" GB (estimasi)":"Tidak tersedia";
    $("#storageStatus").textContent=info.storage.quotaBytes?fmtBytes(info.storage.usageBytes)+" browser storage":"Tidak mengukur disk fisik";
    $("#gpuStatus").textContent=info.graphics.renderer;
    $("#networkStatus").textContent=info.network.online?"Online"+(info.network.effectiveType?" · "+info.network.effectiveType:""):"Offline";
    if(info.battery){$("#batteryStatus").textContent=info.battery.level+"% · "+(info.battery.charging?"Charging":"Not charging");$("#batteryPill").textContent="AVAILABLE";$("#batteryPill").className="status-pill neutral";}
    else{$("#batteryStatus").textContent="Battery API tidak didukung";$("#batteryPill").textContent="N/A";}
  }
  function renderInfo() {
    const d=state.lastScan||collectInfo();
    const rows=[["Platform",d.device.platform],["Browser",d.device.browser],["Device hint",d.device.deviceType],["Logical processors",d.cpu.logicalProcessors],["Device memory estimate",d.memory.deviceMemoryGB?d.memory.deviceMemoryGB+" GB":"Not exposed"],["JavaScript heap limit",fmtBytes(d.memory.jsHeapLimitBytes)],["Screen resolution",d.display.width+" × "+d.display.height],["Pixel ratio",d.display.pixelRatio],["Color depth",d.display.colorDepth+" bit"],["WebGL",d.graphics.available?"Available":"Not available"],["Graphics renderer",d.graphics.renderer],["Network online",d.network.online?"Yes":"No"],["Connection type",d.network.effectiveType],["Browser storage quota",fmtBytes(d.storage.quotaBytes)],["Battery",d.battery?d.battery.level+"%":"Not exposed"]];
    $("#infoTable").innerHTML=rows.map(([k,v])=>'<div class="info-row"><span>'+escapeHtml(k)+'</span><b>'+escapeHtml(safe(v))+'</b></div>').join("");
  }
  function renderDiagnostics(info) {
    const checks=[
      ["CPU information",info.cpu.logicalProcessors?info.cpu.logicalProcessors+" logical processors terdeteksi. Model CPU dan clock speed tidak dibuka secara umum oleh browser.":"Browser tidak menyediakan informasi CPU yang cukup.","INFO"],
      ["Memory information",info.memory.deviceMemoryGB?"Perkiraan device memory browser: "+info.memory.deviceMemoryGB+" GB. Ini bukan pembacaan kapasitas RAM fisik yang presisi.":"Browser menyembunyikan estimasi device memory.","LIMITED"],
      ["Storage",info.storage.quotaBytes?"Kuota penyimpanan browser "+fmtBytes(info.storage.quotaBytes)+". Ini bukan kapasitas atau kesehatan SSD/HDD.":"Storage estimate API tidak tersedia.","LIMITED"],
      ["Graphics",info.graphics.available?"WebGL tersedia. Renderer: "+info.graphics.renderer:"WebGL tidak tersedia atau diblokir.","INFO"],
      ["Battery",info.battery?"Level baterai "+info.battery.level+"%, "+(info.battery.charging?"sedang mengisi":"tidak sedang mengisi")+". Health/capacity tidak dapat disimpulkan dari level ini.":"Battery API tidak didukung browser ini.","LIMITED"],
      ["Network",info.network.online?"Browser melaporkan koneksi online"+(info.network.effectiveType?" ("+info.network.effectiveType+")":"")+".":"Browser melaporkan offline.","INFO"]
    ];
    $("#diagnosticResults").innerHTML=checks.map(([name,desc,tag])=>'<article class="result-card"><header><h3>'+escapeHtml(name)+'</h3><span class="result-tag">'+tag+'</span></header><p>'+escapeHtml(desc)+'</p></article>').join("");
  }
  function escapeHtml(s){return String(s).replace(/[&<>"']/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));}
  async function benchmark() {
    const btn=$("#runBenchmark");btn.disabled=true;$("#benchmarkStatus").textContent="Benchmark berjalan…";$("#benchmarkProgress").style.width="12%";$("#benchmarkScore").textContent="…";
    const start=performance.now();let count=0;const duration=1200;
    await new Promise(resolve=>{
      function chunk(){const end=performance.now()+35;while(performance.now()<end){let x=(count%997)+1;for(let j=1;j<30;j++)x=Math.sqrt(x*j+Math.sin(x));count+=30;}const elapsed=performance.now()-start;$("#benchmarkProgress").style.width=Math.min(95,12+elapsed/duration*83)+"%";if(elapsed<duration)requestAnimationFrame(chunk);else resolve();}
      requestAnimationFrame(chunk);
    });
    const ms=performance.now()-start;const score=Math.round(count/(ms/1000)/1000);
    state.benchmark={score,durationMs:Math.round(ms),operations:count,generatedAt:new Date().toISOString()};
    saveState();
    $("#benchmarkScore").textContent=score.toLocaleString("id-ID");$("#benchmarkStatus").textContent="Selesai";$("#benchmarkTime").textContent=(ms/1000).toFixed(2)+" detik";$("#benchmarkProgress").style.width="100%";btn.disabled=false;
    if(state.lastScan)renderReport();
  }
  function reportObject(){return {product:"NEURO PC CHECK",version:"1.0.0",generatedAt:new Date().toISOString(),browserDiagnostics:state.lastScan,benchmark:state.benchmark,agentReport:state.importedAgent,notice:"Hasil browser adalah informasi terbatas, bukan sertifikasi kesehatan hardware."};}
  function renderReport(){
    const has=state.lastScan||state.importedAgent||state.benchmark;
    if(!has){$("#reportContent").innerHTML='<div class="empty-state"><i data-lucide="file-search"></i><h3>Belum ada laporan</h3><p>Jalankan diagnosis atau impor laporan Agent.</p></div>';if(window.lucide)lucide.createIcons();return;}
    const info=state.lastScan;
    const parts=[];
    if(info){parts.push(["Platform",info.device.platform],["Browser",info.device.browser],["CPU threads",info.cpu.logicalProcessors],["Memory estimate",info.memory.deviceMemoryGB?info.memory.deviceMemoryGB+" GB":"Tidak tersedia"],["Graphics",info.graphics.renderer],["Battery",info.battery?info.battery.level+"%":"Tidak tersedia"]);}
    if(state.benchmark)parts.push(["Browser benchmark",state.benchmark.score+" relative points"]);
    if(state.importedAgent){
      const agent=state.importedAgent, hw=agent.hardware||{};
      const one=v=>Array.isArray(v)?(v[0]||{}):(v||{});
      const many=v=>Array.isArray(v)?v:(v?[v]:[]);
      const computer=one(hw.computer), os=one(hw.os), cpu=one(hw.cpu);
      parts.push(["Agent computer",computer.Name||agent.system?.computer_name||"Windows device"]);
      if(computer.Manufacturer||computer.Model)parts.push(["Manufacturer / model",[computer.Manufacturer,computer.Model].filter(Boolean).join(" ")]);
      if(os.Caption)parts.push(["Windows",os.Caption+" · "+safe(os.OSArchitecture)]);
      const board=one(hw.motherboard), bios=one(hw.bios);
      if(board.Manufacturer||board.Product)parts.push(["Motherboard",[board.Manufacturer,board.Product,board.Version].filter(Boolean).join(" · ")]);
      if(bios.Manufacturer||bios.SMBIOSBIOSVersion)parts.push(["BIOS",[bios.Manufacturer,bios.SMBIOSBIOSVersion].filter(Boolean).join(" · ")]);
      if(cpu.Name)parts.push(["Processor",cpu.Name]);
      if(cpu.NumberOfCores)parts.push(["CPU cores",cpu.NumberOfCores+" cores · "+safe(cpu.NumberOfLogicalProcessors)+" threads"]);
      const modules=many(hw.memory_modules);
      if(modules.length){
        const total=modules.reduce((sum,m)=>sum+(Number(m.Capacity)||0),0);
        parts.push(["Physical RAM",fmtBytes(total)+(modules.length>1?" · "+modules.length+" modules":"")]);
        const speeds=[...new Set(modules.map(m=>m.Speed).filter(Boolean))];
        if(speeds.length)parts.push(["RAM speed",speeds.join(" / ")+" MHz"]);
      }
      const disks=many(hw.physical_disks);
      disks.forEach((d,i)=>parts.push(["Disk "+(i+1),[d.FriendlyName,d.MediaType,d.Size?fmtBytes(Number(d.Size)):"",d.HealthStatus].filter(Boolean).join(" · ")||"Informasi terbatas"]));
      const reliability=many(hw.disk_reliability);
      reliability.forEach((d,i)=>{
        const diskName=d.disk?.FriendlyName||d.disk?.Model||"Disk "+(i+1);
        const metrics=[];
        if(d.Temperature!==undefined&&d.Temperature!==null)metrics.push("Temperature "+d.Temperature+"°C");
        if(d.Wear!==undefined&&d.Wear!==null)metrics.push("Wear "+d.Wear+"%");
        if(d.PowerOnHours!==undefined&&d.PowerOnHours!==null)metrics.push("Power-on "+d.PowerOnHours+" hours");
        if(d.ReadErrorsTotal!==undefined&&d.ReadErrorsTotal!==null)metrics.push("Read errors "+d.ReadErrorsTotal);
        if(d.WriteErrorsTotal!==undefined&&d.WriteErrorsTotal!==null)metrics.push("Write errors "+d.WriteErrorsTotal);
        parts.push(["Reliability · "+diskName,metrics.length?metrics.join(" · "):"Counter tidak tersedia"]);
      });
      const volumes=many(hw.volumes);
      volumes.forEach((v,i)=>{
        const size=Number(v.Size), free=Number(v.SizeRemaining);
        const used=size>0?Math.max(0,Math.min(100,(size-free)/size*100)):null;
        parts.push(["Volume "+safe(v.DriveLetter),[v.FileSystemLabel,v.FileSystem,Number.isFinite(size)&&size>0?fmtBytes(size):"",Number.isFinite(free)&&free>=0?"Free "+fmtBytes(free):"",used!==null?"Used "+used.toFixed(1)+"%":""].filter(Boolean).join(" · ")||"Informasi terbatas"]);
      });
      const graphics=many(hw.graphics);
      graphics.forEach((g,i)=>parts.push(["GPU "+(i+1),[g.Name,g.DriverVersion].filter(Boolean).join(" · ")||"Informasi terbatas"]));
      const battery=one(hw.battery), batteryStatic=one(hw.battery_static), batteryFull=one(hw.battery_full_charge);
      if(battery.EstimatedChargeRemaining!==undefined)parts.push(["Battery level",battery.EstimatedChargeRemaining+"%"]);
      if(Number(batteryStatic.DesignedCapacity)>0&&Number(batteryFull.FullChargedCapacity)>0){
        const ratio=Number(batteryFull.FullChargedCapacity)/Number(batteryStatic.DesignedCapacity)*100;
        parts.push(["Battery full-charge / design",Number(batteryFull.FullChargedCapacity)+" / "+Number(batteryStatic.DesignedCapacity)+" mWh"]);
        parts.push(["Battery capacity ratio",ratio.toFixed(1)+"% (estimasi berdasarkan data firmware; bukan diagnosis final)"]);
        parts.push(["Battery interpretation","Perbandingan kapasitas full-charge terhadap design capacity. Nilai dipengaruhi firmware, kalibrasi, dan kondisi baterai; bukan hasil uji runtime."]);
      }
      const thermal=many(hw.thermal_zones);
      thermal.forEach((t,i)=>parts.push(["ACPI thermal zone "+(i+1),t.celsius!==undefined?t.celsius+"°C":"Tidak tersedia"]));
      const adapters=many(hw.network_adapters);
      parts.push(["Network adapters",adapters.length?adapters.map(a=>[a.Name,a.Status,a.LinkSpeed].filter(Boolean).join(" · ")).join(" | "):"Data adapter tidak tersedia"]);
      const bt=many(hw.bluetooth_devices);
      parts.push(["Bluetooth devices",bt.length?bt.slice(0,10).map(d=>[d.FriendlyName,d.Status].filter(Boolean).join(" · ")).join(" | "):"Tidak ada data perangkat Bluetooth"]);
      const problems=many(hw.problem_devices);
      parts.push(["Problem devices",problems.length?problems.length+" perangkat perlu ditinjau":"Tidak ada perangkat bermasalah yang dilaporkan oleh PnP"]);
      problems.slice(0,8).forEach((d,i)=>parts.push(["Device issue "+(i+1),[d.Class,d.FriendlyName,d.Status,d.Problem].filter(Boolean).join(" · ")]));
      const startup=many(hw.startup_items);
      parts.push(["Startup entries",startup.length+" item terdeteksi"]);
      startup.slice(0,10).forEach((d,i)=>parts.push(["Startup "+(i+1),[d.Name,d.Location,d.Command].filter(Boolean).join(" · ")]));
      const apps=many(hw.installed_apps);
      parts.push(["Installed applications",apps.length+" aplikasi terdeteksi"]);
      apps.slice(0,15).forEach((a,i)=>parts.push(["Application "+(i+1),[a.DisplayName,a.DisplayVersion,a.Publisher].filter(Boolean).join(" · ")]));
      const errors=many(hw.recent_system_errors);
      parts.push(["Recent Windows system errors",errors.length+" event level Error/Critical dalam 7 hari (jika log dapat diakses)"]);
      errors.slice(0,8).forEach((e,i)=>parts.push(["System event "+(i+1),[e.TimeCreated,e.ProviderName,e.Id,e.Message].filter(Boolean).join(" · ").slice(0,350)]));
      if(hw.wifi_interface_report)parts.push(["Wi-Fi interface report",typeof hw.wifi_interface_report==="string"?hw.wifi_interface_report.slice(0,1200):JSON.stringify(hw.wifi_interface_report).slice(0,1200)]);
    }
    $("#reportContent").innerHTML='<div class="panel-heading"><div><span class="panel-kicker">LATEST RESULTS</span><h2>Diagnostic summary</h2></div><span class="status-pill neutral">LOCAL REPORT</span></div><div class="info-table">'+parts.map(([k,v])=>'<div class="info-row"><span>'+escapeHtml(k)+'</span><b>'+escapeHtml(safe(v))+'</b></div>').join("")+'</div><div class="disclaimer"><i data-lucide="info"></i><span>Skor kelayakan final belum diberikan karena data kesehatan hardware penting seperti SMART dan temperatur belum tersedia atau belum divalidasi.</span></div>';
    if(window.lucide)lucide.createIcons();
  }
  function download(name,text,type="application/json"){const a=document.createElement("a");const url=URL.createObjectURL(new Blob([text],{type}));a.href=url;a.download=name;a.click();setTimeout(()=>URL.revokeObjectURL(url),1000);}
  async function importAgent(file){
    const status=$("#importStatus");
    try{
      if(!file)throw new Error("Pilih file laporan terlebih dahulu.");
      if(file.size>5*1024*1024)throw new Error("Ukuran laporan melebihi batas 5 MB.");
      const data=JSON.parse(await file.text());
      if(!data||typeof data!=="object"||Array.isArray(data)||data.schema!=="neuro-pc-check-report/v1")throw new Error("Format atau versi laporan tidak dikenali.");
      if(!data.system||typeof data.system!=="object"||!data.hardware||typeof data.hardware!=="object")throw new Error("Struktur laporan tidak lengkap.");
      state.importedAgent=data;saveState();
      status.textContent="Laporan berhasil dimuat secara lokal. Periksa kembali data sebelum membagikannya.";
      status.style.color="#6ee7b7";renderReport();showView("report");
    }catch(e){status.textContent="Gagal mengimpor: "+e.message;status.style.color="#fb7185";}
  }
  const STORAGE_KEY="neuro-pc-check:v1";
  function saveState(){
    try{localStorage.setItem(STORAGE_KEY,JSON.stringify({lastScan:state.lastScan,benchmark:state.benchmark,importedAgent:state.importedAgent}));}
    catch(e){console.warn("NEURO PC CHECK: local save unavailable",e);}
  }
  function restoreState(){
    try{
      const saved=JSON.parse(localStorage.getItem(STORAGE_KEY)||"null");
      if(saved&&typeof saved==="object"){
        state.lastScan=saved.lastScan||null;
        state.benchmark=saved.benchmark||null;
        state.importedAgent=saved.importedAgent||null;
      }
    }catch(e){console.warn("NEURO PC CHECK: saved report could not be read",e);}
  }
  function init(){
    $("#todayLabel").textContent=new Date().toLocaleDateString("id-ID",{day:"2-digit",month:"short",year:"numeric"}).toUpperCase();
    restoreState();
    const first=collectInfo();
    if(state.lastScan){
      updateSnapshot(state.lastScan);
      renderDiagnostics(state.lastScan);
      $("#deviceGreeting").textContent="Data pemeriksaan sebelumnya dipulihkan";
    }else{
      updateSnapshot(first);
    }
    renderInfo();
    renderReport();
    $$("[data-view]").forEach(b=>b.addEventListener("click",()=>showView(b.dataset.view)));
    $("#startScan").addEventListener("click",runScan);$("#quickScan").addEventListener("click",runScan);$("#diagScan").addEventListener("click",async()=>{await runScan();showView("diagnostics");});
    $("#refreshInfo").addEventListener("click",async()=>{let i=collectInfo();await collectStorage(i);await collectBattery(i);state.lastScan=i;saveState();updateSnapshot(i);renderInfo();});
    $("#runBenchmark").addEventListener("click",benchmark);
    $("#exportJson").addEventListener("click",()=>download("neuro-pc-check-report.json",JSON.stringify(reportObject(),null,2)));
    $("#printReport").addEventListener("click",()=>{renderReport();showView("report");window.print();});
    $("#agentFile").addEventListener("change",e=>{if(e.target.files?.[0])importAgent(e.target.files[0]);});
    $("#menuToggle").addEventListener("click",()=>$("#sidebar").classList.toggle("open"));
    $("#themeHint").addEventListener("click",()=>{alert("NEURO PC CHECK menggunakan tema Cyber Dark.");});
    if(window.lucide)lucide.createIcons();
  }
  document.addEventListener("DOMContentLoaded",init);
})();