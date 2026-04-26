using AccountingRag.Api.Endpoints;
using AccountingRag.Core.Abstractions;
using AccountingRag.Core.Services;
using AccountingRag.Data;
using AccountingRag.Data.Entities;
using AccountingRag.Data.Persistence;
using AccountingRag.Data.Retrieval;
using Microsoft.AspNetCore.Identity;
using Microsoft.Extensions.AI;
using OllamaSharp;

var builder = WebApplication.CreateBuilder(args);

builder.Services.AddOpenApi();

// ---- Configuration / options -------------------------------------------
builder.Services
    .AddOptions<GuardrailOptions>()
    .Bind(builder.Configuration.GetSection("RagGuardrails"))
    .PostConfigure(opts =>
    {
        if (Environment.GetEnvironmentVariable("RAG_MAX_QUERY_CHARS") is { Length: > 0 } mq
            && int.TryParse(mq, out var i)) opts.MaxQueryChars = i;
        if (Environment.GetEnvironmentVariable("RAG_MIN_SCORE") is { Length: > 0 } ms
            && double.TryParse(ms, System.Globalization.NumberStyles.Float,
                System.Globalization.CultureInfo.InvariantCulture, out var d))
            opts.MinRetrievalScore = d;
    });

builder.Services
    .AddOptions<ModelProfileOptions>()
    .Configure(opts =>
    {
        opts.OllamaFinetunedModel = Environment.GetEnvironmentVariable("OLLAMA_FINETUNED_MODEL");
        opts.DefaultModel = Environment.GetEnvironmentVariable("DEFAULT_MODEL");
    });

// ---- Database ----------------------------------------------------------
var pgConnection = builder.Configuration.GetConnectionString("Postgres")
    ?? Environment.GetEnvironmentVariable("POSTGRES_CONNECTION")
    ?? "Host=localhost;Port=5432;Database=accountingrag;Username=postgres;Password=postgres";

builder.Services.AddAccountingRagDb(pgConnection);

// ---- Identity + cookie auth -------------------------------------------
builder.Services
    .AddIdentityApiEndpoints<AppUser>(o =>
    {
        // Reasonable default policy for a finance/CFO tool — tighten if needed.
        o.Password.RequiredLength = 10;
        o.Password.RequireDigit = true;
        o.Password.RequireUppercase = true;
        o.Password.RequireNonAlphanumeric = false;
        o.User.RequireUniqueEmail = true;
        o.SignIn.RequireConfirmedEmail = false;     // skip email-confirm flow for MVP
    })
    .AddEntityFrameworkStores<AccountingRagDbContext>();

builder.Services.AddAuthorization();

// ---- AI / RAG services ------------------------------------------------
var ollamaBaseUrl = Environment.GetEnvironmentVariable("OLLAMA_BASE_URL") ?? "http://localhost:11434";
var embedModel    = Environment.GetEnvironmentVariable("EMBED_MODEL") ?? "mxbai-embed-large";

builder.Services.AddSingleton<IEmbeddingGenerator<string, Embedding<float>>>(_ =>
    new OllamaApiClient(new Uri(ollamaBaseUrl), embedModel));
builder.Services.AddSingleton<IChatClient>(_ =>
    new OllamaApiClient(new Uri(ollamaBaseUrl)));

builder.Services.AddSingleton<ModelProfileRegistry>();
builder.Services.AddSingleton<IGuardrails, Guardrails>();
builder.Services.AddScoped<IRetriever, PgVectorRetriever>();
builder.Services.AddScoped<IRagChatService, RagChatService>();
builder.Services.AddScoped<ConversationStore>();
builder.Services.AddScoped<AuditStore>();

// ---- CORS for the WASM dev frontend -----------------------------------
builder.Services.AddCors(o => o.AddPolicy("wasm",
    p => p.WithOrigins(
            "http://localhost:5173", "https://localhost:5173",
            "http://localhost:5273", "https://localhost:7273")
          .AllowAnyHeader().AllowAnyMethod().AllowCredentials()));

var app = builder.Build();

if (app.Environment.IsDevelopment())
    app.MapOpenApi();

// Serve the published Blazor WASM client from the same host as the API. This
// keeps cookies same-origin and lets one container ship the whole app.
app.UseBlazorFrameworkFiles();
app.UseStaticFiles();

app.UseCors("wasm");
app.UseAuthentication();
app.UseAuthorization();

// Identity provides /register, /login (cookie or bearer), /refresh,
// /confirmEmail, /resendConfirmationEmail, /forgotPassword, /resetPassword,
// /manage/info, /manage/2fa. MapIdentityApi does NOT register a logout
// endpoint — we add one explicitly below so the cookie can be cleared.
var authGroup = app.MapGroup("/auth");
authGroup.MapIdentityApi<AppUser>();
authGroup.MapPost("/logout", async (SignInManager<AppUser> signIn) =>
{
    await signIn.SignOutAsync();
    return Results.NoContent();
}).RequireAuthorization();

app.MapHealthEndpoints();
app.MapModelsEndpoints();
app.MapChatEndpoints();
app.MapMeEndpoints();
app.MapConversationsEndpoints();

// Anything else falls through to the WASM SPA (so deep-links to /login etc.
// load index.html and let the Router resolve client-side).
app.MapFallbackToFile("index.html");

app.Run();

public partial class Program;   // for WebApplicationFactory in tests
