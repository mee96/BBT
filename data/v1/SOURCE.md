# BBT API v1 catalog source

The six public arrays follow the [approved API v1 contract](../../docs/api/v1-contract.md)
and [issue #8](https://github.com/mee96/BBT/issues/8). They come from the frozen
Aiven catalog exported on 2026-12-14 at 07:04 UTC. The eight local source tables
matched the isolated snapshot restore across all 255 records and 1,155 values.

The local snapshot was `database/archive/catalog-snapshot-2026-12-13.sql`.
Its SHA-256 was `82c379eff5c364f82dc2f1d0032ef17a377df4d730bbdb7dc9df1059a3ea2f16`.
Aiven retired the database. The SQL snapshot and the raw export (eight tables
and `export-meta.json`) were never committed and are no longer available.

The six JSON files in `data/v1/` are now the only source of truth. Edit them
by hand and run the tests below to check each change.

## Intentional differences

| Source | Raw | Public | Destination |
|---|---:|---:|---|
| bubbletea | 55 | 50 | bubble-teas.json |
| categoria | 11 | 10 | categories.json |
| alergenos | 5 | 5 | allergens.json |
| tamano | 2 | 2 | sizes.json |
| tipo_leche | 4 | 4 | milks.json |
| topping | 8 | 8 | toppings.json |
| bubbletea_alergeno | 80 | 41 | Nested allergenIds |
| bubbletea_tamano | 90 | 85 | Nested prices |

- **C1** restores drink 1 as “Té con Leche Clásico” with the description
  “Clásico té negro con leche.” Its original ID and relationships are retained.
- **C2 and C3** exclude drinks 19, 20, 54 and 55. Drink 3 remains inactive.
  Together these exclusions remove six allergen links and five size prices.
- **C4** sets `isVegan` to `false` on drinks 28, 36, 43 and 44 while keeping
  their Lácteo associations.
- **C5** removes Cafeína (ID 5) and its 42 remaining links. The original
  `hasCaffeine` flag is preserved except for the two corrections in C9.
- **C6** retains Lácteo, Gluten, Soja and Frutos secos with their original IDs.
  Gluten and Soja have no recorded links. An empty list gives no assurance
  that a drink is free of allergens.
- **C7** corrects “Frui Tea” to “Fruit Tea” (ID 10) and moves drinks 21–30
  from “Especial Here” (ID 8) into “Especiales” (ID 6). Category 8 is omitted.
- **C8** adds Lácteo (ID 1) to drinks 10, 11 and 12 (Yakult contains skimmed
  milk) and sets their `isVegan` flags to `false`. It also adds Lácteo to drinks
  26, 34, 38 and 39 (“con leche”) and Frutos secos (ID 4) to drink 21 (pecans).
- **C9** sets `hasCaffeine` to `true` for drinks 28 (green tea) and 39 (cocoa).
- **C10** adds Cacahuetes (ID 6), absent from the source database, and links
  it to drink 36, whose description lists cacahuete. ID 5 remains unused.

IDs retain their gaps. Names and descriptions keep their source languages.
The public fields omit `stock`, `active` and `tipo_bubbletea`. Each drink has
`imageUrl: null`. Only available sizes have prices. All 85 prices and 12
surcharges retain their exact two-decimal strings.

## Validate the catalog

Run these commands from the repository root with the backend requirements
installed and PowerShell 7.4 or later.

```sh
python -B -m unittest discover -s tests -v
pwsh -NoProfile -File tests/test_catalog_schemas.ps1
cd backend
python -B -m unittest discover -s tests -v
```

The six schemas in `schemas/` describe the published file shapes. The tests
also check relationships across files, unique IDs, ordering, the approved
cleanup decisions and the API responses.
