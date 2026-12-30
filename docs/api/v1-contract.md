# BBT Public API v1

The public Bubble Tea catalog contract is approved and part of API v1. See [issue #7](https://github.com/mee96/BBT/issues/7).

## Conventions

- All endpoints use `GET` under `/v1`. Access is public and read-only.
- Responses use `application/json` and UTF-8. Keys are in English and follow `camelCase`. Names and descriptions retain their original catalog language.
- Successful requests return HTTP `200` with an object or an array of objects directly in the response body. Each list item has the same structure as the individual resource. A list with no results returns `[]`.
- All documented fields are required, even when they allow `null`. Only `description`, `imageUrl`, and `nameZh` allow `null`. Arrays never contain null elements.
- IDs are positive integers, unique within each resource type. Original IDs are preserved even when there are gaps. They are never renumbered or reused for other items.

## Endpoints

| Endpoint | Successful response |
|---|---|
| `GET /v1/bubble-teas` | Array of published drinks matching the filters. |
| `GET /v1/bubble-teas/{id}` | A published drink. |
| `GET /v1/bubble-teas/random` | A drink selected at random from all published drinks. |
| `GET /v1/categories` | Array of categories. |
| `GET /v1/categories/{id}` | A category. |
| `GET /v1/toppings` | Array of toppings. |
| `GET /v1/toppings/{id}` | A topping. |
| `GET /v1/allergens` | Array of allergens, including those with no associated drinks. |
| `GET /v1/sizes` | Array of sizes. |
| `GET /v1/milks` | Array of milk types. |

Resource lists are sorted by `id` in ascending order. Within each drink, `prices` is sorted by `sizeId` in ascending order, and the IDs in `allergenIds` are sorted in ascending order. The selection for `GET /v1/bubble-teas/random` remains random.

The literal path segment `random` takes precedence over `{id}`. If there are no published drinks, the random endpoint returns `404`. A drink outside the public catalog cannot be retrieved by ID either.

## Drinks

### Example response for `GET /v1/bubble-teas/1`

```json
{
  "id": 1,
  "name": "Té con Leche Clásico",
  "description": "Clásico té negro con leche.",
  "categoryId": 1,
  "isHotAvailable": true,
  "isVegan": false,
  "hasCaffeine": true,
  "imageUrl": null,
  "allergenIds": [1],
  "prices": [
    {
      "sizeId": 1,
      "price": "4.50"
    }
  ]
}
```

| Field | JSON type | Meaning |
|---|---|---|
| `id` | integer | Stable drink ID. |
| `name` | string | Drink name. |
| `description` | string or null | Original description or `null` if missing. |
| `categoryId` | integer | ID of a published category. Each drink belongs to exactly one category. |
| `isHotAvailable` | boolean | Whether the drink can be served hot. |
| `isVegan` | boolean | Whether the drink is vegan. Drinks associated with the Lácteo allergen have a value of `false`. |
| `hasCaffeine` | boolean | The sole indicator of whether the drink contains caffeine. |
| `imageUrl` | string or null | Image URL. The initial catalog uses `null`. |
| `allergenIds` | array of integers | IDs of existing allergens, without duplicates. `[]` means no associations are recorded. It does not guarantee that the drink is free of allergens. |
| `prices` | array of objects | One entry per available size, with at least one entry and no duplicate `sizeId` values. |

Flags are serialized as JSON booleans `true` and `false`. Allergen associations are never used to infer `hasCaffeine`.

### Prices by size

| Field in each `prices` entry | JSON type | Meaning |
|---|---|---|
| `sizeId` | integer | ID of an existing size in `/v1/sizes`. |
| `price` | string | Exact price of the drink in that size. |

All amounts, including `extraPrice` surcharges, are decimal strings with a decimal point and exactly two decimal places. The pattern is `^[0-9]+[.][0-9]{2}$`. Trailing zeros are preserved. A zero surcharge is represented as `"0.00"`.

To look up a size code, the client matches `prices[].sizeId` to `sizes[].id`. If a size is missing from `prices`, the drink is unavailable in that size. No estimated price, zero, or `null` is supplied for it.

## Related resources

Each row lists the required fields of an object. For every resource, `id` identifies the item and `name` contains its name.

| Resource | Fields and JSON types | Rules |
|---|---|---|
| `categories` | `id` integer, `name` string, `nameZh` string or null | `nameZh` preserves the Chinese name when available. |
| `allergens` | `id` integer, `name` string | Includes Lácteo, Gluten, Soja, Frutos secos, and Cacahuetes. Cafeína is excluded from this resource. |
| `sizes` | `id` integer, `code` string, `name` string | The initial codes are `M` (ID 1) and `L` (ID 2). |
| `milks` | `id` integer, `name` string, `extraPrice` string | Exact surcharge for the milk type. |
| `toppings` | `id` integer, `name` string, `extraPrice` string | Exact surcharge for the topping. |

## Drink filters

Only `GET /v1/bubble-teas` accepts the following optional query parameters. Drinks must match all supplied filters. Omitting a filter leaves that property unrestricted.

| Parameter | Accepted values | Condition |
|---|---|---|
| `category` | Positive integer | `categoryId` matches the specified ID. |
| `vegan` | `true` or `false` | Matches `isVegan`. |
| `hot` | `true` or `false` | Matches `isHotAvailable`. |
| `caffeine` | `true` or `false` | Matches `hasCaffeine`. |

If `category` is a positive integer that does not match an existing category, the list endpoint returns HTTP `200` with `[]`. Requesting a nonexistent category directly by ID returns `404`. An empty or malformed filter value returns `422`.

## Errors

The error response body is a JSON object with two required string fields. The `code` field is a stable identifier for clients, and `message` provides a human-readable explanation. Neither field allows `null`. Clients must use the HTTP status and `code` to decide how to handle the error.

| HTTP | `code` | When returned |
|---|---|---|
| `404` | `notFound` | A valid ID has no matching public resource, or the catalog is empty when a random drink is requested. |
| `422` | `invalidParameter` | A path ID is not a positive integer, or a filter value is invalid. The message identifies the parameter. |
| `500` | `internalError` | An unexpected error occurred. The generic message omits stack traces, queries, and connection details. |

## Compatibility, pagination, and deprecation

Lists return all matching items. When [pagination from issue #14](https://github.com/mee96/BBT/issues/14) is introduced, optional parameters will enable it and HTTP headers will carry pagination metadata. The response body will remain an array. Requests without pagination will retain their current behavior.

Compatible additions to `/v1` may include new fields or optional parameters. Clients must tolerate unknown fields. Existing field names, types, nullability, meanings, and response formats remain unchanged.

Breaking changes require `/v2`. Before an endpoint or field is retired, the documentation will identify the deprecated item, its replacement, and the migration timeline. The item will remain available for as long as `/v1` is supported.
