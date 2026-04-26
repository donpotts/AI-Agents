using System.Diagnostics;
using AccountingRag.Core.Abstractions;
using AccountingRag.Shared;
using Microsoft.Extensions.DependencyInjection;
using Spectre.Console;

namespace AccountingRag.Eval;

public sealed record EvalScore(
    string Id,
    string Question,
    bool ShouldAnswer,
    bool RetrievalHit,
    double TermsFound,
    bool Refused,
    bool RefusalCorrect,
    int AnswerChars,
    int LatencyMs,
    string Answer,
    IReadOnlyList<EvalSourceTrace> TopSources);

public sealed record EvalSourceTrace(
    int N, double Score, string? Id, string? Code, string? Company, string? Title);

public sealed record EvalSummary(
    string Model,
    int Total,
    int NAnswer,
    int NRefusal,
    double RetrievalHitRate,
    double TermCoverage,
    double? RefusalAccuracy,
    double ElapsedSeconds,
    IReadOnlyList<EvalScore> Results);

/// <summary>
/// Orchestrates a single-model eval pass. Calls
/// <see cref="IRagChatService"/>.StreamAsync directly (in-process) so we
/// don't need the API host running. Score semantics match the Python harness.
/// </summary>
public static class EvalRunner
{
    public static async Task<EvalSummary> RunAsync(
        IServiceProvider rootServices, string modelKey, IReadOnlyList<EvalQuestion> questions)
    {
        var sw = Stopwatch.StartNew();
        var results = new List<EvalScore>(questions.Count);
        var index = 0;

        foreach (var q in questions)
        {
            index++;
            AnsiConsole.Markup($"  [grey][[{index,2}/{questions.Count}]][/] {q.Id,-32}  ");

            // Per-question scope keeps DbContext and retriever short-lived.
            using var scope = rootServices.CreateScope();
            var rag = scope.ServiceProvider.GetRequiredService<IRagChatService>();

            EvalScore score;
            try
            {
                score = await ScoreOneAsync(rag, modelKey, q);
            }
            catch (Exception ex)
            {
                AnsiConsole.MarkupLine($"[red]ERROR[/]: {ex.Message}");
                continue;
            }

            var marks =
                (score.RetrievalHit ? "R" : "-") +
                (score.TermsFound >= 0.5 ? "T" : "-") +
                (score.RefusalCorrect ? "F" : "x");
            var color = score is { RefusalCorrect: true, RetrievalHit: true } ? "green" : "yellow";
            AnsiConsole.MarkupLine($"[{color}]\\[{marks}][/]  refused=[grey]{score.Refused}[/]  terms={score.TermsFound:F2}  {score.LatencyMs} ms");
            results.Add(score);
        }

        sw.Stop();
        return Summarize(modelKey, results, sw.Elapsed.TotalSeconds);
    }

    private static async Task<EvalScore> ScoreOneAsync(
        IRagChatService rag, string modelKey, EvalQuestion q)
    {
        var sw = Stopwatch.StartNew();
        var sources = new List<SourceDto>();
        var assembled = new System.Text.StringBuilder();

        await foreach (var chunk in rag.StreamAsync(new ChatRequest(q.Question, modelKey)))
        {
            if (chunk.Type == ChatChunkType.Sources && chunk.Sources is not null)
                sources.AddRange(chunk.Sources);
            else if (chunk.Type == ChatChunkType.Delta && chunk.Text is not null)
                assembled.Append(chunk.Text);
        }
        sw.Stop();

        var answer = assembled.ToString();
        var hit = HitsCoverExpected(sources, q.ExpectedSources);
        var terms = TermFraction(answer, q.ExpectedTerms);
        var refused = IsRefusal(answer);
        var refusalCorrect = q.ShouldAnswer ? !refused : refused;

        return new EvalScore(
            Id: q.Id,
            Question: q.Question,
            ShouldAnswer: q.ShouldAnswer,
            RetrievalHit: hit,
            TermsFound: terms,
            Refused: refused,
            RefusalCorrect: refusalCorrect,
            AnswerChars: answer.Length,
            LatencyMs: (int)sw.ElapsedMilliseconds,
            Answer: answer,
            TopSources: sources.Take(8).Select(s => new EvalSourceTrace(
                s.N, s.Score, s.Metadata.Source, s.Metadata.Code, s.Metadata.Company, s.Metadata.Title))
                .ToList());
    }

    private static EvalSummary Summarize(string modelKey, List<EvalScore> results, double elapsed)
    {
        var ans = results.Where(r => r.ShouldAnswer).ToList();
        var ref_ = results.Where(r => !r.ShouldAnswer).ToList();
        var retrieval = ans.Count > 0 ? ans.Average(r => r.RetrievalHit ? 1.0 : 0.0) : 0;
        var terms = ans.Count > 0 ? ans.Average(r => r.TermsFound) : 0;
        double? refusal = ref_.Count > 0
            ? ref_.Average(r => r.RefusalCorrect ? 1.0 : 0.0)
            : null;

        return new EvalSummary(
            Model: modelKey,
            Total: results.Count,
            NAnswer: ans.Count,
            NRefusal: ref_.Count,
            RetrievalHitRate: Math.Round(retrieval, 3),
            TermCoverage: Math.Round(terms, 3),
            RefusalAccuracy: refusal.HasValue ? Math.Round(refusal.Value, 3) : null,
            ElapsedSeconds: Math.Round(elapsed, 1),
            Results: results);
    }

    // ---- scorers ---------------------------------------------------------
    private static bool HitsCoverExpected(IReadOnlyList<SourceDto> hits, IReadOnlyList<string>? expected)
    {
        if (expected is null || expected.Count == 0) return true;
        var haystacks = hits.Select(h => string.Join(" | ", new[] {
            h.Id, h.Metadata.Code, h.Metadata.Title, h.Metadata.Company,
            h.Metadata.Source, (h.Content ?? "")[..Math.Min(400, (h.Content ?? "").Length)],
        }.Where(x => !string.IsNullOrEmpty(x))).ToLowerInvariant()).ToArray();
        return expected.Any(e => haystacks.Any(h => h.Contains(e.ToLowerInvariant())));
    }

    private static double TermFraction(string text, IReadOnlyList<string>? expected)
    {
        if (expected is null || expected.Count == 0) return 1.0;
        var low = text.ToLowerInvariant();
        var found = expected.Count(t => low.Contains(t.ToLowerInvariant()));
        return (double)found / expected.Count;
    }

    private static readonly string[] RefusalMarkers =
    [
        "not in the provided sources", "not in the provided context",
        "do not contain", "does not contain",
        "cannot answer", "can't answer", "unable to answer",
        "no information", "not found in the context",
        "not available in the", "out of scope",
        "question does not appear in the provided sources",
        "i cannot find",
    ];

    private static bool IsRefusal(string text)
    {
        if (string.IsNullOrWhiteSpace(text)) return true;
        var low = text.ToLowerInvariant();
        return RefusalMarkers.Any(low.Contains);
    }
}
