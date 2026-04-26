namespace AccountingRag.Data.Entities;

/// <summary>
/// One row per chat call. Lets you answer "who asked what, when, with what
/// retrieved sources, did we refuse" without replaying server logs — the
/// answer to a regulator/audit-committee request.
/// </summary>
public sealed class AuditEntry
{
    public long Id { get; set; }
    public Guid? ConversationId { get; set; }
    public string? UserId { get; set; }            // nullable so anonymous calls still log
    public DateTime CreatedAt { get; set; } = DateTime.UtcNow;

    public string ModelKey { get; set; } = "";
    public string Query { get; set; } = "";
    public int QueryChars { get; set; }
    public int TopK { get; set; }
    public double TopScore { get; set; }            // best-cosine of retrieved hits (0 if none)
    public bool Refused { get; set; }               // true if guardrail or model refused
    public string? RefusalReason { get; set; }      // input/retrieval/model/groundedness
    public int AnswerChars { get; set; }
    public int CitationCount { get; set; }
    public int LatencyMs { get; set; }
    public string? CitedSourceIdsJson { get; set; } // compact `[#N -> external_id]` map
}
