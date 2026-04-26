using AccountingRag.Core.Models;

namespace AccountingRag.Core.Abstractions;

/// <summary>
/// Pluggable similarity-search backend. The default implementation uses
/// Postgres + pgvector + HNSW; tests use an in-memory fake.
/// </summary>
public interface IRetriever
{
    /// <summary>
    /// Embed the query, search the index, filter low-value passages, return
    /// up to <paramref name="k"/> hits ordered by similarity descending.
    /// </summary>
    Task<IReadOnlyList<Hit>> SearchAsync(
        string query, int k, CancellationToken ct = default);
}
