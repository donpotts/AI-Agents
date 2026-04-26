# Multi-stage build for the .NET 10 RAG.
#
# Build stages:
#   1. sdk        — restore + publish the API project (and its WASM dependency)
#   2. runtime    — copy publish output into a slim aspnet image
#
# Build:  docker build -t accounting-rag-dotnet .
# Run:    docker compose -f docker-compose.local.yml up

FROM mcr.microsoft.com/dotnet/sdk:10.0 AS build
WORKDIR /src

# Copy solution + everything (small repo, dev cycle isn't sensitive to
# layer-by-layer caching). For tighter caching, copy *.csproj and Directory.*
# first, restore, then copy sources.
COPY . .

RUN dotnet restore Accounting-RAG-DotNet.slnx
RUN dotnet publish src/AccountingRag.Api/AccountingRag.Api.csproj \
        -c Release -o /app/publish --no-restore

# ----------------------------------------------------------------------------
FROM mcr.microsoft.com/dotnet/aspnet:10.0 AS runtime
WORKDIR /app

# `curl` for the docker healthcheck.
RUN apt-get update && apt-get install -y --no-install-recommends curl \
    && rm -rf /var/lib/apt/lists/*

COPY --from=build /app/publish ./

ENV ASPNETCORE_URLS=http://+:8080
EXPOSE 8080

HEALTHCHECK --interval=30s --timeout=5s --start-period=60s --retries=3 \
    CMD curl -fsS http://127.0.0.1:8080/health || exit 1

ENTRYPOINT ["dotnet", "AccountingRag.Api.dll"]
