using System.Text.Json;
using AccountingRag.Data.Entities;
using AccountingRag.Shared;
using Microsoft.EntityFrameworkCore;

namespace AccountingRag.Data.Persistence;

/// <summary>
/// Writes conversation turns + audit entries to Postgres. Called from the
/// chat endpoint AFTER the SSE stream has finished, so DB latency never
/// blocks token delivery.
/// </summary>
public sealed class ConversationStore(AccountingRagDbContext db)
{
    public async Task<Conversation> EnsureConversationAsync(
        Guid? id, string? userId, string firstUserQuery, CancellationToken ct = default)
    {
        if (id is { } cid)
        {
            var existing = await db.Conversations.FirstOrDefaultAsync(c => c.Id == cid, ct);
            if (existing is not null) return existing;
        }
        var conv = new Conversation
        {
            UserId = userId,
            Title = TitleFrom(firstUserQuery),
        };
        db.Conversations.Add(conv);
        await db.SaveChangesAsync(ct);
        return conv;
    }

    public async Task SaveTurnsAsync(
        Conversation conv, string userQuery, string assistantAnswer,
        IEnumerable<SourceDto> citedSources, string modelKey,
        CancellationToken ct = default)
    {
        var sourcesJson = JsonSerializer.Serialize(citedSources,
            new JsonSerializerOptions(JsonSerializerDefaults.Web));

        db.ConversationTurns.AddRange(
            new ConversationTurn
            {
                ConversationId = conv.Id,
                Role = "user",
                Content = userQuery,
                ModelKey = modelKey,
            },
            new ConversationTurn
            {
                ConversationId = conv.Id,
                Role = "assistant",
                Content = assistantAnswer,
                ModelKey = modelKey,
                SourcesJson = sourcesJson,
            });
        conv.UpdatedAt = DateTime.UtcNow;
        await db.SaveChangesAsync(ct);
    }

    private static string TitleFrom(string s)
    {
        s = (s ?? "").Trim();
        if (s.Length == 0) return "Untitled";
        return s.Length > 80 ? s[..80] + "…" : s;
    }
}
