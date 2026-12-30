using System.Buffers.Binary;
using System.Net;
using System.Net.NetworkInformation;
using System.Net.Sockets;
using System.Text;
using System.Threading.Channels;
using Org.BouncyCastle.Tls;
using Org.BouncyCastle.Tls.Crypto.Impl.BC;

namespace PlumOS.Muse;

internal static class Discovery
{
    internal const int Port = 48671;
    private static readonly byte[] Probe = "plumOS-Muse-discover-1"u8.ToArray();

    // Only probe directly connected private IPv4 subnets, never a range of hosts.
    internal static bool Private(IPAddress ip)
    {
        var b = ip.GetAddressBytes();
        return b.Length == 4 && (b[0] == 10 || b[0] == 192 && b[1] == 168 ||
               b[0] == 172 && b[1] >= 16 && b[1] <= 31 || b[0] == 169 && b[1] == 254);
    }

    internal static IEnumerable<IPAddress> Destinations()
    {
        foreach (var card in NetworkInterface.GetAllNetworkInterfaces())
        {
            if (card.OperationalStatus != OperationalStatus.Up ||
                card.NetworkInterfaceType is NetworkInterfaceType.Loopback or NetworkInterfaceType.Tunnel)
                continue;
            foreach (var local in card.GetIPProperties().UnicastAddresses)
            {
                if (!Private(local.Address) || local.PrefixLength is < 8 or >= 31) continue;
                var bytes = local.Address.GetAddressBytes();
                var mask = local.IPv4Mask.GetAddressBytes();
                for (int i=0; i<4; ++i) bytes[i] |= (byte)~mask[i];
                yield return new IPAddress(bytes);
            }
        }
    }

    internal static async Task<(IPAddress Address, string? Language)> Find(CancellationToken ct, IPAddress? direct = null)
    {
        using var udp = new UdpClient(new IPEndPoint(IPAddress.Any, 0)) { EnableBroadcast = true };
        for (int round=0;;round++)
        {
            ct.ThrowIfCancellationRequested();
            using var cycle = CancellationTokenSource.CreateLinkedTokenSource(ct);
            cycle.CancelAfter(1200);
            try
            {
                var probe = round%3==2 ? Probe : "plumOS-Muse-discover-2"u8.ToArray();
                IPAddress[] addrs = direct == null ? Destinations().Distinct().ToArray() : [direct];
                foreach (var target in addrs)
                {
                    try { await udp.SendAsync(probe, new IPEndPoint(target, Port), cycle.Token); }
                    catch (SocketException) { /* another interface may work */ }
                }
                while (true)
                {
                    var packet = await udp.ReceiveAsync(cycle.Token);
                    var ep = packet.RemoteEndPoint;
                    if (ep.Port == Port && (direct == null ? Private(ep.Address) : direct.Equals(ep.Address))
                        && packet.Buffer.Length <= 32) {
                        string offer=Encoding.ASCII.GetString(packet.Buffer);
                        const string prefix="plumOS-Muse-ready-2 ";
                        if (offer=="plumOS-Muse-ready-1") return (ep.Address, null);
                        if (offer.StartsWith(prefix,StringComparison.Ordinal) && offer.Length==prefix.Length+2)
                            return (ep.Address, offer[prefix.Length..]);
                    }
                }
            }
            catch (OperationCanceledException) when (!ct.IsCancellationRequested) { }
            catch (SocketException) { await Task.Delay(500, ct); }
        }
    }
}

internal sealed class SetupPeer() : DefaultTlsClient(new BcTlsCrypto()), TlsAuthentication
{
    internal string? Code { get; private set; }
    protected override ProtocolVersion[] GetSupportedVersions() => [ProtocolVersion.TLSv13];
    public override TlsAuthentication GetAuthentication() => this;
    public TlsCredentials? GetClientCredentials(CertificateRequest request) => null;

    public void NotifyServerCertificate(TlsServerCertificate peer)
    {
        // onboarding.py generates one ephemeral self-signed certificate per connection.
        // Authenticate this session out of band on both displays, never by IP/name.
        if (peer.Certificate.Length != 1) throw new TlsFatalAlert(AlertDescription.bad_certificate);
    }

    public override void NotifyHandshakeComplete()
    {
        base.NotifyHandshakeComplete();
        byte[] bytes = m_context.ExportKeyingMaterial("EXPORTER-plumOS-Muse-Setup-v1", null, 4);
        uint n = BinaryPrimitives.ReadUInt32BigEndian(bytes) % 100000000;
        Code = FormattableString.Invariant($"{n/10000:0000} {n%10000:0000}");
    }
}

// One owner for the TLS state. GATT events and the UI only enqueue outbound frames.
internal sealed class Link
{
    private readonly Channel<string> queue = Channel.CreateBounded<string>(128);
    internal void Send(string message)
    {
        if (message.Length > 2048 || message.Contains('\n') || !queue.Writer.TryWrite(message))
            throw new IOException();
    }

    internal async Task Run(IPAddress address, Action<string> displayCode,
        Func<string, Task<bool>> receive, CancellationToken ct)
    {
        using var client = new TcpClient(AddressFamily.InterNetwork) { NoDelay = true };
        using var start = CancellationTokenSource.CreateLinkedTokenSource(ct);
        start.CancelAfter(TimeSpan.FromSeconds(12));
        await client.ConnectAsync(address, Discovery.Port, start.Token);
        using var stream = client.GetStream();
        var tls = new TlsClientProtocol();
        var peer = new SetupPeer();
        var wire = new byte[16384];
        var scratch = new byte[16384];
        var frame = new StringBuilder();
        async Task Flush(CancellationToken cancel)
        {
            while (tls.GetAvailableOutputBytes() > 0)
            {
                int count = tls.ReadOutput(scratch, 0, scratch.Length);
                await stream.WriteAsync(scratch.AsMemory(0, count), cancel);
            }
        }
        tls.Connect(peer);
        while (!tls.IsConnected)
        {
            await Flush(start.Token);
            int got = await stream.ReadAsync(wire, start.Token);
            if (got == 0) throw new EndOfStreamException();
            tls.OfferInput(wire, 0, got);
        }
        await Flush(start.Token);
        displayCode(peer.Code ?? throw new IOException());
        Task<int>? read = null;
        Task<bool>? send = null;
        while (true)
        {
            ct.ThrowIfCancellationRequested();
            while (tls.GetAvailableInputBytes() > 0)
            {
                int count = tls.ReadInput(scratch, 0, scratch.Length);
                for (int i=0; i<count; ++i)
                {
                    byte ch = scratch[i];
                    if (ch == 10)
                    {
                        if (await receive(frame.ToString())) return;
                        frame.Clear();
                    }
                    else if (ch is >= 32 and < 127 && frame.Length < 2048) frame.Append((char)ch);
                    else throw new InvalidDataException();
                }
            }
            if (tls.IsClosed) throw new EndOfStreamException();
            await Flush(ct);
            read ??= stream.ReadAsync(wire, ct).AsTask();
            send ??= queue.Reader.WaitToReadAsync(ct).AsTask();
            await Task.WhenAny(read, send);
            if (read.IsCompleted)
            {
                int got = await read;
                if (got == 0) throw new EndOfStreamException();
                tls.OfferInput(wire, 0, got);
                read = null;
            }
            if (send.IsCompleted)
            {
                if (!await send) throw new EndOfStreamException();
                while (queue.Reader.TryRead(out string? line))
                {
                    var bytes = Encoding.ASCII.GetBytes(line + "\n");
                    tls.WriteApplicationData(bytes, 0, bytes.Length);
                    Array.Clear(bytes);
                }
                send = null;
            }
        }
    }
}
