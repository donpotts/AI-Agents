using System.Diagnostics;
using System.Security.Claims;
using System.Text;
using System.Text.Json;
using System.Text.Json.Serialization;
using AccountingRag.Core.Abstractions;
using AccountingRag.Data.Entities;
using AccountingRag.Data.Persistence;
using AccountingRag.Shared;
using Microsoft.AspNetCore.Mvc;

namespace AccountingRag.Api.Endpoints;

public static class ChatEndpoints
{
    private static readonly JsonSerializerOptions SseJson = new()
    {
        PropertyNamingPolicy = JsonNamingPolicy.CamelCase,
        DefaultIgnoreCondition = JsonIgnoreCondition.WhenWritingNull,
        Converters = { new JsonStringEnumConverter(JsonNamingPolicy.CamelCase) },
    };

    public sealed record ChatRequestWithConversation(
        string Query,
        string? Model = null,
        IReadOnlyList<ChatHistoryMessage>? History = null,
        Guid? ConversationId = null);

    public static void MapChatEndpoints(this WebApplication app)
    {
        app.MapPost("/chat", async (
            [FromBody] ChatRequestWithConversation req,
            IRagChatService svc,
            ConversationStore conversations,
            AuditStore audits,
            HttpContext ctx,
            CancellationToken ct) =>
        {
            ctx.Response.ContentType = "text/event-stream";
            ctx.Response.Headers.CacheControl = "no-cache";
            // Disable proxy buffering — same as Caddy `flush_interval -1`.
            ctx.Response.Headers["X-Accel-Buffering"] = "no";

            var userId = ctx.User.FindFirstValue(ClaimTypes.NameIdentifier);
            var sw = Stopwatch.StartNew();

            // Track stream state so we can write audit + persistence after.
            string? modelKey = null;
            int topK = 0;
            double topScore = 0;
            var citedSourcesByN = new Dictionary<int, SourceDto>();
            var allSourcesByN = new Dictionary<int, SourceDto>();
            var assembled = new StringBuilder();

            var inner = new ChatRequest(req.Query, req.Model, req.History);

            await foreach (var chunk in svc.StreamAsync(inner, ct))
            {
                if (chunk.Type == ChatChunkType.Sources)
                {
                    modelKey = chunk.Model;
                    topK = chunk.TopK ?? 0;
                    if (chunk.Sources is not null)
                    {
                        foreach (var s in chunk.Sources) allSourcesByN[s.N] = s;
                        topScore = chunk.Sources.Count > 0 ? chunk.Sources.Max(s => s.Score) : 0;
                    }
                }
                else if (chunk.Type == ChatChunkType.Delta && !string.IsNullOrEmpty(chunk.Text))
                {
                    assembled.Append(chunk.Text);
                }

                var json = JsonSerializer.Serialize(chunk, SseJson);
                var bytes = Encoding.UTF8.GetBytes($"data: {json}\n\n");
                await ctx.Response.Body.WriteAsync(bytes, ct);
                await ctx.Response.Body.FlushAsync(ct);
            }

            sw.Stop();

            // ----- Post-stream: figure out cited set + persist -------------
            var answer = assembled.ToString();
            var citedNums = ExtractCitedNumbers(answer);
            foreach (var n in citedNums)
                if (allSourcesByN.TryGetValue(n, out var s)) citedSourcesByN[n] = s;

            var cited = citedSourcesByN.Values.OrderBy(s => s.N).ToArray();
            var refused = answer.Length == 0 || (citedNums.Count == 0 && IsRefusalLike(answer));

            // Persist conversation + turns when authenticated AND not a refusal-only turn.
            Conversation? convo = null;
            if (userId is not null && !refused && answer.Length > 0)
            {
                try
                {
                    convo = await conversations.EnsureConversationAsync(req.ConversationId, userId, req.Query, ct);
                    await conversations.SaveTurnsAsync(convo, req.Query, answer, cited, modelKey ?? "", ct);
                }
                catch
                {
                    // Persistence is best-effort — never fail the response over it.
                }
            }

            // Always write audit, even for refusals + anonymous calls.
            try
            {
                await audits.LogAsync(new AuditEntry
                {
                    ConversationId = convo?.Id,
                    UserId = userId,
                    ModelKey = modelKey ?? "",
                    Query = req.Query ?? "",
                    QueryChars = req.Query?.Length ?? 0,
                    TopK = topK,
                    TopScore = topScore,
                    Refused = refused,
                    RefusalReason = refused
                        ? (allSourcesByN.Count == 0 ? "retrieval-no-hits"
                            : (topScore < 0.35 ? "retrieval-below-threshold"
                                : (citedNums.Count == 0 ? "model-refusal" : "unknown")))
                        : null,
                    AnswerChars = answer.Length,
                    CitationCount = citedNums.Count,
                    LatencyMs = (int)sw.ElapsedMilliseconds,
                }, cited, ct);
            }
            catch
            {
                // Audit write is best-effort.
            }
        })
        .RequireAuthorization()
        .WithName("Chat")
        .WithSummary("RAG chat — SSE stream of sources, deltas, done");
    }

    private static HashSet<int> ExtractCitedNumbers(string answer)
    {
        var result = new HashSet<int>();
        if (string.IsNullOrEmpty(answer)) return result;
        var s = answer.AsSpan();
        for (var i = 0; i < s.Length - 2; i++)
        {
            if (s[i] != '[' || s[i + 1] != '#') continue;
            var j = i + 2;
            while (j < s.Length && char.IsDigit(s[j])) j++;
            if (j > i + 2 && j < s.Length && s[j] == ']'
                && int.TryParse(s.Slice(i + 2, j - (i + 2)), out var n))
            {
                result.Add(n);
                i = j;
            }
        }
        return result;
    }

    private static readonly string[] RefusalMarkers =
    [
        "not in the provided sources", "not in the provided context",
        "do not contain", "does not contain",
        "cannot answer", "can't answer", "unable to answer",
        "no information", "not found in the context",
        "not available in the", "out of scope",
        "question does not appear in the provided sources",
        "i cannot find",
    ];

    private static bool IsRefusalLike(string text)
    {
        if (string.IsNullOrWhiteSpace(text)) return true;
        var low = text.ToLowerInvariant();
        return RefusalMarkers.Any(low.Contains);
    }
}
