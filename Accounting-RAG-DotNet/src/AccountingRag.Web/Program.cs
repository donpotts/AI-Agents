using AccountingRag.Web;
using AccountingRag.Web.Services;
using Microsoft.AspNetCore.Components.Authorization;
using Microsoft.AspNetCore.Components.Web;
using Microsoft.AspNetCore.Components.WebAssembly.Hosting;

var builder = WebAssemblyHostBuilder.CreateDefault(args);
builder.RootComponents.Add<App>("#app");
builder.RootComponents.Add<HeadOutlet>("head::after");

// API base — defaults to the WASM host's origin (when WASM is hosted by the API).
// Override with `ApiBaseUrl` config when running from `dotnet watch` against a
// remote API (CORS allow-list in Api/Program.cs handles localhost:5273/7273).
var apiBase = builder.Configuration["ApiBaseUrl"] ?? builder.HostEnvironment.BaseAddress;
builder.Services.AddScoped(_ => new HttpClient { BaseAddress = new Uri(apiBase) });

builder.Services.AddScoped<ChatStreamClient>();
builder.Services.AddScoped<ModelClient>();
builder.Services.AddScoped<ThemeService>();

// Auth — cookie-based via the Identity API endpoints. The custom provider
// hits /me on init to discover the current user.
builder.Services.AddAuthorizationCore();
builder.Services.AddScoped<CookieAuthStateProvider>();
builder.Services.AddScoped<AuthenticationStateProvider>(sp =>
    sp.GetRequiredService<CookieAuthStateProvider>());

await builder.Build().RunAsync();
