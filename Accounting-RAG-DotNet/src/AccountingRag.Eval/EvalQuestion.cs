using System.Text.Json;
using System.Text.Json.Serialization;

namespace AccountingRag.Eval;

/// <summary>
/// Single eval row. Same shape as the Python <c>eval/questions.jsonl</c> so
/// both backends score identically against the same canon.
/// </summary>
public sealed record EvalQuestion(
    [property: JsonPropertyName("id")]               string Id,
    [property: JsonPropertyName("question")]         string Question,
    [property: JsonPropertyName("expected_sources")] IReadOnlyList<string>? ExpectedSources,
    [property: JsonPropertyName("expected_terms")]   IReadOnlyList<string>? ExpectedTerms,
    [property: JsonPropertyName("should_answer")]    bool ShouldAnswer = true,
    [property: JsonPropertyName("notes")]            string? Notes = null)
{
    public static async Task<List<EvalQuestion>> LoadAsync(string path, int? limit)
    {
        var rows = new List<EvalQuestion>();
        var opts = new JsonSerializerOptions(JsonSerializerDefaults.Web);
        await foreach (var line in File.ReadLinesAsync(path))
        {
            var s = line.Trim();
            if (s.Length == 0) continue;
            var q = JsonSerializer.Deserialize<EvalQuestion>(s, opts);
            if (q is not null) rows.Add(q);
            if (limit is { } cap && rows.Count >= cap) break;
        }
        return rows;
    }
}
