using System.Globalization;
using System.Text.Json;

namespace PlumOS.Muse;

internal static class Strings
{
    private static readonly string[] Codes = ["en","ja","de","fr","pt","ch"];
    private static readonly Dictionary<string,Dictionary<string,string>> Messages =
        Codes.ToDictionary(code=>code,code=>{
            using var stream=typeof(Strings).Assembly.GetManifestResourceStream($"Muse.lang.{code}.json");
            return JsonSerializer.Deserialize<Dictionary<string,string>>(stream!)!;
        });
    internal static string SystemLanguage => CultureInfo.CurrentUICulture.TwoLetterISOLanguageName switch
    {
        "zh" => "ch",
        var name when Messages.ContainsKey(name) => name,
        _ => "en"
    };
    internal static string Language { get; private set; } = SystemLanguage;
    internal static void Select(string? code) =>
        Language = code!=null && Messages.ContainsKey(code) ? code : SystemLanguage;

    internal static string Get(string key, params object?[] values)
    {
        var s = Messages[Language].GetValueOrDefault(key) ?? Messages["en"][key];
        return values.Length==0 ? s : string.Format(CultureInfo.CurrentCulture, s, values);
    }
}
