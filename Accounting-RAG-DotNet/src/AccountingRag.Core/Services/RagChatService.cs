using System.Runtime.CompilerServices;
using AccountingRag.Core.Abstractions;
using AccountingRag.Core.Models;
using AccountingRag.Shared;
using Microsoft.Extensions.AI;
using Microsoft.Extensions.Logging;

namespace AccountingRag.Core.Services;

/// <summary>
/// Top-level RAG orchestrator. Mirrors the Python <c>rag.py::stream</c>:
///
///   1. <c>CheckInput</c> guardrail — if it refuses, emit refusal delta + done
///   2. Retrieve top-k via <see cref="IRetriever"/>
///   3. <c>CheckRetrieval</c> guardrail — if it refuses, emit hits + refusal + done
///   4. Stream LLM tokens via <see cref="IChatClient"/>
///   5. <c>CheckGroundedness</c> guardrail — append ⚠ warning if no citations
/// </summary>
public sealed class RagChatService(
    IRetriever retriever,
    IChatClient chat,
    IGuardrails guardrails,
    ModelProfileRegistry profiles,
    ILogger<RagChatService> log) : IRagChatService
{
    /// <summary>Cap prior turns to keep prompts bounded. Matches Python MAX_HISTORY_TURNS.</summary>
    public const int MaxHistoryTurns = 6;

    public async IAsyncEnumerable<ChatChunk> StreamAsync(
        ChatRequest request, [EnumeratorCancellation] CancellationToken ct = default)
    {
        var profile = profiles.Get(request.Model);

        // ---- 1. Input guardrail ------------------------------------------
        var inGate = guardrails.CheckInput(request.Query);
        if (!inGate.Passed)
        {
            yield return SourcesEvent(profile, []);
            if (!string.IsNullOrEmpty(inGate.Message))
                yield return new ChatChunk(ChatChunkType.Delta, inGate.Message);
            yield return new ChatChunk(ChatChunkType.Done);
            yield break;
        }

        // ---- 2. Retrieve --------------------------------------------------
        var hits = await retriever.SearchAsync(request.Query, profile.TopK, ct);
        yield return SourcesEvent(profile, hits);

        // ---- 3. Retrieval guardrail --------------------------------------
        var retGate = guardrails.CheckRetrieval(hits);
        if (!retGate.Passed)
        {
            if (!string.IsNullOrEmpty(retGate.Message))
                yield return new ChatChunk(ChatChunkType.Delta, retGate.Message);
            yield return new ChatChunk(ChatChunkType.Done);
            yield break;
        }

        // ---- 4. Stream LLM ------------------------------------------------
        var messages = BuildMessages(request, profile, hits);
        var options = new ChatOptions
        {
            Temperature = (float)profile.Temperature,
            MaxOutputTokens = profile.MaxTokens,
            ModelId = profile.OllamaTag,
        };

        var assembled = new System.Text.StringBuilder();
        // GetStreamingResponseAsync returns synchronously and shouldn't throw
        // here — exceptions surface during iteration. We pre-create the
        // async-enumerable so the try/catch can wrap MoveNextAsync below.
        var updates = chat.GetStreamingResponseAsync(messages, options, ct);

        await foreach (var (text, errorMsg) in SafelyEnumerate(updates, log).WithCancellation(ct))
        {
            if (errorMsg is not null)
            {
                yield return new ChatChunk(ChatChunkType.Delta, errorMsg);
                yield return new ChatChunk(ChatChunkType.Done);
                yield break;
            }
            if (string.IsNullOrEmpty(text)) continue;
            assembled.Append(text);
            yield return new ChatChunk(ChatChunkType.Delta, text);
        }

        // ---- 5. Groundedness ---------------------------------------------
        var grGate = guardrails.CheckGroundedness(assembled.ToString(), hits);
        if (!grGate.Passed && !string.IsNullOrEmpty(grGate.Message))
            yield return new ChatChunk(ChatChunkType.Delta, "\n\n" + grGate.Message);

        yield return new ChatChunk(ChatChunkType.Done);
    }

    // -- helpers --------------------------------------------------------------

    /// <summary>
    /// Wraps the streaming enumerable so we can catch exceptions in the
    /// non-iterator caller. Yields <c>(text, null)</c> on success and a
    /// single <c>(null, errorMsg)</c> on failure before completing.
    /// </summary>
    private static async IAsyncEnumerable<(string? Text, string? ErrorMsg)> SafelyEnumerate(
        IAsyncEnumerable<ChatResponseUpdate> source,
        ILogger log,
        [EnumeratorCancellation] CancellationToken ct = default)
    {
        IAsyncEnumerator<ChatResponseUpdate>? e = null;
        string? startError = null;
        try { e = source.GetAsyncEnumerator(ct); }
        catch (Exception ex)
        {
            log.LogError(ex, "Failed to start LLM stream");
            startError = "Sorry — the language model is unavailable right now.";
        }
        if (startError is not null || e is null)
        {
            yield return (null, startError ?? "LLM stream failed to start.");
            yield break;
        }

        try
        {
            while (true)
            {
                bool moved;
                string? errorMsg = null;
                try
                {
                    moved = await e.MoveNextAsync();
                }
                catch (OperationCanceledException) { throw; }
                catch (Exception ex)
                {
                    log.LogError(ex, "LLM stream errored mid-iteration");
                    moved = false;
                    errorMsg = "Sorry — the language model dropped the connection.";
                }

                if (errorMsg is not null) { yield return (null, errorMsg); yield break; }
                if (!moved) yield break;
                yield return (e.Current.Text, null);
            }
        }
        finally
        {
            await e.DisposeAsync();
        }
    }

    private static ChatChunk SourcesEvent(ModelProfile profile, IReadOnlyList<Hit> hits)
    {
        var sources = hits.Select((h, i) => new SourceDto(
            N: i + 1,
            Score: h.Score,
            Id: h.Id,
            Content: h.Content,
            Metadata: new SourceMetadataDto(
                Source: h.Metadata.GetValueOrDefault("source"),
                Type: h.Metadata.GetValueOrDefault("type"),
                Code: h.Metadata.GetValueOrDefault("code"),
                Title: h.Metadata.GetValueOrDefault("title"),
                Company: h.Metadata.GetValueOrDefault("company"),
                Date: h.Metadata.GetValueOrDefault("date"),
                Form: h.Metadata.GetValueOrDefault("form"),
                Period: h.Metadata.GetValueOrDefault("period"),
                FiscalYear: int.TryParse(h.Metadata.GetValueOrDefault("fiscal_year"), out var fy) ? fy : null)))
            .ToList();

        return new ChatChunk(
            Type: ChatChunkType.Sources,
            Model: profile.Key,
            TopK: profile.TopK,
            Sources: sources);
    }

    private static IList<ChatMessage> BuildMessages(
        ChatRequest req, ModelProfile profile, IReadOnlyList<Hit> hits)
    {
        var context = FormatContext(hits, profile.MaxContextChars);
        var userMsg = $"Retrieved context:\n\n{context}\n\n---\nQuestion: {req.Query}";

        var msgs = new List<ChatMessage>
        {
            new(ChatRole.System, profile.SystemPrompt),
        };

        // Cap history to last 2*MaxHistoryTurns and only include valid turns.
        if (req.History is { Count: > 0 } h)
        {
            var trimmed = h
                .Where(m => m.Role is "user" or "assistant" && !string.IsNullOrEmpty(m.Content))
                .TakeLast(2 * MaxHistoryTurns);
            foreach (var m in trimmed)
                msgs.Add(new ChatMessage(
                    m.Role == "user" ? ChatRole.User : ChatRole.Assistant,
                    m.Content));
        }

        msgs.Add(new ChatMessage(ChatRole.User, userMsg));
        return msgs;
    }

    private static string FormatContext(IReadOnlyList<Hit> hits, int maxChars)
    {
        if (hits.Count == 0) return "(no retrieved passages)";
        var lines = new List<string>(hits.Count);
        for (var i = 0; i < hits.Count; i++)
        {
            var h = hits[i];
            var bits = new[] {
                h.Metadata.GetValueOrDefault("source"),
                h.Metadata.GetValueOrDefault("code") ?? h.Metadata.GetValueOrDefault("title"),
                h.Metadata.GetValueOrDefault("company"),
                h.Metadata.GetValueOrDefault("date"),
            }.Where(s => !string.IsNullOrEmpty(s));
            var tag = string.Join(" · ", bits);
            var body = h.Content?.Trim() ?? "";
            if (body.Length > maxChars) body = body[..maxChars].TrimEnd() + "…";
            lines.Add($"[#{i + 1}] {tag}\n{body}");
        }
        return string.Join("\n\n", lines);
    }
}
