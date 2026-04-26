using AccountingRag.Core.Abstractions;
using AccountingRag.Core.Models;
using AccountingRag.Core.Services;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.AI;
using Microsoft.Extensions.Logging;
using Pgvector;

namespace AccountingRag.Data.Retrieval;

/// <summary>
/// Postgres + pgvector implementation of <see cref="IRetriever"/>.
///
/// Embeds the query via <see cref="IEmbeddingGenerator{TInput,TEmbedding}"/>
/// (Ollama mxbai-embed-large), runs cosine-distance search via the pgvector
/// <c>&lt;=&gt;</c> operator (raw SQL through EF's <c>SqlQuery&lt;T&gt;</c>),
/// then applies the same low-value filter + over-fetch strategy as
/// <c>rag.py::Retriever.search</c>.
/// </summary>
public sealed class PgVectorRetriever(
    AccountingRagDbContext db,
    IEmbeddingGenerator<string, Embedding<float>> embedder,
    ILogger<PgVectorRetriever> log) : IRetriever
{
    /// <summary>Multiplier on requested k so we can filter out low-value passages and still hit k.</summary>
    public const int OverFetch = 6;
    public const int MaxFetch = 60;

    /// <summary>Row shape returned by the raw SQL query.</summary>
    private sealed record SearchRow(
        long row, string external_id, string content,
        string? type, string? source, string? code, string? title,
        string? company, string? date, string? form, string? period,
        int? fiscal_year, double distance);

    public async Task<IReadOnlyList<Hit>> SearchAsync(
        string query, int k, CancellationToken ct = default)
    {
        var fetchK = Math.Min(Math.Max(k * OverFetch, 20), MaxFetch);

        var embedding = await embedder.GenerateAsync([query], cancellationToken: ct);
        var queryVec = new Vector(embedding[0].Vector);

        var rows = await db.Database
            .SqlQuery<SearchRow>($@"
                SELECT row, external_id, content,
                       type, source, code, title,
                       company, date, form, period, fiscal_year,
                       (embedding <=> {queryVec})::double precision AS distance
                  FROM documents
                 WHERE embedding IS NOT NULL
                 ORDER BY embedding <=> {queryVec}
                 LIMIT {fetchK}
            ")
            .ToListAsync(ct);

        var hits = new List<Hit>(k);
        foreach (var r in rows)
        {
            if (PassageQuality.IsLowValue(r.content)) continue;

            var meta = new Dictionary<string, string?>(StringComparer.Ordinal)
            {
                ["type"] = r.type,
                ["source"] = r.source,
                ["code"] = r.code,
                ["title"] = r.title,
                ["company"] = r.company,
                ["date"] = r.date,
                ["form"] = r.form,
                ["period"] = r.period,
                ["fiscal_year"] = r.fiscal_year?.ToString(),
            };

            // Cosine distance ∈ [0, 2]; similarity = 1 - distance ∈ [-1, 1].
            // Normalized embeddings put on-topic passages around 0.55–0.85.
            hits.Add(new Hit(
                Row: r.row,
                Score: 1.0 - r.distance,
                Id: r.external_id,
                Content: r.content ?? string.Empty,
                Metadata: meta));

            if (hits.Count >= k) break;
        }

        log.LogDebug("Retrieved {Hits}/{FetchK} hits (k={K}) for query of {QueryLen} chars",
            hits.Count, fetchK, k, query.Length);
        return hits;
    }
}
