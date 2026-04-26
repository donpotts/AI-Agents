using AccountingRag.Core.Models;
using AccountingRag.Shared;

namespace AccountingRag.Core.Abstractions;

/// <summary>
/// Top-level RAG orchestration: input check → retrieve → retrieval check →
/// LLM stream → groundedness check. Yields the same SSE event sequence the
/// Python server produces (sources first, then deltas, then done) so the
/// Blazor client and the Python web client can be wire-compatible.
/// </summary>
public interface IRagChatService
{
    IAsyncEnumerable<ChatChunk> StreamAsync(
        ChatRequest request, CancellationToken ct = default);
}
