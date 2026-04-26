using System.Text.RegularExpressions;

namespace AccountingRag.Web.Services;

/// <summary>
/// Port of the Python web client's CamelCase / XBRL-tag humanizer. Used to
/// turn things like <c>us-gaap:DepreciationAndAmortization</c> into the more
/// readable <c>Depreciation and Amortization (us-gaap:DepreciationAndAmortization)</c>
/// in source-card headers and in the model's prose.
/// </summary>
public static partial class XbrlHumanizer
{
    private static readonly HashSet<string> SmallWords = new(StringComparer.OrdinalIgnoreCase)
    {
        "and", "or", "of", "to", "for", "in", "on", "at", "by", "the",
        "a", "an", "with", "from", "as", "but", "nor", "if", "vs",
    };

    [GeneratedRegex(@"([A-Z]+)([A-Z][a-z])")]
    private static partial Regex SplitAcronymBoundaryRegex();

    [GeneratedRegex(@"([a-z\d])([A-Z])")]
    private static partial Regex SplitWordBoundaryRegex();

    [GeneratedRegex(@"\b([a-z]+(?:-[a-z]+)?):([A-Z][A-Za-z0-9]*)\b")]
    private static partial Regex XbrlTagRegex();

    public static string HumanizeCamel(string? s)
    {
        if (string.IsNullOrEmpty(s)) return s ?? "";
        var split = SplitAcronymBoundaryRegex().Replace(s, "$1 $2");
        split = SplitWordBoundaryRegex().Replace(split, "$1 $2");

        var words = split.Split(' ');
        for (var i = 1; i < words.Length; i++)
        {
            if (SmallWords.Contains(words[i])) words[i] = words[i].ToLowerInvariant();
        }
        return string.Join(' ', words);
    }

    /// <summary>
    /// Replace <c>prefix:CamelCase</c> tags in free-form prose with a
    /// humanized form, keeping the raw tag in parens so a controller can
    /// still grep for it.
    /// </summary>
    public static string HumanizeTagsInText(string text)
    {
        if (string.IsNullOrEmpty(text)) return text;
        return XbrlTagRegex().Replace(text, m =>
        {
            var ns = m.Groups[1].Value;
            var name = m.Groups[2].Value;
            var human = HumanizeCamel(name);
            if (human == name) return m.Value;   // already human-readable
            return $"{human} ({ns}:{name})";
        });
    }

    /// <summary>
    /// Streaming-safe variant: humanize everything up to the last whitespace
    /// but leave the trailing (possibly partial) word raw. The next chunk
    /// might still extend it, so we don't commit until we see a separator.
    /// </summary>
    public static string SafeHumanize(string text)
    {
        if (string.IsNullOrEmpty(text)) return text;
        var lastWs = -1;
        for (var i = text.Length - 1; i >= 0; i--)
        {
            if (char.IsWhiteSpace(text[i])) { lastWs = i; break; }
        }
        if (lastWs < 0) return text;
        var split = lastWs + 1;
        return HumanizeTagsInText(text[..split]) + text[split..];
    }

    /// <summary>Format a source-card header from metadata.</summary>
    public static string FriendlyTag(Shared.SourceMetadataDto m)
    {
        var sourceLabel = m.Source switch
        {
            "XBRL" => "XBRL Tag",
            "SEC_FILING" => "SEC Filing",
            "GAAP_STANDARD" => "GAAP Standard",
            _ => m.Source ?? "Source",
        };

        if (m.Source == "XBRL" || (m.Code is not null && m.Code.Contains(':')))
        {
            var (ns, name) = ParseXbrlCode(m.Code ?? "");
            var parts = new List<string> { sourceLabel };
            if (!string.IsNullOrEmpty(name)) parts.Add(name);
            if (!string.IsNullOrEmpty(ns)) parts.Add($"({ns})");
            return string.Join(" · ", parts);
        }

        if (m.Source == "GAAP_STANDARD" || m.Type == "standard")
        {
            var main = !string.IsNullOrEmpty(m.Title) ? m.Title
                     : !string.IsNullOrEmpty(m.Code) ? m.Code
                     : "Standard";
            return $"{sourceLabel} · {main}";
        }

        if (m.Source == "SEC_FILING" || m.Type == "financial_data")
        {
            var (_, name) = ParseXbrlCode(m.Code ?? "");
            var bits = new List<string> { sourceLabel };
            if (!string.IsNullOrEmpty(m.Company)) bits.Add(m.Company);
            if (!string.IsNullOrEmpty(m.Date)) bits.Add(m.Date);
            if (!string.IsNullOrEmpty(name)) bits.Add(name);
            return string.Join(" · ", bits);
        }

        var fallback = new[] { sourceLabel, m.Code ?? m.Title, m.Company, m.Date }
            .Where(s => !string.IsNullOrEmpty(s));
        return string.Join(" · ", fallback);
    }

    private static (string Ns, string Name) ParseXbrlCode(string code)
    {
        if (string.IsNullOrEmpty(code)) return ("", "");
        var idx = code.IndexOf(':');
        if (idx < 0) return ("", HumanizeCamel(code));
        return (code[..idx], HumanizeCamel(code[(idx + 1)..]));
    }
}
