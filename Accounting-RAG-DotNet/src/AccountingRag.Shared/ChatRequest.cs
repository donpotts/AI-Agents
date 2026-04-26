namespace AccountingRag.Shared;

/// <summary>
/// Single user/assistant turn in the conversation history.
/// Mirrors the Python app's <c>{role, content}</c> shape.
/// </summary>
public sealed record ChatHistoryMessage(string Role, string Content);

/// <summary>
/// Request payload posted to <c>POST /chat</c>. The server is stateless w.r.t.
/// conversation — the client maintains <see cref="History"/> and replays it
/// each turn (capped server-side).
/// </summary>
public sealed record ChatRequest(
    string Query,
    string? Model = null,
    IReadOnlyList<ChatHistoryMessage>? History = null);
