using System.Security.Claims;

namespace AccountingRag.Api.Endpoints;

public sealed record MeResponse(string UserId, string Email, string? DisplayName);

public static class MeEndpoints
{
    public static void MapMeEndpoints(this WebApplication app)
    {
        // Used by the WASM AuthenticationStateProvider on init to discover
        // the current cookie-authenticated user. Returns 401 when not logged in.
        app.MapGet("/me", (HttpContext ctx) =>
        {
            if (ctx.User.Identity?.IsAuthenticated != true)
                return Results.Unauthorized();

            return Results.Json(new MeResponse(
                UserId:      ctx.User.FindFirstValue(ClaimTypes.NameIdentifier) ?? "",
                Email:       ctx.User.FindFirstValue(ClaimTypes.Email) ?? "",
                DisplayName: ctx.User.FindFirstValue("display_name")));
        })
        .RequireAuthorization()
        .WithName("Me");
    }
}
