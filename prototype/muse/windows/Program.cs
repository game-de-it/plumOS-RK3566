using System.Diagnostics;
using System.Net;
using System.Runtime.InteropServices;

namespace PlumOS.Muse;

internal static class Program
{
    [STAThread]
    private static int Main(string[] args)
    {
        if (args is ["--temporary-bluetooth",_,_] or ["--restore-bluetooth"])
            return NameWorker.Run(args);
        if (args.Length>0) return 1;
        ApplicationConfiguration.Initialize();
        using var single = new Mutex(true, @"Local\plumOS-MuseSetup-v1", out bool first);
        if (!first) { MessageBox.Show(Strings.Get("duplicate"), "Muse Setup"); return 1; }
        Application.Run(new SetupForm());
        return 0;
    }
}

internal sealed class SetupForm : Form
{
    private static readonly Color Accent = Color.FromArgb(94,49,145);
    private static readonly Color Ink = Color.FromArgb(34,31,50);
    private static readonly Color Muted = Color.FromArgb(84,81,105);
    private readonly Label title = new(), body = new(), code = new(), info = new();
    private readonly CheckBox match = new() { Text=Strings.Get("match"), AutoSize=true };
    private readonly TextBox token = new() {
        PlaceholderText=Strings.Get("tokenPlaceholder"), MaxLength=256,
        UseSystemPasswordChar=true, AccessibleName=Strings.Get("token")
    };
    private readonly Button start = new(), retry = new();
    private readonly Label[] steps = [new(),new(),new()];
    private CancellationTokenSource? attempt;
    private Protocol? protocol;
    private Radio? activeRadio;
    private readonly Button test = new();
    private bool approved, submitting, closing, restoring, cancelled;
    private readonly TextBox manual = new() {
        PlaceholderText=Strings.Get("manual"), AccessibleName=Strings.Get("address"), MaxLength=15
    };

    internal SetupForm()
    {
        SuspendLayout();
        Text = $"Muse Setup   ·   plumOS   ·   {typeof(SetupForm).Assembly.GetName().Version!.ToString(3)}";
        AutoScaleDimensions = new SizeF(96,96);
        AutoScaleMode = AutoScaleMode.Dpi;
        ClientSize = new Size(650,630);
        StartPosition = FormStartPosition.CenterScreen;
        FormBorderStyle = FormBorderStyle.FixedSingle;
        MaximizeBox = false;
        BackColor = Color.White;
        ForeColor = Ink;
        Font = new Font("Segoe UI", 11);

        for (int i=0;i<3;i++)
        {
            var item = steps[i];

            item.TextAlign = ContentAlignment.MiddleCenter;
            item.Font = new Font(Font, FontStyle.Bold);
            Place(item, 28+i*200, 24, 194, 38);
        }
        title.Font = new Font(Font.FontFamily,15,FontStyle.Bold);
        Place(title,28,81,595,42);
        Place(body,29,129,594,80);
        code.Font = new Font("Consolas",23,FontStyle.Bold);
        code.TextAlign = ContentAlignment.MiddleCenter;
        code.BackColor = Color.FromArgb(246,243,252);
        code.ForeColor = Accent;
        Place(code,30,210,590,61);
        Place(match,30,284,588,33);
        Link("tokenLink",30,324,370,"https://gadgets.muse.ai/settings/sdk-tokens");
        StyleButton(test,Strings.Get("test"),false);
        Place(test,411,317,209,37);
        test.Click += (_,_) => TestSignal();
        token.Font = new Font(Font.FontFamily,12);
        Place(token,30,360,419,36);
        StyleButton(start,Strings.Get("start"),true);
        Place(start,462,352,158,45);
        info.ForeColor = Muted;
        Place(info,29,410,594,74);
        Place(manual,30,497,419,33);
        StyleButton(retry,Strings.Get("retry"),false);
        Place(retry,462,489,158,43);
        var privacy = new Label { Tag="privacy", Text=Strings.Get("privacy"), ForeColor=Muted };
        privacy.Font=new Font(Font.FontFamily,9.5f);
        Place(privacy,30,532,590,58);
        Link("terms",30,590,255,"https://gadgets.muse.ai/sdk-terms");
        Link("help",349,590,275,"https://github.com/meta/muse-gadget-sdk/issues/387");
        match.CheckedChanged += (_,_) => { EnableInput(); if (token.Enabled) token.Focus(); };
        retry.Click += (_,_) => {
            if (submitting) CancelRegistration();
            else Search();
        };
        start.Click += (_,_) => Submit();
        Shown += (_,_) => Search();
        FormClosing += (_,e) => {
            if (submitting || restoring) {
                e.Cancel=true;
                closing=true;
                CancelRegistration();
            }
            else Stop();
        };
        ApplyLanguage(null);
        ResumeLayout(true);
    }

    private void ApplyLanguage(string? language)
    {
        Strings.Select(language);
        steps[0].Text=Strings.Get("verifyStep");
        steps[1].Text=Strings.Get("tokenStep");
        steps[2].Text=Strings.Get("phoneStep");
        match.Text=Strings.Get("match");
        token.PlaceholderText=Strings.Get("tokenPlaceholder");
        token.AccessibleName=Strings.Get("token");
        manual.PlaceholderText=Strings.Get("manual");
        manual.AccessibleName=Strings.Get("address");
        start.Text=Strings.Get("start");
        retry.Text=Strings.Get("retry");
        test.Text=Strings.Get("test");
        foreach (Control c in Controls)
            if (c.Tag is string key) c.Text=Strings.Get(key);
    }

    private void Place(Control c,int x,int y,int width,int height)
    {
        c.SetBounds(x,y,width,height);
        if (c is Label text) text.UseMnemonic=false;
        Controls.Add(c);
    }

    private void Link(string caption,int x,int y,int width,string url)
    {
        var link = new LinkLabel { Tag=caption, Text=Strings.Get(caption), LinkColor=Accent, Font=new Font(Font.FontFamily,10) };
        link.LinkClicked += (_,_) => {
            try { Process.Start(new ProcessStartInfo(url){ UseShellExecute=true }); }
            catch { MessageBox.Show(Strings.Get("browser")+url, Text); }
        };
        Place(link,x,y,width,29);
    }

    private static void StyleButton(Button button,string text,bool primary)
    {
        button.Text=text;
        button.FlatStyle=FlatStyle.Flat;
        button.BackColor=primary?Accent:Color.White;
        button.ForeColor=primary?Color.White:Accent;
        button.FlatAppearance.BorderColor=Accent;
    }

    private void Step(int index,string heading,string detail)
    {
        for (int i=0;i<steps.Length;i++)
        {
            steps[i].ForeColor=i==index ? Color.White : Muted;
            steps[i].BackColor=i==index ? Accent : Color.FromArgb(242,241,246);
        }
        title.Text=heading;
        body.Text=detail;
    }

    private void EnableInput()
    {
        match.Enabled=approved && !submitting;
        token.Enabled=start.Enabled=match.Enabled && match.Checked;
        if (!token.Enabled) { token.Clear(); token.ClearUndo(); }
    }

    private void CancelRegistration()
    {
        if (restoring) return;
        cancelled=true;
        retry.Enabled=false;
        info.Text=Strings.Get("cancelling");
        attempt?.Cancel();
    }

    private void Stop()
    {
        var old=attempt;
        attempt=null;
        old?.Cancel();
        activeRadio=null;
        test.Enabled=true;
        protocol=null;
        cancelled=submitting=approved=false;
        retry.Text=Strings.Get("retry");
        match.Checked=false;
        EnableInput();
    }

    private void Fail(string reason)
    {
        Stop();
        Step(-1,Strings.Get("setupError"),reason);
        code.Text="—";
        retry.Enabled=manual.Enabled=true;
        info.Text=Strings.Get("retryGuide");
    }

    private async void TestSignal()
    {
        Stop();
        using var lifetime = new CancellationTokenSource(TimeSpan.FromSeconds(80));
        attempt=lifetime;
        test.Enabled=manual.Enabled=retry.Enabled=false;
        code.Text="—";
        Step(-1,Strings.Get("test"),Strings.Get("testGuide"));
        info.Text=Strings.Get("checking");
        try {
            string result=await SignalTest.Run(s=>{ if (attempt==lifetime) info.Text=s; },lifetime.Token);
            if (attempt!=lifetime) return;
            Step(-1,Strings.Get("tested"),result);
            info.Text=Strings.Get("testResult");
        }
        catch(Exception ex) {
            if (attempt==lifetime) Fail(ex is SetupError ? ex.Message : Strings.Get("interrupted", ex.HResult.ToString("X8")));
        }
        finally {
            if(attempt==lifetime) {
                Stop();
                manual.Enabled=retry.Enabled=true;
            }
        }
    }

    private async void Search()
    {
        Stop();
        code.Text="—";
        retry.Enabled=manual.Enabled=true;
        info.Text=Strings.Get("sameNetwork");
        IPAddress? direct=null;
        var text=manual.Text.Trim();
        if (text.Length>0 && (text.Count(c=>c=='.')!=3 || !IPAddress.TryParse(text,out direct) || !Discovery.Private(direct)))
        {
            Fail(Strings.Get("invalidIp"));return;
        }
        Step(0,Strings.Get("checking"),Strings.Get("firstBluetooth"));
        using var lifetime = new CancellationTokenSource(TimeSpan.FromMinutes(20));
        attempt=lifetime;
        var ct=lifetime.Token;
        using var name=new BluetoothName();
        bool paired=false;
        string? failure=null;
        try
        {
            if (BluetoothName.Pending) {
                manual.Enabled=retry.Enabled=test.Enabled=false;
                Step(0,Strings.Get("recover"),Strings.Get("reconnectAdapter"));
                if (!await BluetoothName.Recover())
                    throw new SetupError(Strings.Get("recoverFail"));
                ct.ThrowIfCancellationRequested();
                manual.Enabled=retry.Enabled=test.Enabled=true;
            }
            await Radio.Check().WaitAsync(TimeSpan.FromSeconds(12),ct);
            ct.ThrowIfCancellationRequested();
            Step(0,Strings.Get("discover"),Strings.Get("openMuse"));
            var (address,language)=await Discovery.Find(ct,direct);
            ct.ThrowIfCancellationRequested();
            ApplyLanguage(language);
            Step(0,Strings.Get("discover"),Strings.Get("openMuse"));
            info.Text=Strings.Get("sameNetwork");
            var link=new Link();
            using var radio=new Radio(link.Send, msg => {
                if (attempt==lifetime) info.Text=msg;
            }, msg => {
                if (attempt==lifetime) {
                    failure=msg;
                    lifetime.Cancel();
                }
            });
            ct.ThrowIfCancellationRequested();
            test.Enabled=false;
            activeRadio=radio;
            protocol=new Protocol(radio,link.Send,(what,value)=>{
                if (what=="paired") paired=true;
                else if (attempt==lifetime) ShowEvent(what,value);
            },ct,async cancel=>{
                Step(2,Strings.Get("renaming"),Strings.Get("elevate"));
                info.Text=Strings.Get("pause");
                await name.Begin(cancel);
                await Radio.Check().WaitAsync(TimeSpan.FromSeconds(12),cancel);
            });
            await link.Run(address, value => {
                ct.ThrowIfCancellationRequested();
                code.Text=value;
                Step(0,Strings.Get("compareTitle"),Strings.Get("compare"));
                info.Text=Strings.Get("secret");
            },protocol.Receive,ct);
        }
        catch (Exception ex) when (ex is not OutOfMemoryException)
        {
            if (attempt==lifetime)
                failure ??= ex switch {
                    SetupError why => why.Message,
                    UnauthorizedAccessException => Strings.Get("btDenied"),
                    COMException => Strings.Get("btWindows"),
                    OperationCanceledException when submitting => Strings.Get("cancelTimeout"),
                    TimeoutException or OperationCanceledException => Strings.Get("timeout"),
                    _ => Strings.Get("linkLost")
                };
        }
        finally {
            // The GATT service above must be disposed before restarting the adapter.
            bool restored=true;
            if (name.Started) {
                restoring=true;
                manual.Enabled=retry.Enabled=test.Enabled=false;
                Step(2,Strings.Get("restoring"),paired ?
                    Strings.Get("savedWait") :
                    Strings.Get("ending"));
                info.Text=Strings.Get("briefDisconnect");
                restored=await name.Finish();
                restoring=false;
            }
            if (attempt==lifetime) {
                bool wasCancelled=cancelled;
                Stop();
                if (!restored) {
                    closing=false;
                    Step(-1,Strings.Get("notRestored"),paired ?
                        Strings.Get("alreadySaved") :
                        Strings.Get("restoreFail"));
                    code.Text="—";
                    info.Text=Strings.Get("restoreGuide");
                    retry.Enabled=true;
                    test.Enabled=false;
                }
                else if (paired) ShowEvent("paired","");
                else if (wasCancelled) {
                    Step(-1,Strings.Get("cancelled"),name.Started ? Strings.Get("restored") : Strings.Get("unchanged"));
                    code.Text="—";
                    info.Text=Strings.Get("retryGuide");
                    manual.Enabled=retry.Enabled=true;
                }
                else Fail(failure ?? Strings.Get("failed"));
                if (closing) BeginInvoke(Close);
            }
        }
    }

    private void Submit()
    {
        if (protocol==null || !token.Enabled) return;
        var value=token.Text.Trim();
        if (!Protocol.ValidToken(value))
        {
            info.Text=Strings.Get("invalidToken");
            token.SelectAll();token.Focus();return;
        }
        try {
            if (!protocol.Submit(value,match.Checked)) return;
            submitting=true;
            manual.Enabled=false;
            retry.Text=Strings.Get("cancel");
            retry.Enabled=true;
            EnableInput();
            Step(2,Strings.Get("prepare"),Strings.Get("community"));
            info.Text=Strings.Get("starting");
        }
        catch (IOException) { Fail(Strings.Get("disconnected")); }
    }

    private void ShowEvent(string what,string value)
    {
        switch (what)
        {
            case "confirmed":
                approved=true;
                EnableInput();
                Step(1,Strings.Get("tokenTitle"),Strings.Get("tokenGuide"));
                info.Text=Strings.Get("warnRename");
                break;
            case "window":
                code.Text=value;
                Step(2,Strings.Get("addTitle"),Strings.Get("addWindows"));
                info.Text=Strings.Get("limited", activeRadio?.StatusText);
                break;
            case "paired":
                Step(2,Strings.Get("paired"),Strings.Get("savedWindows"));
                info.Text=Strings.Get("firstSync");
                retry.Enabled=manual.Enabled=false;
                break;
        }
    }
}
