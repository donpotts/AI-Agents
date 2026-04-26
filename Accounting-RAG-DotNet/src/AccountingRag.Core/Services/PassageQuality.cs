using System.Text.RegularExpressions;

namespace AccountingRag.Core.Services;

/// <summary>
/// Heuristic to drop XBRL-tag passages that carry no real documentation.
/// Direct port of <c>rag.py::_is_low_value</c>. The corpus has ~445k XBRL
/// tag entries and most read like
///     # XBRL Tag: SomeName
///     **Label:** ...
///     **Documentation:** No documentation available
/// — these match keyword-wise but have no information content. Filter them
/// at retrieval time so they don't burn LLM context or clutter the source UI.
/// </summary>
public static partial class PassageQuality
{
    [GeneratedRegex(@"\*\*Documentation:\*\*\s*([^\n*]+)",
        RegexOptions.IgnoreCase)]
    private static partial Regex DocumentationRegex();

    private static readonly string[] NoDocMarkers =
    [
        "no documentation available",
        "documentation: none",
        "documentation: n/a",
    ];

    private static readonly string[] BoilerplatePrefixes =
    [
        "# xbrl tag:", "**label:**", "**version:**", "**documentation:**",
        "**source:**", "**tag:**", "**period:**", "**form:**",
        "**fiscal year:**", "**company:**", "**xbrl tag:**",
        "# financial data point",
    ];

    public static bool IsLowValue(string? content)
    {
        if (string.IsNullOrEmpty(content) || content.Length < 60)
            return true;

        var low = content.ToLowerInvariant();
        bool hasNoDoc = false;

        var m = DocumentationRegex().Match(content);
        if (m.Success)
        {
            var doc = m.Groups[1].Value.Trim().ToLowerInvariant();
            if (doc.Length == 0 || NoDocMarkers.Any(mk => doc.Contains(mk)))
                hasNoDoc = true;
        }
        else if (NoDocMarkers.Any(mk => low.Contains(mk)))
        {
            hasNoDoc = true;
        }

        if (!hasNoDoc) return false;

        // Documentation field is missing/blank — count substantive content
        // (anything that isn't a known boilerplate-prefixed line).
        var substantive = 0;
        foreach (var line in content.Split('\n'))
        {
            var s = line.Trim();
            if (s.Length == 0) continue;
            var sl = s.ToLowerInvariant();
            if (BoilerplatePrefixes.Any(p => sl.StartsWith(p))) continue;
            substantive += s.Length;
        }
        return substantive < 80;
    }
}
