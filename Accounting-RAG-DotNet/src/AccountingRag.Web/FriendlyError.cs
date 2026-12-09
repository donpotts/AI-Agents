using System;
using System.Net.Http;
using System.Text.RegularExpressions;

/// <summary>
/// The text to show a person when a call fails. A published Blazor WebAssembly build strips .NET's own message texts and leaves
/// only an internal key (for example "net_http_message_not_success_statuscode_reason"), so an HTTP failure is described by its
/// status, and anything that still looks like a key becomes a plain retry message. Real server messages pass through.
/// </summary>
public static class FriendlyError
{
    private const string Generic = "Something went wrong. Please try again.";

    public static string Of(Exception? ex)
    {
        if (ex is null) return Generic;
        if (ex is HttpRequestException { StatusCode: { } code })
            return (int)code switch
            {
                401 => "Please sign in again.",
                403 => "Your role does not have access to this.",
                404 => "That item could not be found.",
                409 => "That conflicts with a recent change. Please refresh and try again.",
                429 => "Too many requests. Please wait a moment and try again.",
                >= 500 => "The server had a problem. Please try again in a moment.",
                _ => Generic,
            };
        var message = ex.Message?.Trim();
        if (string.IsNullOrEmpty(message) || Regex.IsMatch(message, "^[a-z0-9_]+$")) return Generic;
        return message;
    }
}
