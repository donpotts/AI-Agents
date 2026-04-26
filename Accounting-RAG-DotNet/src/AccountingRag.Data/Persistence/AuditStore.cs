using System.Text.Json;
using AccountingRag.Data.Entities;
using AccountingRag.Shared;

namespace AccountingRag.Data.Persistence;

public sealed class AuditStore(AccountingRagDbContext db)
{
    public async Task LogAsync(AuditEntry entry, IEnumerable<SourceDto> citedSources,
        CancellationToken ct = default)
    {
        // Compact `[#N -> external_id]` map so audit replay can refer back to
        // the corpus row that grounded each citation.
        var map = citedSources
            .ToDictionary(s => s.N, s => s.Id);
        entry.CitedSourceIdsJson = JsonSerializer.Serialize(map,
            new JsonSerializerOptions(JsonSerializerDefaults.Web));
        db.AuditEntries.Add(entry);
        await db.SaveChangesAsync(ct);
    }
}
