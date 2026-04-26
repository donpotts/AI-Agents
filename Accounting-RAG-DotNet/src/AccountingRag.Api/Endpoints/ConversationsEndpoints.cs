using System.Security.Claims;
using AccountingRag.Data;
using Microsoft.EntityFrameworkCore;

namespace AccountingRag.Api.Endpoints;

public sealed record ConversationListItem(
    Guid Id, string Title, DateTime UpdatedAt, int TurnCount);

public sealed record ConversationDetail(
    Guid Id, string Title, DateTime CreatedAt, DateTime UpdatedAt,
    IReadOnlyList<ConversationDetailTurn> Turns);

public sealed record ConversationDetailTurn(
    long Id, string Role, string Content,
    string? ModelKey, string? SourcesJson, DateTime CreatedAt);

public static class ConversationsEndpoints
{
    public static void MapConversationsEndpoints(this WebApplication app)
    {
        var grp = app.MapGroup("/conversations").RequireAuthorization();

        grp.MapGet("", async (HttpContext ctx, AccountingRagDbContext db, CancellationToken ct) =>
        {
            var userId = ctx.User.FindFirstValue(ClaimTypes.NameIdentifier);
            var rows = await db.Conversations
                .AsNoTracking()
                .Where(c => c.UserId == userId)
                .OrderByDescending(c => c.UpdatedAt)
                .Select(c => new ConversationListItem(
                    c.Id, c.Title, c.UpdatedAt, c.Turns.Count))
                .Take(100)
                .ToListAsync(ct);
            return Results.Json(rows);
        });

        grp.MapGet("{id:guid}", async (Guid id, HttpContext ctx,
            AccountingRagDbContext db, CancellationToken ct) =>
        {
            var userId = ctx.User.FindFirstValue(ClaimTypes.NameIdentifier);
            var c = await db.Conversations
                .AsNoTracking()
                .Include(x => x.Turns.OrderBy(t => t.CreatedAt))
                .FirstOrDefaultAsync(x => x.Id == id && x.UserId == userId, ct);
            if (c is null) return Results.NotFound();
            return Results.Json(new ConversationDetail(
                c.Id, c.Title, c.CreatedAt, c.UpdatedAt,
                c.Turns.Select(t => new ConversationDetailTurn(
                    t.Id, t.Role, t.Content, t.ModelKey, t.SourcesJson, t.CreatedAt))
                    .ToList()));
        });

        grp.MapDelete("{id:guid}", async (Guid id, HttpContext ctx,
            AccountingRagDbContext db, CancellationToken ct) =>
        {
            var userId = ctx.User.FindFirstValue(ClaimTypes.NameIdentifier);
            var c = await db.Conversations.FirstOrDefaultAsync(
                x => x.Id == id && x.UserId == userId, ct);
            if (c is null) return Results.NotFound();
            db.Conversations.Remove(c);
            await db.SaveChangesAsync(ct);
            return Results.NoContent();
        });
    }
}
