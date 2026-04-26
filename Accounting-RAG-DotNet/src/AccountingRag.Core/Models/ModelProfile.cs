namespace AccountingRag.Core.Models;

/// <summary>
/// Per-LLM retrieval + generation tuning. Direct port of the Python
/// <c>config.py::ModelProfile</c>. Smaller models get fewer/tighter passages
/// and a terser system prompt; larger models get more context and a fuller
/// CFO-grade prompt.
/// </summary>
/// <remarks>
/// New models should be added to <c>ModelProfileRegistry</c> rather than as
/// conditional branches elsewhere. The <see cref="OllamaTag"/> is the actual
/// tag passed to Ollama; <see cref="Key"/> is the stable identifier the API
/// + UI use to refer to a profile (typically the same as the tag).
/// </remarks>
public sealed record ModelProfile(
    string Key,
    string OllamaTag,
    string Label,
    string Description,
    int TopK,
    int MaxContextChars,
    double Temperature,
    int MaxTokens,
    string SystemPrompt);
