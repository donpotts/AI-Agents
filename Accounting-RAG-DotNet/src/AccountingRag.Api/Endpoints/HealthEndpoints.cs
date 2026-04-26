namespace AccountingRag.Api.Endpoints;

public static class HealthEndpoints
{
    public static void MapHealthEndpoints(this WebApplication app)
    {
        app.MapGet("/health", () => Results.Json(new { ok = true }))
            .WithName("Health")
            .WithSummary("Liveness probe");
    }
}
