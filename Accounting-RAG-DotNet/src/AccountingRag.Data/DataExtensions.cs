using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.DependencyInjection;
using Npgsql;
using Pgvector.Npgsql;

namespace AccountingRag.Data;

public static class DataExtensions
{
    /// <summary>
    /// Registers an <see cref="AccountingRagDbContext"/> wired to the given
    /// connection string with pgvector type-mapping registered on the
    /// shared <see cref="NpgsqlDataSource"/>. EF Core delegates column
    /// (de)serialization to ADO.NET, so the data-source-level registration
    /// is sufficient.
    /// </summary>
    public static IServiceCollection AddAccountingRagDb(
        this IServiceCollection services, string connectionString)
    {
        var dsb = new NpgsqlDataSourceBuilder(connectionString);
        dsb.UseVector();
        var dataSource = dsb.Build();
        services.AddSingleton(dataSource);

        services.AddDbContext<AccountingRagDbContext>(opts =>
            opts.UseNpgsql(dataSource, npg => npg.UseVector()));

        return services;
    }
}
