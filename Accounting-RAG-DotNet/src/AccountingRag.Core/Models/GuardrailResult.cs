namespace AccountingRag.Core.Models;

public enum GuardrailAction { Allow, Refuse, Warn }

/// <summary>
/// Result of one of the three RAG guardrail checks. Mirrors the Python
/// <c>guardrails.py::GuardrailResult</c>. <see cref="Message"/> is the
/// user-facing string emitted on refuse/warn; <see cref="Reason"/> is the
/// internal/debug shorthand for logs.
/// </summary>
public sealed record GuardrailResult(
    bool Passed,
    GuardrailAction Action,
    string? Reason = null,
    string? Message = null)
{
    public static readonly GuardrailResult Allow =
        new(true, GuardrailAction.Allow);
}
