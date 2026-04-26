using Microsoft.JSInterop;

namespace AccountingRag.Web.Services;

public sealed class ThemeService(IJSRuntime js)
{
    public async Task<string> GetAsync()
    {
        try { return await js.InvokeAsync<string>("accountingRag.getTheme"); }
        catch { return "system"; }
    }

    public async Task SetAsync(string theme)
    {
        if (theme is not ("light" or "dark" or "system")) theme = "system";
        await js.InvokeVoidAsync("accountingRag.setTheme", theme);
    }
}
