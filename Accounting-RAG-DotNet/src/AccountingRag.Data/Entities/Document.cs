using Pgvector;

namespace AccountingRag.Data.Entities;

/// <summary>
/// One indexed passage from the ASC corpus. Maps 1:1 to a row in the
/// <c>documents</c> table; the vector column uses pgvector + HNSW.
/// Embedding dimensionality is fixed to 1024 (mxbai-embed-large).
/// </summary>
public sealed class Document
{
    /// <summary>Source-corpus row index (0..470_150 for the ASC dataset).</summary>
    public long Row { get; set; }

    /// <summary>Stable identifier from the corpus (<c>asc_606</c>, <c>us-gaap:Assets</c>, ...).</summary>
    public string ExternalId { get; set; } = "";

    /// <summary>Full passage text. Mirrors the JSONL <c>content</c> field.</summary>
    public string Content { get; set; } = "";

    /// <summary><c>standard</c>, <c>tag</c>, <c>financial_data</c>, ...</summary>
    public string? Type { get; set; }

    /// <summary><c>GAAP_STANDARD</c>, <c>XBRL</c>, <c>SEC_FILING</c>, ...</summary>
    public string? Source { get; set; }

    public string? Code { get; set; }
    public string? Title { get; set; }
    public string? Company { get; set; }
    public string? Date { get; set; }
    public string? Form { get; set; }
    public string? Period { get; set; }
    public int? FiscalYear { get; set; }

    /// <summary>1024-d embedding from mxbai-embed-large (cosine on normalized vectors).</summary>
    public Vector? Embedding { get; set; }
}
