using System.Text.RegularExpressions;

namespace PlumOS.Muse;

internal interface IRadio : IDisposable
{
    Task Start(CancellationToken ct);
    void Listen();
    Task Notify(byte[] data, CancellationToken ct);
    void Reset();
}

internal sealed class SetupError(string text) : Exception(text);

internal sealed class Protocol(IRadio radio, Action<string> send, Action<string,string> show, CancellationToken ct,
    Func<CancellationToken,Task>? prepareRadio = null)
{
    private enum Stage { Match, Input, Submitted, Radio, Pairing, Saved }
    private Stage stage = Stage.Match;
    private string name = "";
    internal static bool ValidToken(string s) =>
        Regex.IsMatch(s, @"\Amgst_[A-Za-z0-9_-]{42}[AEIMQUYcgkosw048]\z");

    internal bool Submit(string token, bool matches)
    {
        if (stage != Stage.Input || !matches || !ValidToken(token) || ct.IsCancellationRequested)
            return false;
        stage = Stage.Submitted;
        send(token);
        return true;
    }

    internal async Task<bool> Receive(string line)
    {
        ct.ThrowIfCancellationRequested();
        if (line == "confirmed" && stage == Stage.Match)
        {
            stage = Stage.Input;
            show("confirmed", "");
        }
        else if (stage == Stage.Submitted && Regex.IsMatch(line, @"\Aopen MuseGadget[0-9A-Fa-f]{6}\z"))
        {
            stage = Stage.Radio;
            name = line[5..];
            if (prepareRadio != null) await prepareRadio(ct);
            ct.ThrowIfCancellationRequested();
            await radio.Start(ct);
            ct.ThrowIfCancellationRequested();
            send("ready");
        }
        else if (stage == Stage.Radio && line == "window")
        {
            stage = Stage.Pairing;
            radio.Listen();
            show("window", name);
        }
        else if (stage == Stage.Pairing && line.StartsWith("tx ", StringComparison.Ordinal))
        {
            var bytes = Convert.FromBase64String(line[3..]);
            if (bytes.Length is 0 or >512) throw new InvalidDataException();
            await radio.Notify(bytes, ct);
        }
        else if (stage == Stage.Pairing && line == "drop") radio.Reset();
        else if (stage == Stage.Pairing && line == "paired")
        {
            stage = Stage.Saved;
            show("paired", name);
            return true;
        }
        else throw new SetupError(line switch {
            "offline" => Strings.Get("checkNetwork"),
            "invalid_sdk_token" => Strings.Get("checkToken"),
            "window_closed" => Strings.Get("expired"),
            _ => Strings.Get("failed")
        });
        return false;
    }
}
