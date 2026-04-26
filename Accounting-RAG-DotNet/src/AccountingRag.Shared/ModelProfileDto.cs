namespace AccountingRag.Shared;

/// <summary>
/// What the <c>GET /models</c> endpoint returns. The client populates the
/// model dropdown from this and uses <see cref="Default"/> as the initial
/// selection.
/// </summary>
public sealed record ModelsResponse(
    string Default,
    IReadOnlyList<ModelProfileDto> Models);

/// <summary>
/// Public-facing slice of a <c>ModelProfile</c> — only the fields the UI
/// needs. Internal tuning (system prompt, max_context_chars) stays server-side.
/// </summary>
public sealed record ModelProfileDto(
    string Key,
    string Label,
    string Description,
    int TopK,
    double Temperature);
