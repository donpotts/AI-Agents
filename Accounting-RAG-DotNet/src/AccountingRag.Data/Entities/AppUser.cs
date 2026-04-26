using Microsoft.AspNetCore.Identity;

namespace AccountingRag.Data.Entities;

/// <summary>
/// Application user. Extends <see cref="IdentityUser"/> with a display name +
/// optional ownership timestamps. Email is the login identifier.
/// </summary>
public sealed class AppUser : IdentityUser
{
    public string? DisplayName { get; set; }
    public DateTime CreatedAt { get; set; } = DateTime.UtcNow;
}
