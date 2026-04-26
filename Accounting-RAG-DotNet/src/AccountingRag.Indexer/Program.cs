// Indexer CLI: reads ../Accounting/asc/all_documents.jsonl, embeds each
// document via Ollama mxbai-embed-large, upserts into Postgres pgvector.
//
// Usage (from repo root, after `docker compose up -d postgres ollama`):
//   dotnet run --project src/AccountingRag.Indexer
//   dotnet run --project src/AccountingRag.Indexer -- --limit 1000   (smoke test)
//
// Env (also read from appsettings.json if you add one):
//   POSTGRES_CONNECTION   (default: Host=localhost;Port=5432;Database=accountingrag;Username=postgres;Password=postgres)
//   OLLAMA_BASE_URL       (default: http://localhost:11434)
//   EMBED_MODEL           (default: mxbai-embed-large)
//   CORPUS_JSONL          (default: ../Accounting/asc/all_documents.jsonl)
//   BATCH_SIZE            (default: 64)

using System.Text.Json;
using AccountingRag.Data;
using AccountingRag.Data.Entities;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.AI;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Hosting;
using Microsoft.Extensions.Logging;
using OllamaSharp;
using Pgvector;
using Spectre.Console;

// ---- CLI parsing (no external CommandLine package — keep it boring) -----
int? cliLimit = null;
bool truncate = false;
for (int i = 0; i < args.Length; i++)
{
    if (args[i] == "--limit" && i + 1 < args.Length && int.TryParse(args[i + 1], out var n))
    { cliLimit = n; i++; }
    else if (args[i] == "--truncate") truncate = true;
    else if (args[i] is "--help" or "-h")
    {
        Console.WriteLine("Indexer — embed the ASC corpus into Postgres pgvector");
        Console.WriteLine("  --limit N    only index the first N records (smoke test)");
        Console.WriteLine("  --truncate   delete existing rows before inserting");
        return 0;
    }
}

// ---- Host / config -----------------------------------------------------
var builder = Host.CreateApplicationBuilder(args);
builder.Configuration.AddEnvironmentVariables();

var pgConnection = builder.Configuration["POSTGRES_CONNECTION"]
    ?? "Host=localhost;Port=5432;Database=accountingrag;Username=postgres;Password=postgres";
var ollamaBaseUrl = builder.Configuration["OLLAMA_BASE_URL"] ?? "http://localhost:11434";
var embedModel    = builder.Configuration["EMBED_MODEL"] ?? "mxbai-embed-large";
var corpusPath    = builder.Configuration["CORPUS_JSONL"]
    ?? Path.GetFullPath(Path.Combine(AppContext.BaseDirectory,
        "..", "..", "..", "..", "..", "..", "Accounting", "asc", "all_documents.jsonl"));
var batchSize     = int.TryParse(builder.Configuration["BATCH_SIZE"], out var b) ? b : 64;

builder.Services.AddAccountingRagDb(pgConnection);
builder.Services.AddSingleton<IEmbeddingGenerator<string, Embedding<float>>>(_ =>
    new OllamaApiClient(new Uri(ollamaBaseUrl), embedModel));

using var host = builder.Build();
var db        = host.Services.GetRequiredService<AccountingRagDbContext>();
var embedder  = host.Services.GetRequiredService<IEmbeddingGenerator<string, Embedding<float>>>();

AnsiConsole.MarkupLine($"[bold]Accounting-RAG Indexer[/]");
AnsiConsole.MarkupLine($"  Postgres : [cyan]{Mask(pgConnection)}[/]");
AnsiConsole.MarkupLine($"  Ollama   : [cyan]{ollamaBaseUrl}[/] ({embedModel})");
AnsiConsole.MarkupLine($"  Corpus   : [cyan]{corpusPath}[/]");
AnsiConsole.MarkupLine($"  Batch    : {batchSize}, limit: {cliLimit?.ToString() ?? "all"}");

if (!File.Exists(corpusPath))
{
    AnsiConsole.MarkupLine($"[red]Corpus file not found: {corpusPath}[/]");
    return 1;
}

// ---- Schema --------------------------------------------------------------
AnsiConsole.MarkupLine("\n[bold]1. Ensuring schema...[/]");
await db.Database.ExecuteSqlRawAsync("CREATE EXTENSION IF NOT EXISTS vector;");
await db.Database.EnsureCreatedAsync();

// HNSW index for cosine distance — created here rather than in EF model
// because EF doesn't yet have a first-class operator-class abstraction.
await db.Database.ExecuteSqlRawAsync(@"
    CREATE INDEX IF NOT EXISTS documents_embedding_hnsw_idx
        ON documents USING hnsw (embedding vector_cosine_ops);
");

if (truncate)
{
    AnsiConsole.MarkupLine("[yellow]Truncating documents table...[/]");
    await db.Database.ExecuteSqlRawAsync("TRUNCATE TABLE documents;");
}

// ---- Indexing loop -------------------------------------------------------
AnsiConsole.MarkupLine("\n[bold]2. Indexing...[/]");
var totalLines = await CountLinesAsync(corpusPath);
var planned = cliLimit is { } lim ? Math.Min(lim, totalLines) : totalLines;

await AnsiConsole.Progress()
    .Columns(new TaskDescriptionColumn(), new ProgressBarColumn(),
             new PercentageColumn(), new RemainingTimeColumn(),
             new SpinnerColumn())
    .StartAsync(async ctx =>
    {
        var task = ctx.AddTask("[green]documents[/]", maxValue: planned);
        var n = 0;
        var batch = new List<(long Row, string Json)>(batchSize);

        await foreach (var (row, line) in EnumerateJsonlAsync(corpusPath))
        {
            if (cliLimit is { } cap && n >= cap) break;
            batch.Add((row, line));
            n++;
            if (batch.Count >= batchSize)
            {
                await IndexBatchAsync(batch, db, embedder);
                task.Increment(batch.Count);
                batch.Clear();
            }
        }
        if (batch.Count > 0)
        {
            await IndexBatchAsync(batch, db, embedder);
            task.Increment(batch.Count);
        }
    });

AnsiConsole.MarkupLine("\n[bold green]Done.[/] Documents in DB: " +
    await db.Documents.CountAsync());

return 0;


// ---- Helpers -------------------------------------------------------------

static async IAsyncEnumerable<(long Row, string Line)> EnumerateJsonlAsync(string path)
{
    long row = 0;
    using var reader = new StreamReader(path);
    string? line;
    while ((line = await reader.ReadLineAsync()) is not null)
    {
        if (!string.IsNullOrWhiteSpace(line)) yield return (row, line);
        row++;
    }
}

static async Task<long> CountLinesAsync(string path)
{
    long n = 0;
    using var reader = new StreamReader(path);
    while (await reader.ReadLineAsync() is not null) n++;
    return n;
}

static async Task IndexBatchAsync(
    List<(long Row, string Json)> batch,
    AccountingRagDbContext db,
    IEmbeddingGenerator<string, Embedding<float>> embedder)
{
    // Parse + flatten metadata
    var docs = batch.Select(b =>
    {
        using var json = JsonDocument.Parse(b.Json);
        var root = json.RootElement;
        var meta = root.TryGetProperty("metadata", out var m) ? m : default;

        string? Get(JsonElement parent, string key) =>
            parent.ValueKind == JsonValueKind.Object
            && parent.TryGetProperty(key, out var v)
            && v.ValueKind != JsonValueKind.Null
                ? v.ToString()
                : null;

        int? GetInt(JsonElement parent, string key) =>
            parent.ValueKind == JsonValueKind.Object
            && parent.TryGetProperty(key, out var v)
            && v.ValueKind == JsonValueKind.Number
                ? v.GetInt32()
                : null;

        return new Document
        {
            Row = b.Row,
            ExternalId = root.TryGetProperty("id", out var id) ? id.ToString() : "",
            Content = root.TryGetProperty("content", out var c) ? c.ToString() : "",
            Type = Get(meta, "type"),
            Source = Get(meta, "source"),
            Code = Get(meta, "code"),
            Title = Get(meta, "title"),
            Company = Get(meta, "company"),
            Date = Get(meta, "date"),
            Form = Get(meta, "form"),
            Period = Get(meta, "period"),
            FiscalYear = GetInt(meta, "fiscal_year"),
        };
    }).ToList();

    // Embed in one Ollama batch call
    var texts = docs.Select(EmbedText).ToArray();
    var embs = await embedder.GenerateAsync(texts);
    for (int i = 0; i < docs.Count; i++)
        docs[i].Embedding = new Vector(embs[i].Vector);

    // Upsert (delete+insert by Row — simple and idempotent)
    var rows = docs.Select(d => d.Row).ToArray();
    await db.Documents.Where(d => rows.Contains(d.Row)).ExecuteDeleteAsync();
    db.Documents.AddRange(docs);
    await db.SaveChangesAsync();
}

static string EmbedText(Document d)
{
    // Concat title + code prefix with body so the embedding reflects both
    // identifier and content. Matches the Python indexer's strategy.
    var head = string.Join(" | ", new[] { d.Code, d.Title, d.Type }
        .Where(x => !string.IsNullOrWhiteSpace(x)));
    return string.IsNullOrEmpty(head)
        ? d.Content
        : $"{head}\n{d.Content}";
}

static string Mask(string conn)
{
    var s = conn;
    var idx = s.IndexOf("Password=", StringComparison.OrdinalIgnoreCase);
    if (idx < 0) return s;
    var end = s.IndexOf(';', idx);
    return s[..(idx + 9)] + "***" + (end > 0 ? s[end..] : "");
}
