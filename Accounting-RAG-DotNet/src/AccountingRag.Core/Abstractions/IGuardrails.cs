using AccountingRag.Core.Models;

namespace AccountingRag.Core.Abstractions;

/// <summary>
/// Three-stage RAG guardrail surface. Each check runs at a different point
/// in the chat flow:
///   <list type="number">
///     <item><see cref="CheckInput"/> — before retrieval</item>
///     <item><see cref="CheckRetrieval"/> — after retrieval, before LLM</item>
///     <item><see cref="CheckGroundedness"/> — after generation</item>
///   </list>
/// </summary>
public interface IGuardrails
{
    GuardrailResult CheckInput(string? query);
    GuardrailResult CheckRetrieval(IReadOnlyList<Hit> hits);
    GuardrailResult CheckGroundedness(string answer, IReadOnlyList<Hit> hits);
    bool IsRefusal(string text);
}
