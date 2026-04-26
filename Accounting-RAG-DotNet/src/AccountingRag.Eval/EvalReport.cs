using System.Text.Json;
using Spectre.Console;

namespace AccountingRag.Eval;

public static class EvalReport
{
    private static readonly JsonSerializerOptions Json = new(JsonSerializerDefaults.Web)
    {
        WriteIndented = true,
    };

    public static void Print(EvalSummary s)
    {
        AnsiConsole.MarkupLine($"  retrieval hit rate : [yellow]{s.RetrievalHitRate:F3}[/]");
        AnsiConsole.MarkupLine($"  term coverage      : [yellow]{s.TermCoverage:F3}[/]");
        AnsiConsole.MarkupLine($"  refusal accuracy   : [yellow]{(s.RefusalAccuracy?.ToString("F3") ?? "-")}[/]");
        AnsiConsole.MarkupLine($"  elapsed            : [yellow]{s.ElapsedSeconds:F1}s[/]");
    }

    public static async Task<string> WriteAsync(EvalSummary s, string outDir)
    {
        Directory.CreateDirectory(outDir);
        var ts = DateTime.UtcNow.ToString("yyyyMMddTHHmmssZ");
        var safe = s.Model.Replace(":", "_").Replace("/", "_");
        var path = Path.Combine(outDir, $"{safe}-{ts}.json");
        await using var f = File.Create(path);
        await JsonSerializer.SerializeAsync(f, s, Json);
        return path;
    }
}
