using AccountingRag.Core.Services;
using AccountingRag.Shared;

namespace AccountingRag.Api.Endpoints;

public static class ModelsEndpoints
{
    public static void MapModelsEndpoints(this WebApplication app)
    {
        app.MapGet("/models", (ModelProfileRegistry registry) =>
        {
            var dtos = registry.All.Values
                .Select(p => new ModelProfileDto(
                    Key: p.Key,
                    Label: p.Label,
                    Description: p.Description,
                    TopK: p.TopK,
                    Temperature: p.Temperature))
                .ToList();
            return Results.Json(new ModelsResponse(registry.DefaultKey, dtos));
        })
        .WithName("Models")
        .WithSummary("Available model profiles");
    }
}
