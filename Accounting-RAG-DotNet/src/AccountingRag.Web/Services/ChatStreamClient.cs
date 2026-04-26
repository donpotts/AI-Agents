using System.Net.Http.Json;
using System.Runtime.CompilerServices;
using System.Text;
using System.Text.Json;
using System.Text.Json.Serialization;
using AccountingRag.Shared;
using Microsoft.AspNetCore.Components.WebAssembly.Http;

namespace AccountingRag.Web.Services;

/// <summary>
/// Posts a <see cref="ChatRequest"/> to <c>/chat</c> and consumes the
/// Server-Sent Events stream as an <see cref="IAsyncEnumerable{T}"/> of
/// <see cref="ChatChunk"/>. Mirrors the Python web client's SSE parser:
/// split on <c>\n\n</c>, accept <c>data:</c> lines, JSON-deserialize each.
/// </summary>
public sealed class ChatStreamClient(HttpClient http)
{
    private static readonly JsonSerializerOptions Json = new(JsonSerializerDefaults.Web)
    {
        PropertyNameCaseInsensitive = true,
        Converters = { new JsonStringEnumConverter(JsonNamingPolicy.CamelCase) },
    };

    public async IAsyncEnumerable<ChatChunk> StreamAsync(
        ChatRequest request, [EnumeratorCancellation] CancellationToken ct = default)
    {
        using var req = new HttpRequestMessage(HttpMethod.Post, "/chat")
        {
            Content = JsonContent.Create(request, options: Json),
        };
        // In Blazor WASM the default fetch handler buffers the whole response
        // before exposing the stream. We need it to flow chunk-by-chunk for
        // SSE, and we MUST use async reads (sync reads throw
        // net_http_synchronous_reads_not_supported in the browser).
        req.SetBrowserResponseStreamingEnabled(true);

        using var resp = await http.SendAsync(
            req, HttpCompletionOption.ResponseHeadersRead, ct);
        resp.EnsureSuccessStatusCode();

        await using var stream = await resp.Content.ReadAsStreamAsync(ct);

        var decoder = Encoding.UTF8.GetDecoder();
        var bytes = new byte[4096];
        var chars = new char[4096];
        var buf = new StringBuilder(4096);

        while (!ct.IsCancellationRequested)
        {
            var n = await stream.ReadAsync(bytes.AsMemory(0, bytes.Length), ct);
            if (n == 0) break;

            var charCount = decoder.GetChars(bytes, 0, n, chars, 0);
            for (var i = 0; i < charCount; i++)
            {
                buf.Append(chars[i]);
                if (buf.Length >= 2
                    && buf[buf.Length - 1] == '\n'
                    && buf[buf.Length - 2] == '\n')
                {
                    var raw = buf.ToString();
                    buf.Clear();
                    foreach (var evt in raw.Split('\n', StringSplitOptions.None))
                    {
                        if (!evt.StartsWith("data:")) continue;
                        var payload = evt[5..].Trim();
                        if (payload.Length == 0) continue;
                        ChatChunk? chunk;
                        try { chunk = JsonSerializer.Deserialize<ChatChunk>(payload, Json); }
                        catch { continue; }
                        if (chunk is not null) yield return chunk;
                    }
                }
            }
        }
    }
}
