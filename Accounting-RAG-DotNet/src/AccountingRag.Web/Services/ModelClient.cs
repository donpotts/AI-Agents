using System.Net.Http.Json;
using System.Text.Json;
using AccountingRag.Shared;

namespace AccountingRag.Web.Services;

public sealed class ModelClient(HttpClient http)
{
    private static readonly JsonSerializerOptions Json = new(JsonSerializerDefaults.Web)
    {
        PropertyNameCaseInsensitive = true,
    };

    public async Task<ModelsResponse?> GetModelsAsync(CancellationToken ct = default) =>
        await http.GetFromJsonAsync<ModelsResponse>("/models", Json, ct);
}
