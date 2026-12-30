using System.ComponentModel;
using System.Diagnostics;
using System.Runtime.InteropServices;
using System.Security.Principal;
using System.Text;
using Microsoft.Win32;
using Windows.Devices.Bluetooth;
using Windows.Devices.Enumeration;

namespace PlumOS.Muse;

// Only the short-lived child may write the adapter's name. Its command line
// contains no registry path, device ID, name, SDK token or pairing data.
internal sealed class BluetoothName : IDisposable
{
    internal const string Target = "MG-WIN";
    private readonly string id = Guid.NewGuid().ToString("N");
    private readonly EventWaitHandle ready, release;
    private Process? child;
    internal bool Started => child != null;
    internal static bool Pending => NameWorker.Pending;

    internal BluetoothName()
    {
        ready = new(false, EventResetMode.ManualReset, Ready(id));
        release = new(false, EventResetMode.ManualReset, Release(id));
    }

    internal static string Ready(string id) => @"Local\plumOS-Muse-Ready-" + id;
    internal static string Release(string id) => @"Local\plumOS-Muse-End-" + id;

    private static Process Launch(string args)
    {
        var start = new ProcessStartInfo(Environment.ProcessPath!) {
            UseShellExecute = true, Verb = "runas", WorkingDirectory = Environment.SystemDirectory,
            Arguments = args
        };
        try { return Process.Start(start) ?? throw new SetupError(Strings.Get("renameError")); }
        catch (Win32Exception ex) when (ex.NativeErrorCode == 1223) {
            throw new SetupError(Strings.Get("denied"));
        }
    }

    internal static async Task<bool> Recover()
    {
        using var p = Launch("--restore-bluetooth");
        await p.WaitForExitAsync();
        return p.ExitCode == 0 && !Pending;
    }

    internal async Task Begin(CancellationToken ct)
    {
        ct.ThrowIfCancellationRequested();
        if (Started) throw new InvalidOperationException();
        child = Launch($"--temporary-bluetooth {Environment.ProcessId} {id}");
        long start = Environment.TickCount64;
        while (!ready.WaitOne(0))
        {
            if (child.HasExited) throw new SetupError(child.ExitCode switch {
                2 => Strings.Get("adapter"),
                3 => Strings.Get("busy"),
                _ => Strings.Get("nameError", child.ExitCode)
            });
            if (Environment.TickCount64-start > 60000)
                throw new SetupError(Strings.Get("restartTimeout"));
            await Task.Delay(100,ct);
        }
        ct.ThrowIfCancellationRequested();
        if (child.HasExited) throw new SetupError(Strings.Get("renameEnded"));
    }

    internal async Task<bool> Finish()
    {
        if (child == null) return true;
        release.Set();
        using var timeout = new CancellationTokenSource(TimeSpan.FromSeconds(75));
        try {
            await child.WaitForExitAsync(timeout.Token);
            return child.ExitCode != NameWorker.RestoreFailed && !Pending;
        }
        catch (Exception) { return false; }
    }

    public void Dispose()
    {
        release.Set();
        child?.Dispose();
        ready.Dispose();
        release.Dispose();
    }
}

internal static class NameWorker
{
    private const string Journal = @"SOFTWARE\plumOS\MuseSetup";
    private const string PendingValue = "PendingBluetoothNameV1";
    private const string LocalName = "Local Name";
    private static readonly byte[] Temporary = Encoding.UTF8.GetBytes(BluetoothName.Target+"\0");
    internal const int RestoreFailed = 5;
    private sealed record Original(string Instance, ulong Address, string Name, byte[]? Value);
    internal static bool Pending {
        get {
            using var k = Registry.LocalMachine.OpenSubKey(Journal);
            return k?.GetValue(PendingValue) != null;
        }
    }

    // The live adapter is selected locally by Windows. Never derive a path
    // from an untrusted argument or select the first device under Enum.
    private static async Task<(string Instance, ulong Address)> Current()
    {
        var adapter = await BluetoothAdapter.GetDefaultAsync();
        if (adapter == null || !adapter.IsPeripheralRoleSupported) throw new IOException();
        const string prop = "System.Devices.DeviceInstanceId";
        var device = await DeviceInformation.CreateFromIdAsync(adapter.DeviceId, [prop]);
        if (device?.Properties[prop] is not string instance || adapter.BluetoothAddress==0)
            throw new IOException();
        return (instance,adapter.BluetoothAddress);
    }

    private static RegistryKey Parameters(string instance)
    {
        var parts=instance.Split('\\');
        if (parts.Length!=3 || parts.Any(s=>s.Length==0 || s=="." || s==".." ||
            s.Any(c=>char.IsControl(c) || c=='/' || c=='"'))) throw new IOException();
        using var device=Registry.LocalMachine.OpenSubKey(@"SYSTEM\CurrentControlSet\Enum\"+instance);
        if (!string.Equals(device?.GetValue("ClassGUID") as string,
            "{e0cbf06c-cd8b-4647-bb8a-263b43f0f974}",StringComparison.OrdinalIgnoreCase))
            throw new IOException();
        return device!.OpenSubKey("Device Parameters",true) ?? throw new IOException();
    }

    private static byte[]? Value(RegistryKey key) => key.GetValue(LocalName) switch {
        null => null,
        byte[] data when data.Length<=1024 => data,
        _ => throw new IOException()
    };

    private static void Save(Original backup)
    {
        using var k=Registry.LocalMachine.CreateSubKey(Journal);
        using var data=new MemoryStream();
        using var w=new BinaryWriter(data);
        w.Write(backup.Instance);
        w.Write(backup.Address);
        w.Write(backup.Name);
        w.Write(backup.Value?.Length ?? -1);
        if (backup.Value!=null) w.Write(backup.Value);
        w.Flush();
        k.SetValue(PendingValue,data.ToArray(),RegistryValueKind.Binary);
        k.Flush();
    }

    private static Original Read(byte[] bytes)
    {
        using var r=new BinaryReader(new MemoryStream(bytes));
        string instance=r.ReadString();
        ulong address=r.ReadUInt64();
        string name=r.ReadString();
        int size=r.ReadInt32();
        if (size is < -1 or > 1024) throw new IOException();
        byte[]? value=size<0 ? null : r.ReadBytes(size);
        if ((value?.Length ?? -1)!=size || r.BaseStream.Position!=bytes.Length) throw new IOException();
        return new(instance,address,name,value);
    }

    private static bool Restart(Original device,string expected)
    {
        using var p=Process.Start(new ProcessStartInfo(Path.Combine(Environment.SystemDirectory,"pnputil.exe")) {
            UseShellExecute=false, CreateNoWindow=true, ArgumentList={"/restart-device",device.Instance}
        });
        if (p==null || !p.WaitForExit(20000) || p.ExitCode!=0) return false;
        for (int i=0; i<60; i++)
        {
            Thread.Sleep(250);
            if (LiveName(device.Address)==expected) return true;
        }
        return false;
    }

    private static bool Restore()
    {
        using var k=Registry.LocalMachine.OpenSubKey(Journal,true);
        if (k?.GetValue(PendingValue) is not byte[] bytes) return !Pending;
        var backup=Read(bytes);
        using (var key=Parameters(backup.Instance))
        {
            var current=Value(key);
            if (current!=null && current.SequenceEqual(Temporary))
            {
                if (backup.Value==null) key.DeleteValue(LocalName);
                else key.SetValue(LocalName,backup.Value,RegistryValueKind.Binary);
                key.Flush();
                current=Value(key);
            }
            // Never overwrite an intervening manual change.
            if (current==null ? backup.Value!=null :
                backup.Value==null || !current.SequenceEqual(backup.Value)) return false;
        }
        if (LiveName(backup.Address)!=backup.Name && !Restart(backup,backup.Name)) return false;
        k.DeleteValue(PendingValue);
        k.Flush();
        return true;
    }

    internal static int Run(string[] args)
    {
        try {
            using var self=WindowsIdentity.GetCurrent();
            if (!new WindowsPrincipal(self).IsInRole(WindowsBuiltInRole.Administrator)) return 1;
            using var guard=new Mutex(false,@"Global\plumOS-Muse-Bluetooth-v1");
            try { if (!guard.WaitOne(0)) return 3; } catch (AbandonedMutexException) {}
            try {
                if (!Restore()) return RestoreFailed;
                if (args is ["--restore-bluetooth"]) return 0;
                if (args is not ["--temporary-bluetooth",var pidText,var nonce] ||
                    !int.TryParse(pidText,out int pid) || !Guid.TryParseExact(nonce,"N",out _)) return 1;
                using var parent=Process.GetProcessById(pid);
                using var ready=EventWaitHandle.OpenExisting(BluetoothName.Ready(nonce));
                using var release=EventWaitHandle.OpenExisting(BluetoothName.Release(nonce));
                if (parent.HasExited || release.WaitOne(0)) return 0;
                var device=Current().WaitAsync(TimeSpan.FromSeconds(10)).GetAwaiter().GetResult();
                string? name=LiveName(device.Address);
                if (name==null) return 2;
                int result=0;
                try {
                    if (name!=BluetoothName.Target)
                    {
                        Original backup;
                        using (var key=Parameters(device.Instance))
                        {
                            var raw=Value(key);
                            if (raw!=null && raw.SequenceEqual(Temporary)) return 2;
                            if (parent.HasExited || release.WaitOne(0)) return 0;
                            backup=new Original(device.Instance,device.Address,name,raw);
                            Save(backup);
                            key.SetValue(LocalName,Temporary,RegistryValueKind.Binary);
                            key.Flush();
                        }
                        if (!Restart(backup,BluetoothName.Target))
                            throw new IOException();
                    }
                    if (!parent.HasExited && !release.WaitOne(0))
                    {
                        ready.Set();
                        // Also restore on a killed GUI or a hung registration.
                        long until=Environment.TickCount64+(long)TimeSpan.FromMinutes(18).TotalMilliseconds;
                        while (!parent.HasExited && Environment.TickCount64<until && !release.WaitOne(250)) {}
                    }
                }
                catch (Exception) { result=4; }
                finally { if (!Restore()) result=RestoreFailed; }
                return result;
            }
            finally { guard.ReleaseMutex(); }
        }
        catch (Exception) { return 6; }
    }

    [StructLayout(LayoutKind.Sequential,CharSet=CharSet.Unicode)]
    private struct RadioInfo {
        public int Size;
        public ulong Address;
        [MarshalAs(UnmanagedType.ByValTStr, SizeConst=248)] public string Name;
        public uint Class;
        public ushort Lmp,Manufacturer;
    }
    [DllImport("BluetoothApis.dll")] private static extern IntPtr BluetoothFindFirstRadio(ref int size,out IntPtr radio);
    [DllImport("BluetoothApis.dll")] private static extern bool BluetoothFindNextRadio(IntPtr find,out IntPtr radio);
    [DllImport("BluetoothApis.dll")] private static extern bool BluetoothFindRadioClose(IntPtr find);
    [DllImport("BluetoothApis.dll")] private static extern int BluetoothGetRadioInfo(IntPtr radio,ref RadioInfo info);
    [DllImport("kernel32.dll")] private static extern bool CloseHandle(IntPtr handle);

    private static string? LiveName(ulong address)
    {
        int size=sizeof(int);
        var finder=BluetoothFindFirstRadio(ref size,out var radio);
        if (finder==IntPtr.Zero) return null;
        try {
            do {
                try {
                    RadioInfo info=new(){Size=Marshal.SizeOf<RadioInfo>()};
                    if (BluetoothGetRadioInfo(radio,ref info)==0 && info.Address==address) return info.Name;
                }
                finally { CloseHandle(radio); }
            } while (BluetoothFindNextRadio(finder,out radio));
            return null;
        }
        finally { BluetoothFindRadioClose(finder); }
    }
}
