import Foundation

enum Strings {
    static let supported = ["en","ja","ch","de","fr","pt"]
    static let systemLanguage: String = {
        let preferred = Bundle.main.preferredLocalizations.first ?? "en"
        let code = String(preferred.prefix(2))
        if code == "zh" { return "ch" }
        return supported.contains(code) ? code : "en"
    }()
    static var language = systemLanguage
    static let translations: [String:[String:String]] = {
        var result = [String:[String:String]]()
        for key in supported {
            if let url = Bundle.main.url(forResource:key, withExtension:"json", subdirectory:"setup-lang"),
               let data = try? Data(contentsOf:url),
               let dict = try? JSONDecoder().decode([String:String].self,from:data) {
                result[key] = dict
            }
        }
        return result
    }()
}

func tr(_ key:String) -> String {
    Strings.translations[Strings.language]?[key] ?? Strings.translations["en"]?[key] ?? key
}
