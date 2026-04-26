namespace AccountingRag.Web.Services;

public sealed record CfoPill(string Label, string Prompt);

/// <summary>
/// Curated CFO question templates. Click a pill → populates the textarea.
/// Source set is shared with the eval harness via <c>eval/questions_cfo_2026.jsonl</c>.
/// </summary>
public static class CfoPills
{
    public static readonly IReadOnlyList<CfoPill> All =
    [
        new("ASC 606 · 5 steps",
            "I'm drafting the revenue-recognition footnote for our FY2025 10-K. " +
            "Walk me through ASC 606's five steps with the exact order and name of each step."),
        new("ASC 842 · lease on B/S",
            "For our FY2025 lease footnote: under ASC 842, what does a lessee " +
            "recognize on the balance sheet, and how is a lease classified as " +
            "operating vs. finance?"),
        new("ASC 326 · CECL",
            "Our bank subsidiary needs a CECL disclosure for Q1 2026. What does " +
            "ASC 326 require for estimating credit losses?"),
        new("ASC 740 · deferred tax",
            "For the FY2025 tax footnote, explain how ASC 740 treats deferred tax " +
            "assets and liabilities, including the valuation allowance concept."),
        new("ASC 805 · acquisition",
            "We closed a tuck-in acquisition in Q4 2025. Under ASC 805, what are " +
            "the acquisition-method steps I need to walk through with my auditors?"),
        new("XBRL · revenue tag",
            "Our XBRL tagger flagged us-gaap:RevenueFromContractsWithCustomers. " +
            "What does that tag represent and is it the right element for our " +
            "top-line revenue?"),
        new("Comp · Skechers D&A",
            "Pull up Skechers' reported depreciation and amortization figures " +
            "from their 10-Q filings in the corpus."),
        new("Audit-committee summary",
            "In one sentence for the audit committee deck, what is the core " +
            "principle of ASC 606? Then list the three most common " +
            "implementation pitfalls."),
    ];

    /// <summary>Subset shown in the "Nothing found" panel as fallback suggestions.</summary>
    public static readonly IReadOnlyList<CfoPill> NotFoundSuggestions =
        All.Where(p => p.Label is "ASC 606 · 5 steps" or "XBRL · revenue tag"
                                  or "Comp · Skechers D&A" or "Audit-committee summary")
           .ToArray();
}
