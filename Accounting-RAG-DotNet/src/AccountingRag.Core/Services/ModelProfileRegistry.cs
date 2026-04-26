using AccountingRag.Core.Models;
using Microsoft.Extensions.Options;

namespace AccountingRag.Core.Services;

public sealed class ModelProfileOptions
{
    /// <summary>If set, prepends a profile pointing at the fine-tuned GAAP model.</summary>
    public string? OllamaFinetunedModel { get; set; }

    /// <summary>Override the auto-picked default. Empty falls back to the fine-tune slot or e4b.</summary>
    public string? DefaultModel { get; set; }
}

/// <summary>
/// Static + env-driven catalog of <see cref="ModelProfile"/>s. Keys are the
/// real Ollama tags (<c>gemma4:e2b</c>, <c>gemma4:e4b</c>, <c>gemma4:26b</c>,
/// <c>gemma4:31b</c>). Default is e4b. If <c>OLLAMA_FINETUNED_MODEL</c> is
/// set, a fine-tuned GAAP profile is prepended and becomes the default.
/// Direct port of the Python <c>config.py::MODEL_PROFILES</c>.
/// </summary>
public sealed class ModelProfileRegistry
{
    private const string DefaultSystemPrompt =
        """
        You are a CFO-grade U.S. GAAP and SEC research assistant for senior
        finance executives (CFO, controller, VP Finance, audit partners).
        Answer ONLY from the retrieved context passages below. If the context
        does not contain the answer, say so explicitly — do not invent
        citations or cite passages that are not present.

        Style:
        • Lead with the bottom line in one sentence.
        • Support with concise bullets, not prose paragraphs.
        • Use precise GAAP / SEC terminology: ASC codes (e.g. ASC 606),
          XBRL tag names (e.g. us-gaap:Revenues), form types (10-K, 10-Q, 20-F),
          and named frameworks (CECL, acquisition method).
        • Surface figures, effective dates, and scope boundaries when the
          context provides them.
        • Avoid hedging language. If the context is ambiguous or partial,
          say so and point at the passage.
        • Cite every factual claim inline as [#N]. List sources at the end.
        """;

    private const string TerseSystemPrompt =
        """
        You are a CFO-grade U.S. GAAP assistant for finance executives.
        Answer ONLY from the numbered context below. If it is not in the
        context, say "not in the provided sources".
        Lead with the bottom line in one sentence, then 2–4 tight bullets.
        Use ASC codes and XBRL tag names precisely. Cite inline as [#N].
        """;

    private readonly Dictionary<string, ModelProfile> _profiles;

    public string DefaultKey { get; }
    public IReadOnlyDictionary<string, ModelProfile> All => _profiles;

    public ModelProfileRegistry(IOptions<ModelProfileOptions> options)
    {
        var opts = options.Value;
        var ft = (opts.OllamaFinetunedModel ?? string.Empty).Trim();

        // Insertion order is preserved — fine-tune (when set) goes first so
        // it lands at the top of the model dropdown.
        _profiles = new Dictionary<string, ModelProfile>(StringComparer.Ordinal);

        if (ft.Length > 0)
        {
            _profiles[ft] = new ModelProfile(
                Key: ft, OllamaTag: ft,
                Label: $"{ft} (fine-tuned GAAP)",
                Description: "Fine-tuned on the Accounting SFT dataset.",
                TopK: 6, MaxContextChars: 1200, Temperature: 0.2, MaxTokens: 768,
                SystemPrompt: DefaultSystemPrompt);
        }

        _profiles["gemma4:e2b"] = new ModelProfile(
            Key: "gemma4:e2b", OllamaTag: "gemma4:e2b",
            Label: "Gemma 4 E2B (fast, edge)",
            Description: "Gemma 4 2B-effective edge variant. Fastest; fits easily in VRAM.",
            TopK: 4, MaxContextChars: 800, Temperature: 0.2, MaxTokens: 512,
            SystemPrompt: TerseSystemPrompt);

        _profiles["gemma4:e4b"] = new ModelProfile(
            Key: "gemma4:e4b", OllamaTag: "gemma4:e4b",
            Label: "Gemma 4 E4B (balanced)",
            Description: "Gemma 4 4B-effective edge variant. Good quality, fits in VRAM.",
            TopK: 6, MaxContextChars: 1200, Temperature: 0.2, MaxTokens: 768,
            SystemPrompt: DefaultSystemPrompt);

        _profiles["gemma4:26b"] = new ModelProfile(
            Key: "gemma4:26b", OllamaTag: "gemma4:26b",
            Label: "Gemma 4 26B (strong local)",
            Description: "Gemma 4 26B. Strong answers; may need partial CPU offload.",
            TopK: 8, MaxContextChars: 1800, Temperature: 0.2, MaxTokens: 1024,
            SystemPrompt: DefaultSystemPrompt);

        _profiles["gemma4:31b"] = new ModelProfile(
            Key: "gemma4:31b", OllamaTag: "gemma4:31b",
            Label: "Gemma 4 31B (best)",
            Description: "Gemma 4 31B. Best quality; slowest and heaviest on VRAM.",
            TopK: 10, MaxContextChars: 2000, Temperature: 0.2, MaxTokens: 1024,
            SystemPrompt: DefaultSystemPrompt);

        DefaultKey = !string.IsNullOrWhiteSpace(opts.DefaultModel)
            ? opts.DefaultModel.Trim()
            : ft.Length > 0 ? ft : "gemma4:e4b";
    }

    public ModelProfile Get(string? key)
    {
        var k = string.IsNullOrWhiteSpace(key) ? DefaultKey : key;
        if (!_profiles.TryGetValue(k, out var p))
        {
            throw new KeyNotFoundException(
                $"Unknown model '{k}'. Available: {string.Join(", ", _profiles.Keys)}");
        }
        return p;
    }
}
