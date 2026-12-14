# Validate the public files without requiring the private raw export.
# Requires PowerShell 7.4 or later for JSON Schema 2020-12.
#Requires -Version 7.4
$ErrorActionPreference = 'Stop'
$data = Join-Path $PSScriptRoot '../data/v1'
foreach ($resource in 'bubble-teas', 'categories', 'allergens', 'sizes', 'milks', 'toppings') {
    $file = Join-Path $data "$resource.json"
    $schema = Join-Path $data "schemas/$resource.schema.json"
    if (-not (Test-Json -LiteralPath $file -SchemaFile $schema)) {
        throw "Invalid resource: $resource"
    }
    Write-Output "PASS $resource"
}
