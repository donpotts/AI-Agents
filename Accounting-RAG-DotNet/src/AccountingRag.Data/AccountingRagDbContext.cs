using AccountingRag.Data.Entities;
using Microsoft.AspNetCore.Identity.EntityFrameworkCore;
using Microsoft.EntityFrameworkCore;

namespace AccountingRag.Data;

/// <summary>
/// EF Core 10 context — extends <see cref="IdentityDbContext{TUser}"/> so the
/// Identity tables (AspNetUsers, AspNetRoles, ...) live in the same Postgres
/// instance as the corpus index, audit log, and persisted conversations.
/// The <c>vector</c> column requires the Npgsql data source to be built with
/// <c>UseVector()</c> — see <c>DataExtensions.AddAccountingRagDb</c>.
/// </summary>
public sealed class AccountingRagDbContext(DbContextOptions<AccountingRagDbContext> options)
    : IdentityDbContext<AppUser>(options)
{
    public const int EmbeddingDim = 1024;     // mxbai-embed-large

    public DbSet<Document> Documents => Set<Document>();
    public DbSet<Conversation> Conversations => Set<Conversation>();
    public DbSet<ConversationTurn> ConversationTurns => Set<ConversationTurn>();
    public DbSet<AuditEntry> AuditEntries => Set<AuditEntry>();

    protected override void OnModelCreating(ModelBuilder b)
    {
        // Identity tables first — preserves the standard schema.
        base.OnModelCreating(b);

        b.HasPostgresExtension("vector");      // CREATE EXTENSION IF NOT EXISTS vector

        // ---- Document (the indexed corpus) -----------------------------------
        var doc = b.Entity<Document>();
        doc.ToTable("documents");
        doc.HasKey(d => d.Row);
        doc.Property(d => d.Row).HasColumnName("row").ValueGeneratedNever();
        doc.Property(d => d.ExternalId).HasColumnName("external_id").HasMaxLength(512);
        doc.Property(d => d.Content).HasColumnName("content");
        doc.Property(d => d.Type).HasColumnName("type").HasMaxLength(64);
        doc.Property(d => d.Source).HasColumnName("source").HasMaxLength(64);
        doc.Property(d => d.Code).HasColumnName("code").HasMaxLength(512);
        doc.Property(d => d.Title).HasColumnName("title").HasMaxLength(1024);
        doc.Property(d => d.Company).HasColumnName("company").HasMaxLength(512);
        doc.Property(d => d.Date).HasColumnName("date").HasMaxLength(64);
        doc.Property(d => d.Form).HasColumnName("form").HasMaxLength(32);
        doc.Property(d => d.Period).HasColumnName("period").HasMaxLength(32);
        doc.Property(d => d.FiscalYear).HasColumnName("fiscal_year");
        doc.Property(d => d.Embedding)
            .HasColumnName("embedding")
            .HasColumnType($"vector({EmbeddingDim})");
        doc.HasIndex(d => d.Source);
        doc.HasIndex(d => d.Type);

        // ---- Conversation + Turn ---------------------------------------------
        var conv = b.Entity<Conversation>();
        conv.ToTable("conversations");
        conv.HasKey(c => c.Id);
        conv.Property(c => c.Title).HasMaxLength(512);
        conv.HasIndex(c => c.UserId);
        conv.HasIndex(c => c.UpdatedAt);

        var turn = b.Entity<ConversationTurn>();
        turn.ToTable("conversation_turns");
        turn.HasKey(t => t.Id);
        turn.Property(t => t.Id).UseIdentityAlwaysColumn();
        turn.Property(t => t.Role).HasMaxLength(32).IsRequired();
        turn.Property(t => t.ModelKey).HasMaxLength(128);
        turn.Property(t => t.SourcesJson).HasColumnType("jsonb");
        turn.HasOne(t => t.Conversation)
            .WithMany(c => c.Turns)
            .HasForeignKey(t => t.ConversationId)
            .OnDelete(DeleteBehavior.Cascade);
        turn.HasIndex(t => new { t.ConversationId, t.CreatedAt });

        // ---- AuditEntry ------------------------------------------------------
        var audit = b.Entity<AuditEntry>();
        audit.ToTable("audit_entries");
        audit.HasKey(a => a.Id);
        audit.Property(a => a.Id).UseIdentityAlwaysColumn();
        audit.Property(a => a.ModelKey).HasMaxLength(128);
        audit.Property(a => a.RefusalReason).HasMaxLength(64);
        audit.Property(a => a.CitedSourceIdsJson).HasColumnType("jsonb");
        audit.HasIndex(a => a.CreatedAt);
        audit.HasIndex(a => a.UserId);
        audit.HasIndex(a => a.ConversationId);
    }
}
