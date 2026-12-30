using Windows.Devices.Bluetooth;
using Ad = Windows.Devices.Bluetooth.GenericAttributeProfile.GattServiceProviderAdvertisementStatus;
using Windows.Devices.Bluetooth.GenericAttributeProfile;
using Windows.Devices.Radios;
using Windows.Storage.Streams;

namespace PlumOS.Muse;

// The phone talks to this GATT peripheral. Only the handheld runs the Muse SDK.
// Keep all mutable state on the forms thread, including subscription changes.
internal sealed class Radio(Action<string> send, Action<string> note, Action<string> error) : IRadio
{
    private readonly SynchronizationContext ui = SynchronizationContext.Current!;
    internal string StatusText => provider?.AdvertisementStatus.ToString() ?? Strings.Get("inactive");
    private bool advertised;
    private BluetoothError lastError;
    private readonly SemaphoreSlim writes = new(1, 1);
    private GattServiceProvider? provider;
    private GattLocalCharacteristic? rx, tx;
    private GattSubscribedClient? client;
    private string? owner;
    private byte[] last = [];
    private bool disposed;
    // Windows can dispatch a subscription as soon as advertising starts.
    // The worker needs "ready" first, and must be listening before any RX.
    private readonly Queue<string> pending = new();
    private bool listening;

    public void Listen()
    {
        listening = true;
        while (pending.TryDequeue(out string? message)) send(message);
    }

    private void Forward(string message)
    {
        if (disposed) return;
        if (listening) send(message);
        else if (pending.Count < 32) pending.Enqueue(message);
        else throw new IOException();
    }
    private TaskCompletionSource<GattSubscribedClient> subscriber = NewSubscriber();
    private static TaskCompletionSource<GattSubscribedClient> NewSubscriber() =>
        new(TaskCreationOptions.RunContinuationsAsynchronously);

    internal static async Task Check()
    {
        var adapter = await BluetoothAdapter.GetDefaultAsync();
        if (adapter == null || !adapter.IsLowEnergySupported || !adapter.IsPeripheralRoleSupported)
            throw new SetupError(Strings.Get("peripheral"));
        var radio = await adapter.GetRadioAsync();
        if (radio != null && radio.State is RadioState.Off or RadioState.Disabled)
            throw new SetupError(Strings.Get("enable"));
    }

    public async Task Start(CancellationToken ct)
    {
        var created = await GattServiceProvider.CreateAsync(new Guid("7fdd3d1c-38ea-46cf-8b46-314ecf5f240c"));
        ct.ThrowIfCancellationRequested();
        if (created.Error != BluetoothError.Success || created.ServiceProvider == null)
            throw new SetupError(Strings.Get("serviceBusy"));
        provider = created.ServiceProvider;
        var receiver = await provider.Service.CreateCharacteristicAsync(
            new Guid("4d593029-28a2-4a6e-a1f0-3c2d5e8f9b01"),
            new GattLocalCharacteristicParameters {
                CharacteristicProperties = GattCharacteristicProperties.Write | GattCharacteristicProperties.WriteWithoutResponse,
                WriteProtectionLevel = GattProtectionLevel.Plain
            });
        var sender = await provider.Service.CreateCharacteristicAsync(
            new Guid("d75dc4ca-7b2b-4e9c-8f0a-1d2e3f4a5b6c"),
            new GattLocalCharacteristicParameters {
                CharacteristicProperties = GattCharacteristicProperties.Read | GattCharacteristicProperties.Notify,
                ReadProtectionLevel = GattProtectionLevel.Plain
            });
        ct.ThrowIfCancellationRequested();
        if (receiver.Error != BluetoothError.Success || sender.Error != BluetoothError.Success)
            throw new SetupError(Strings.Get("adapterError"));
        rx = receiver.Characteristic;
        tx = sender.Characteristic;
        rx.WriteRequested += Write;
        tx.ReadRequested += Read;
        tx.SubscribedClientsChanged += Changed;
        provider.AdvertisementStatusChanged += Status;
        provider.StartAdvertising(new GattServiceProviderAdvertisingParameters {
            IsConnectable = true, IsDiscoverable = true
        });
        if (!await Advertisement.Wait(Active, ct))
            throw new SetupError(Reason(provider.AdvertisementStatus));
        lastError = BluetoothError.Success;
        advertised = true;
        if (provider.AdvertisementStatus == Ad.StartedWithoutAllAdvertisementData)
            note(Strings.Get("incomplete"));
    }

    private bool Active() => !disposed && provider?.AdvertisementStatus is
        Ad.Started or Ad.StartedWithoutAllAdvertisementData;

    private string Reason(Ad current)
    {
        string help = lastError switch {
            BluetoothError.ResourceInUse => Strings.Get("otherApps"),
            BluetoothError.RadioNotAvailable => Strings.Get("bluetoothOn"),
            BluetoothError.DisabledByPolicy => Strings.Get("policy"),
            BluetoothError.DisabledByUser or BluetoothError.ConsentRequired => Strings.Get("permission"),
            BluetoothError.NotSupported or BluetoothError.TransportNotSupported => Strings.Get("driver"),
            _ => Strings.Get("btSettings")
        };
        return Strings.Get("failedAd", current, lastError, help);
    }

    private void Dispatch(Func<Task> action)
    {
        ui.Post(async _ => {
            try { await action(); }
            catch (Exception) { if (!disposed) error(Strings.Get("restart")); }
        }, null);
    }

    private void Status(GattServiceProvider sender, GattServiceProviderAdvertisementStatusChangedEventArgs e)
    {
        var status = e.Status;
        if (status is Ad.Started or Ad.StartedWithoutAllAdvertisementData)
        {
            Dispatch(() => {
                if (!disposed && advertised && listening) note($"Bluetooth　{StatusText}");
                return Task.CompletedTask;
            });
            return;
        }
        if (status is not (Ad.Stopped or Ad.Aborted)) return;
        var cause = e.Error;
        Dispatch(async () => {
            if (disposed) return;
            if (Active()) return;
            if (cause != BluetoothError.Success) lastError = cause;
            if (!advertised) return;
            // An old callback may arrive after a newer status. Recheck before
            // ending an established session. Never infer success from a timeout.
            await Task.Delay(400);
            if (!disposed && !Active()) error(Reason(sender.AdvertisementStatus));
        });
    }

    private bool Claim(GattSession session)
    {
        string id = session.DeviceId.Id;
        if (owner != null) return id == owner;
        owner = id;
        Forward("mtu " + Math.Clamp((int)session.MaxPduSize, 23, 517));
        return true;
    }

    private void Changed(GattLocalCharacteristic sender, object args)
    {
        Dispatch(() => {
            if (disposed) return Task.CompletedTask;
            var clients = sender.SubscribedClients;
            if (owner != null && !clients.Any(c => c.Session.DeviceId.Id == owner)) Reset();
            if (client == null && clients.Count == 1 && Claim(clients[0].Session))
            {
                client = clients[0];
                client.MaxNotificationSizeChanged += SizeChanged;
                UpdateSize(client);
                subscriber.TrySetResult(client);
                note(Strings.Get("inApp"));
            }
            return Task.CompletedTask;
        });
    }

    private void SizeChanged(GattSubscribedClient sender, object args) =>
        Dispatch(() => {
            if (!disposed && client?.Session.DeviceId.Id == sender.Session.DeviceId.Id) UpdateSize(sender);
            return Task.CompletedTask;
        });

    private void UpdateSize(GattSubscribedClient target) =>
        Forward("mtu " + Math.Clamp((int)target.MaxNotificationSize + 3, 23, 517));

    private void Write(GattLocalCharacteristic sender, GattWriteRequestedEventArgs args)
    {
        var deferral = args.GetDeferral();
        Dispatch(async () => {
            // Android may issue several writes before the first async request returns.
            await writes.WaitAsync();
            try
            {
                if (disposed) return;
                var request = await args.GetRequestAsync();
                if (request == null || disposed) return;
                bool respond = request.Option == GattWriteOption.WriteWithResponse;
                if (request.Offset != 0 || request.Value.Length is 0 or >512 || !Claim(args.Session))
                {
                    if (respond) request.RespondWithProtocolError(0x03);
                    return;
                }
                var data = new byte[request.Value.Length];
                using (var reader = DataReader.FromBuffer(request.Value)) reader.ReadBytes(data);
                Forward("rx " + Convert.ToBase64String(data));
                if (respond) request.Respond();
            }
            finally { writes.Release(); deferral.Complete(); }
        });
    }

    private void Read(GattLocalCharacteristic sender, GattReadRequestedEventArgs args)
    {
        var deferral = args.GetDeferral();
        Dispatch(async () => {
            try
            {
                if (disposed) return;
                var request = await args.GetRequestAsync();
                if (request == null || disposed) return;
                if (owner != null && owner != args.Session.DeviceId.Id)
                    request.RespondWithProtocolError(0x02);
                else if (request.Offset > last.Length) request.RespondWithProtocolError(0x07);
                else
                {
                    using var writer = new DataWriter();
                    writer.WriteBytes(last.Skip((int)request.Offset).Take((int)request.Length).ToArray());
                    request.RespondWithValue(writer.DetachBuffer());
                }
            }
            finally { deferral.Complete(); }
        });
    }

    public async Task Notify(byte[] bytes, CancellationToken ct)
    {
        var recipient = await subscriber.Task.WaitAsync(TimeSpan.FromSeconds(8), ct);
        ct.ThrowIfCancellationRequested();
        if (disposed || recipient != client) throw new IOException();
        last = bytes;
        using var writer = new DataWriter();
        writer.WriteBytes(bytes);
        var result = await tx!.NotifyValueAsync(writer.DetachBuffer(), recipient);
        if (result.Status != GattCommunicationStatus.Success)
            throw new SetupError(Strings.Get("dataError"));
    }

    public void Reset()
    {
        if (client != null) client.MaxNotificationSizeChanged -= SizeChanged;
        client = null;
        last = [];
        subscriber.TrySetCanceled();
        subscriber = NewSubscriber();
        if (owner != null && !disposed) Forward("lost");
        owner = null;
    }

    public void Dispose()
    {
        if (disposed) return;
        disposed = true;
        pending.Clear();
        if (rx != null) rx.WriteRequested -= Write;
        if (tx != null)
        {
            tx.ReadRequested -= Read;
            tx.SubscribedClientsChanged -= Changed;
        }
        Reset();
        if (provider != null)
        {
            provider.AdvertisementStatusChanged -= Status;
            try { provider.StopAdvertising(); } catch (System.Runtime.InteropServices.COMException) {}
        }
    }
}
