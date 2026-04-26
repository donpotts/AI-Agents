namespace AccountingRag.Data.Entities;

/// <summary>
/// A persistent chat session. One per logged-in user thread of dialogue.
/// </summary>
public sealed class Conversation
{
    public Guid Id { get; set; } = Guid.NewGuid();
    public string? UserId { get; set; }            // FK -> AppUser.Id (nullable for anonymous fallback)
    public string Title { get; set; } = "Untitled";
    public DateTime CreatedAt { get; set; } = DateTime.UtcNow;
    public DateTime UpdatedAt { get; set; } = DateTime.UtcNow;

    public List<ConversationTurn> Turns { get; set; } = new();
}

/// <summary>
/// One user/assistant message inside a conversation. <see cref="SourcesJson"/>
/// stores the cited source list as compact JSON so the UI can re-render
/// citations on reload without re-running retrieval.
/// </summary>
public sealed class ConversationTurn
{
    public long Id { get; set; }
    public Guid ConversationId { get; set; }
    public string Role { get; set; } = "user";     // "user" | "assistant"
    public string Content { get; set; } = "";
    public string? ModelKey { get; set; }
    public string? SourcesJson { get; set; }       // jsonb of cited SourceDto[]
    public DateTime CreatedAt { get; set; } = DateTime.UtcNow;

    public Conversation? Conversation { get; set; }
}
