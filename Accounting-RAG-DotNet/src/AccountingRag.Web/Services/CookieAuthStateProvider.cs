using System.Net.Http.Json;
using System.Security.Claims;
using Microsoft.AspNetCore.Components.Authorization;

namespace AccountingRag.Web.Services;

/// <summary>
/// Cookie-based AuthenticationStateProvider for Blazor WASM. On init it
/// probes <c>GET /me</c>; if 200 the user is authenticated and we hydrate
/// the principal from the response. Login/Register helpers post to the
/// Identity-managed <c>/auth/login</c> and <c>/auth/register</c> endpoints
/// with <c>useCookies=true</c> so the cookie flows through automatically.
/// </summary>
public sealed class CookieAuthStateProvider(HttpClient http) : AuthenticationStateProvider
{
    private static readonly AuthenticationState Anonymous =
        new(new ClaimsPrincipal(new ClaimsIdentity()));

    public override async Task<AuthenticationState> GetAuthenticationStateAsync()
    {
        try
        {
            var me = await http.GetFromJsonAsync<MeResponse>("/me");
            if (me is null) return Anonymous;
            var identity = new ClaimsIdentity(
                [
                    new Claim(ClaimTypes.NameIdentifier, me.UserId),
                    new Claim(ClaimTypes.Email, me.Email),
                    new Claim(ClaimTypes.Name, me.DisplayName ?? me.Email),
                ], authenticationType: "cookie");
            return new AuthenticationState(new ClaimsPrincipal(identity));
        }
        catch
        {
            return Anonymous;
        }
    }

    public async Task<(bool ok, string? error)> LoginAsync(string email, string password)
    {
        var resp = await http.PostAsJsonAsync(
            "/auth/login?useCookies=true",
            new { email, password });
        if (resp.IsSuccessStatusCode)
        {
            NotifyAuthenticationStateChanged(GetAuthenticationStateAsync());
            return (true, null);
        }
        var body = await resp.Content.ReadAsStringAsync();
        return (false, $"Login failed ({(int)resp.StatusCode}): {body}");
    }

    public async Task<(bool ok, string? error)> RegisterAsync(string email, string password)
    {
        var resp = await http.PostAsJsonAsync(
            "/auth/register",
            new { email, password });
        if (resp.IsSuccessStatusCode)
        {
            // Auto-login after register so the user lands on the chat page logged in.
            return await LoginAsync(email, password);
        }
        var body = await resp.Content.ReadAsStringAsync();
        return (false, $"Register failed ({(int)resp.StatusCode}): {body}");
    }

    public async Task LogoutAsync()
    {
        try { await http.PostAsync("/auth/logout", content: new StringContent("{}",
            System.Text.Encoding.UTF8, "application/json")); }
        catch { /* best effort */ }
        NotifyAuthenticationStateChanged(Task.FromResult(Anonymous));
    }

    public sealed record MeResponse(string UserId, string Email, string? DisplayName);
}
