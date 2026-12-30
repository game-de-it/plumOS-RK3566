using Windows.Devices.Bluetooth.Advertisement;
using Windows.Storage.Streams;

namespace PlumOS.Muse;

// Runs only on explicit request, independently of the SDK and the handheld.
// The marker is public and constant. No account or machine information is added.
internal static class SignalTest
{
    internal static async Task<string> Run(Action<string> progress, CancellationToken ct)
    {
        await Radio.Check();
        ct.ThrowIfCancellationRequested();
        string beacon;
        try {
            var publisher = new BluetoothLEAdvertisementPublisher();
            using var writer = new DataWriter();
            writer.WriteBytes("plumOS-test"u8.ToArray());
            publisher.Advertisement.ManufacturerData.Add(
                new BluetoothLEManufacturerData(0xffff,writer.DetachBuffer()));
            try {
                publisher.Start();
                for (int i=0; i<12; i++)
                {
                    progress(Strings.Get("beacon", publisher.Status, 12-i));
                    await Task.Delay(1000,ct);
                }
                beacon = publisher.Status.ToString();
            }
            finally { publisher.Stop(); }
        }
        catch (Exception ex) when (ex is not OperationCanceledException) {
            beacon = $"0x{ex.HResult:X8}";
        }
        await Task.Delay(1500,ct);
        string? failure=null;
        string gatt;
        using var radio = new Radio(_=>{},progress,s=>failure=s);
        progress(Strings.Get("startingTest"));
        try {
            await radio.Start(ct);
            for(int i=0; i<30 && failure==null; ++i)
            {
                progress(Strings.Get("testService", radio.StatusText, 30-i));
                await Task.Delay(1000,ct);
            }
            gatt = failure ?? radio.StatusText;
        }
        catch (SetupError ex) { gatt = ex.Message; }
        catch (Exception ex) when (ex is not OperationCanceledException) { gatt = $"0x{ex.HResult:X8}"; }
        return Strings.Get("results", beacon, gatt);
    }
}
