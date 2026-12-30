namespace PlumOS.Muse;

// A driver may report Aborted before Started during the same start request.
// Only the live status can open the gate to the SDK's pairing window.
internal static class Advertisement
{
    internal static async Task<bool> Wait(Func<bool> active, CancellationToken ct,
        int polls = 120, int delayMs = 100)
    {
        for (int i=0; i<polls; ++i)
        {
            ct.ThrowIfCancellationRequested();
            if (active()) return true;
            await Task.Delay(delayMs,ct);
        }
        ct.ThrowIfCancellationRequested();
        return active();
    }
}
