namespace AccountingRag.Core.Models;

/// <summary>
/// A single retrieval hit returned by <c>IRetriever</c>. Internal counterpart
/// to the public <see cref="AccountingRag.Shared.SourceDto"/>: keeps the same
/// shape but lives behind the API boundary so the API layer can rehydrate
/// metadata into the public DTO.
/// </summary>
/// <param name="Row">The corpus row index this passage came from.</param>
/// <param name="Score">Cosine similarity (HNSW). Higher = closer.</param>
/// <param name="Id">Stable corpus identifier (e.g. <c>asc_606</c>, <c>us-gaap:Assets</c>).</param>
/// <param name="Content">Full passage text (no truncation).</param>
/// <param name="Metadata">Free-form metadata dict (source, code, title, ...).</param>
public sealed record Hit(
    long Row,
    double Score,
    string Id,
    string Content,
    IReadOnlyDictionary<string, string?> Metadata);
