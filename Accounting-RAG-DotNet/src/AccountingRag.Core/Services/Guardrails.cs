using System.Text.RegularExpressions;
using AccountingRag.Core.Abstractions;
using AccountingRag.Core.Models;
using Microsoft.Extensions.Options;

namespace AccountingRag.Core.Services;

public sealed class GuardrailOptions
{
    public int MaxQueryChars { get; set; } = 2000;

    /// <summary>
    /// Minimum top-hit cosine similarity (0..1). On-topic mxbai-embed-large
    /// hits are typically 0.55–0.85; unrelated queries usually score below
    /// 0.35. Tune via <c>RagGuardrails:MinRetrievalScore</c>.
    /// </summary>
    public double MinRetrievalScore { get; set; } = 0.35;
}

/// <summary>
/// Direct port of <c>Accounting-RAG/src/guardrails.py</c>. Stays in lockstep
/// with the Python REFUSAL_MARKERS list so the eval harness scores the same
/// way against either backend.
/// </summary>
public sealed partial class Guardrails(IOptions<GuardrailOptions> options) : IGuardrails
{
    private readonly GuardrailOptions _options = options.Value;

    private static readonly string[] RefusalMarkers =
    [
        "not in the provided sources",
        "not in the provided context",
        "do not contain",
        "does not contain",
        "cannot answer",
        "can't answer",
        "unable to answer",
        "no information",
        "not found in the context",
        "not available in the",
        "out of scope",
        "question does not appear in the provided sources",
        "i cannot find",
    ];

    [GeneratedRegex(@"\[#\d+\]")]
    private static partial Regex CitationRegex();

    public bool IsRefusal(string text)
    {
        if (string.IsNullOrWhiteSpace(text)) return true;
        var low = text.ToLowerInvariant();
        return RefusalMarkers.Any(m => low.Contains(m, StringComparison.Ordinal));
    }

    public GuardrailResult CheckInput(string? query)
    {
        if (string.IsNullOrWhiteSpace(query))
        {
            return new GuardrailResult(false, GuardrailAction.Refuse,
                Reason: "empty query",
                Message: "Please ask a question.");
        }
        if (query.Length > _options.MaxQueryChars)
        {
            return new GuardrailResult(false, GuardrailAction.Refuse,
                Reason: $"query {query.Length} chars > {_options.MaxQueryChars}",
                Message: $"Your question is too long ({query.Length} chars). " +
                         $"Please keep it under {_options.MaxQueryChars} characters.");
        }
        return GuardrailResult.Allow;
    }

    public GuardrailResult CheckRetrieval(IReadOnlyList<Hit> hits)
    {
        if (hits.Count == 0)
        {
            return new GuardrailResult(false, GuardrailAction.Refuse,
                Reason: "no hits",
                Message: "I cannot answer that — the question does not appear in " +
                         "the provided sources (GAAP standards, XBRL tags, and " +
                         "SEC filings in this corpus).");
        }
        var top = hits.Max(h => h.Score);
        if (top < _options.MinRetrievalScore)
        {
            return new GuardrailResult(false, GuardrailAction.Refuse,
                Reason: $"top score {top:F3} < {_options.MinRetrievalScore}",
                Message: "I cannot answer that — the question does not appear in " +
                         "the provided sources. The closest match was a weak fit " +
                         $"(similarity {top:F2} < threshold {_options.MinRetrievalScore:F2}). " +
                         "Try rephrasing with specific ASC codes, XBRL tags, or " +
                         "SEC filing terms.");
        }
        return GuardrailResult.Allow;
    }

    private const string GroundednessWarning =
        "⚠ This answer does not cite any retrieved source. Treat it as " +
        "unverified — re-ask with more specific GAAP/SEC terms or switch to a " +
        "larger model.\n\n";

    public GuardrailResult CheckGroundedness(string answer, IReadOnlyList<Hit> hits)
    {
        if (string.IsNullOrEmpty(answer) || IsRefusal(answer))
            return GuardrailResult.Allow;
        if (hits.Count == 0)
            return GuardrailResult.Allow;
        if (CitationRegex().IsMatch(answer))
            return GuardrailResult.Allow;
        return new GuardrailResult(false, GuardrailAction.Warn,
            Reason: "no citations in answer",
            Message: GroundednessWarning);
    }
}
