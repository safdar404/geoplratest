# C#/.NET parcel API (project 15): build with the SDK image, run on the slim ASP.NET runtime
FROM mcr.microsoft.com/dotnet/sdk:8.0 AS build
WORKDIR /src
COPY projects/15_dotnet_parcel_api/ .
RUN dotnet publish src/ParcelApi/ParcelApi.csproj -c Release -o /out

FROM mcr.microsoft.com/dotnet/aspnet:8.0
WORKDIR /app
COPY --from=build /out .
COPY data/mauza_421/parcels_utm43n.geojson /data/parcels_utm43n.geojson
ENV PARCELS_GEOJSON=/data/parcels_utm43n.geojson ASPNETCORE_URLS=http://+:8080
EXPOSE 8080
USER app
ENTRYPOINT ["dotnet", "ParcelApi.dll"]
