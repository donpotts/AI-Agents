// Eval CLI for the .NET RAG. Constructs the same DI graph as the API
// (retriever + guardrails + chat client + RagChatService), runs each question
// in eval/questions.jsonl, and writes a JSON report under eval/reports/.
//
// Usage (from repo root):
//   dotnet run --project src/AccountingRag.Eval                     # default model
//   dotnet run --project src/AccountingRag.Eval -- --model gemma4:e4b
//   dotnet run --project src/AccountingRag.Eval -- --compare gemma4:e4b gemma4:26b
//   dotnet run --project src/AccountingRag.Eval -- --limit 3        # smoke test
//
// Env passthrough:
//   POSTGRES_CONNECTION, OLLAMA_BASE_URL, EMBED_MODEL,
//   OLLAMA_FINETUNED_MODEL, DEFAULT_MODEL, RAG_MIN_SCORE, RAG_MAX_QUERY_CHARS

using AccountingRag.Core.Abstractions;
using AccountingRag.Core.Services;
using AccountingRag.Data;
using AccountingRag.Data.Retrieval;
using AccountingRag.Eval;
using Microsoft.Extensions.AI;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Hosting;
using OllamaSharp;
using Spectre.Console;

// ---- CLI parsing ---------------------------------------------------------
string? singleModel = null;
List<string>? compareModels = null;
int? limit = null;
string questionsPath = "eval/questions.jsonl";
for (int i = 0; i < args.Length; i++)
{
    switch (args[i])
    {
        case "--model" when i + 1 < args.Length:
            singleModel = args[++i]; break;
        case "--compare":
            compareModels = new();
            while (i + 1 < args.Length && !args[i + 1].StartsWith("--"))
                compareModels.Add(args[++i]);
            break;
        case "--limit" when i + 1 < args.Length && int.TryParse(args[i + 1], out var n):
            limit = n; i++; break;
        case "--questions" when i + 1 < args.Length:
            questionsPath = args[++i]; break;
        case "--help" or "-h":
            Console.WriteLine("Eval CLI for Accounting-RAG-DotNet");
            Console.WriteLine("  --model <key>       run a single model profile");
            Console.WriteLine("  --compare k1 k2 ... run multiple models side-by-side");
            Console.WriteLine("  --limit N           only N questions (smoke test)");
            Console.WriteLine("  --questions <path>  alternate question file");
            return 0;
    }
}

// ---- Host / DI -----------------------------------------------------------
var hb = Host.CreateApplicationBuilder(args);
hb.Configuration.AddEnvironmentVariables();

var pg = hb.Configuration["POSTGRES_CONNECTION"]
    ?? "Host=localhost;Port=5432;Database=accountingrag;Username=postgres;Password=postgres";
var ollamaBase = hb.Configuration["OLLAMA_BASE_URL"] ?? "http://localhost:11434";
var embedModel = hb.Configuration["EMBED_MODEL"] ?? "mxbai-embed-large";

hb.Services.AddAccountingRagDb(pg);
hb.Services.AddSingleton<IEmbeddingGenerator<string, Embedding<float>>>(_ =>
    new OllamaApiClient(new Uri(ollamaBase), embedModel));
hb.Services.AddSingleton<IChatClient>(_ => new OllamaApiClient(new Uri(ollamaBase)));

hb.Services.AddOptions<GuardrailOptions>().PostConfigure(o =>
{
    if (Environment.GetEnvironmentVariable("RAG_MAX_QUERY_CHARS") is { Length: > 0 } mq
        && int.TryParse(mq, out var i)) o.MaxQueryChars = i;
    if (Environment.GetEnvironmentVariable("RAG_MIN_SCORE") is { Length: > 0 } ms
        && double.TryParse(ms, System.Globalization.NumberStyles.Float,
            System.Globalization.CultureInfo.InvariantCulture, out var d))
        o.MinRetrievalScore = d;
});
hb.Services.AddOptions<ModelProfileOptions>().Configure(o =>
{
    o.OllamaFinetunedModel = Environment.GetEnvironmentVariable("OLLAMA_FINETUNED_MODEL");
    o.DefaultModel = Environment.GetEnvironmentVariable("DEFAULT_MODEL");
});

hb.Services.AddSingleton<ModelProfileRegistry>();
hb.Services.AddSingleton<IGuardrails, Guardrails>();
hb.Services.AddScoped<IRetriever, PgVectorRetriever>();
hb.Services.AddScoped<IRagChatService, RagChatService>();

using var host = hb.Build();
var registry = host.Services.GetRequiredService<ModelProfileRegistry>();

// ---- Load questions ------------------------------------------------------
if (!File.Exists(questionsPath))
{
    AnsiConsole.MarkupLine($"[red]Question set not found: {questionsPath}[/]");
    return 1;
}
var questions = await EvalQuestion.LoadAsync(questionsPath, limit);
AnsiConsole.MarkupLine($"Loaded [cyan]{questions.Count}[/] questions from [cyan]{questionsPath}[/]");

// Pick which models to run.
var keys = compareModels ?? [singleModel ?? registry.DefaultKey];
foreach (var k in keys)
{
    if (!registry.All.ContainsKey(k))
    {
        AnsiConsole.MarkupLine($"[red]Unknown model {k}. Available: {string.Join(", ", registry.All.Keys)}[/]");
        return 1;
    }
}

// ---- Run each model ------------------------------------------------------
var summaries = new List<EvalSummary>();
foreach (var key in keys)
{
    AnsiConsole.MarkupLine($"\n[bold]=== {key} · {questions.Count} questions ===[/]");
    var summary = await EvalRunner.RunAsync(host.Services, key, questions);
    summaries.Add(summary);
    EvalReport.Print(summary);
    var path = await EvalReport.WriteAsync(summary, "eval/reports");
    AnsiConsole.MarkupLine($"  report : [cyan]{path}[/]");
}

// ---- Side-by-side comparison if --compare ------------------------------
if (compareModels is { Count: > 1 })
{
    AnsiConsole.MarkupLine("\n[bold]=== comparison ===[/]");
    var t = new Table().LeftAligned();
    t.AddColumn("model");
    t.AddColumn(new TableColumn("retrieval").RightAligned());
    t.AddColumn(new TableColumn("terms").RightAligned());
    t.AddColumn(new TableColumn("refusal").RightAligned());
    t.AddColumn(new TableColumn("elapsed").RightAligned());
    foreach (var s in summaries)
    {
        t.AddRow(
            s.Model,
            s.RetrievalHitRate.ToString("F3"),
            s.TermCoverage.ToString("F3"),
            s.RefusalAccuracy?.ToString("F3") ?? "-",
            $"{s.ElapsedSeconds:F1}s");
    }
    AnsiConsole.Write(t);
}

return 0;
