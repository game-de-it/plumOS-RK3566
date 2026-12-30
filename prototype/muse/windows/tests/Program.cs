using PlumOS.Muse;
using System.Net;

using var timeout = new CancellationTokenSource(TimeSpan.FromSeconds(22));
var ct = timeout.Token;
var link = new Link();
string testToken = "mgst_" + new string('A',43);
static void Assert(bool ok)
{
    if (!ok) throw new InvalidOperationException("Check failed");
}
var transitions = new Queue<string>(["Created","Aborted","Stopped","Started"]);
Assert(await Advertisement.Wait(()=>transitions.Dequeue()=="Started",ct,4,1));
Assert(!await Advertisement.Wait(()=>false,ct,2,1));
try {
    await Advertisement.Wait(()=>true,new CancellationToken(true),1,1);
    throw new Exception("cancellation ignored");
} catch (OperationCanceledException) {}
Console.WriteLine("PASS: transient stop, persistent failure, cancellation");
using var radio = new TestRadio();
var test = new Protocol(radio, _ => throw new Exception("unexpected send"), (_,_)=>{},ct);
Assert(!test.Submit(testToken, true));
await test.Receive("confirmed");
Assert(!test.Submit(testToken, false) && !test.Submit(testToken+"\n", true));
foreach (var invalid in new[]{"confirmed", "paired", "open MuseGadget000000", "window", "tx AQA="})
{
    try { await test.Receive(invalid); throw new Exception("out-of-order message accepted"); }
    catch (SetupError) {}
}
Assert(!Discovery.Private(IPAddress.Parse("8.8.8.8")));
Assert(Discovery.Private(IPAddress.Parse("192.168.1.100")));
// Only a checked submission followed by a valid SDK opening may start the
// name change. Cancelling it must never advertise or send "ready".
using (var cancelled = new CancellationTokenSource())
using (var unstarted = new TestRadio())
{
    var outgoing=new List<string>();
    int changes=0;
    var attempt=new Protocol(unstarted,outgoing.Add,(_,_)=>{},cancelled.Token, _=>{
        changes++;
        cancelled.Cancel();
        return Task.CompletedTask;
    });
    await attempt.Receive("confirmed");
    Assert(!attempt.Submit(testToken,false));
    Assert(attempt.Submit(testToken,true) && changes==0);
    try { await attempt.Receive("open MuseGadget123ABC"); throw new Exception("cancellation ignored"); }
    catch(OperationCanceledException) {}
    Assert(!unstarted.Ready && outgoing.SequenceEqual(new[]{testToken}) && changes==1);
}
Console.WriteLine("PASS: name change approval, cancellation before GATT");
bool sdk=args.Contains("--sdk");
var chunks = new List<byte>();
int seq=0;
var states = new List<string>();
int prepared=0;
var protocol = new Protocol(radio, link.Send, (step,_)=>states.Add(step), ct, _=>{
    Assert(!radio.Ready && states.SequenceEqual(new[]{"confirmed"}));
    prepared++;
    return Task.CompletedTask;
});
var (target,language) = await Discovery.Find(ct,IPAddress.Loopback);
string? sas = null;
Assert(language=="fr");
foreach (var code in new[]{"ja","ch","fr","de","pt","en"}) {
    Strings.Select(code);
    Assert(Strings.Language==code && Strings.Get("match").Length>0);
    Assert(Strings.Get("nameError", 123).Contains("123"));
}
Strings.Select("xx");
Assert(Strings.Language==Strings.SystemLanguage);
await link.Run(target,code=>sas=code, async line=>{
    bool done=await protocol.Receive(line);
    if(line=="confirmed"){
        Assert(sas!=null);
        link.Send("test-code "+sas); // fixture only, never in the Windows application
        Assert(protocol.Submit(testToken,true) && !protocol.Submit(testToken,true));
    }
    if(line=="window"){
        Assert(prepared==1 && radio.Ready && radio.Listening);
        link.Send("mtu 247");
        link.Send(sdk ? "rx "+Convert.ToBase64String("{\"action\":\"get_device_info\"}"u8) : "rx AQID");
    }
    if (sdk && line.StartsWith("tx ")) {
        byte[] packet=Convert.FromBase64String(line[3..]);
        Assert(packet[0]==254 && packet[1]==seq++);
        chunks.AddRange(packet.Skip(3));
        if(seq==packet[2]) {
            using var json=System.Text.Json.JsonDocument.Parse(chunks.ToArray());
            Assert(json.RootElement.GetProperty("type").GetString()=="device_info");
            Assert(json.RootElement.GetProperty("model").GetString()=="hatch_link");
            Assert(seq>1);
            return true;
        }
    }
    if(line=="drop") link.Send("lost");
    return done;
},ct);
if (sdk) {
    Console.WriteLine("PASS: Muse SDK get_device_info, "+seq+" BLE packets, no pairing saved");
    return;
}
Assert(states.SequenceEqual(new[]{"confirmed","window","paired"}));
Assert(radio.Notified && radio.Dropped);
Console.WriteLine("PASS: discovery, code comparison, approval gates, TLS 1.3, relay, disconnect, pairing status");

internal sealed class TestRadio: IRadio
{
    public bool Ready,Notified,Dropped,Listening;
    public void Listen() => Listening=Ready;
    public Task Start(CancellationToken ct) { Ready=true;return Task.CompletedTask; }
    public Task Notify(byte[] data,CancellationToken ct) {
        Notified=data.SequenceEqual(new byte[]{4,5,6});
        return Task.CompletedTask;
    }
    public void Reset()=>Dropped=true;
    public void Dispose(){}
}
