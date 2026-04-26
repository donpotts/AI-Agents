namespace AccountingRag.Shared;

/// <summary>
/// Discriminator for SSE events streamed by <c>/chat</c>.
/// Mirrors the Python server: <c>sources</c> first, then any number of
/// <c>delta</c> events, terminated by exactly one <c>done</c>.
/// </summary>
public enum ChatChunkType { Sources, Delta, Done }

/// <summary>
/// Single SSE event payload. The server emits one of three shapes:
///   <list type="bullet">
///     <item><c>Sources</c>: <see cref="Model"/> + <see cref="Sources"/> populated</item>
///     <item><c>Delta</c>:   <see cref="Text"/> populated with the next token chunk</item>
///     <item><c>Done</c>:    sentinel; client should finalize the bubble</item>
///   </list>
/// </summary>
public sealed record ChatChunk(
    ChatChunkType Type,
    string? Text = null,
    string? Model = null,
    int? TopK = null,
    IReadOnlyList<SourceDto>? Sources = null);

/// <summary>
/// Single retrieval hit shipped to the client. <see cref="Content"/> is the
/// full passage (the UI shows a 280-char preview with an expand toggle).
/// </summary>
public sealed record SourceDto(
    int N,
    double Score,
    string Id,
    string Content,
    SourceMetadataDto Metadata);

/// <summary>
/// Metadata fields the corpus carries. Optional everywhere — XBRL tags lack
/// company/date, SEC filings carry both, GAAP standards usually have title +
/// code.
/// </summary>
public sealed record SourceMetadataDto(
    string? Source,
    string? Type,
    string? Code,
    string? Title,
    string? Company,
    string? Date,
    string? Form,
    string? Period,
    int? FiscalYear);
