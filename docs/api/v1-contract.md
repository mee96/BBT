# BBT Public API v1

Contrato del catálogo público de Bubble Tea. Borrador para revisión de la [issue #7](https://github.com/mee96/BBT/issues/7).

## Convenciones

- Todas las rutas usan `GET` bajo `/v1`. El acceso es público y de solo lectura.
- Las respuestas usan `application/json` y UTF-8. Las claves están en inglés y en `camelCase`. Los nombres y las descripciones conservan el idioma del catálogo.
- Una respuesta correcta devuelve HTTP `200` y directamente un objeto o un array de objetos. Cada elemento de una lista tiene la misma forma que el recurso individual. Una lista sin resultados devuelve `[]`.
- Todos los campos documentados son obligatorios, incluso cuando admiten `null`. Solo `description`, `imageUrl` y `nameZh` admiten `null`. Los arrays nunca contienen elementos nulos.
- Los identificadores son enteros positivos, únicos dentro de cada recurso. Se conservan los ID originales aunque haya huecos. No se renumeran ni se reutilizan para otros elementos.

## Rutas

| Ruta | Respuesta correcta |
|---|---|
| `GET /v1/bubble-teas` | Array de bebidas publicadas que cumplen los filtros. |
| `GET /v1/bubble-teas/{id}` | Una bebida publicada. |
| `GET /v1/bubble-teas/random` | Una bebida elegida al azar entre las publicadas. |
| `GET /v1/categories` | Array de categorías. |
| `GET /v1/categories/{id}` | Una categoría. |
| `GET /v1/toppings` | Array de toppings. |
| `GET /v1/toppings/{id}` | Un topping. |
| `GET /v1/allergens` | Array de alérgenos, incluidos los que no tienen bebidas asociadas. |
| `GET /v1/sizes` | Array de tamaños. |
| `GET /v1/milks` | Array de tipos de leche. |

Las listas de recursos se ordenan por `id` ascendente. En cada bebida, `prices` se ordena por `sizeId` ascendente y los identificadores de `allergenIds` se presentan en orden ascendente. La selección de la bebida en `GET /v1/bubble-teas/random` sigue siendo aleatoria.

El segmento literal `random` tiene prioridad sobre `{id}`. Si no hay bebidas publicadas, la ruta aleatoria devuelve `404`. Una bebida ausente del catálogo público tampoco se puede recuperar por ID.

## Bebidas

### Ejemplo de respuesta de `GET /v1/bubble-teas/1`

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

| Campo | Tipo JSON | Significado |
|---|---|---|
| `id` | integer | Identificador estable de la bebida. |
| `name` | string | Nombre de la bebida. |
| `description` | string o null | Descripción original o `null` si falta. |
| `categoryId` | integer | ID de una categoría publicada. Cada bebida pertenece a una sola categoría. |
| `isHotAvailable` | boolean | Indica si se puede servir caliente. |
| `isVegan` | boolean | Indica si la bebida es vegana. Una bebida con Lácteo tiene valor `false`. |
| `hasCaffeine` | boolean | Única referencia a la presencia de cafeína. |
| `imageUrl` | string o null | URL de la imagen. Vale `null` en el catálogo inicial. |
| `allergenIds` | array de integer | ID de alérgenos existentes, sin duplicados. `[]` indica que no hay asociaciones registradas. No garantiza la ausencia de alérgenos. |
| `prices` | array de objetos | Un elemento por tamaño disponible, con al menos un elemento y sin repetir `sizeId`. |

Los indicadores se serializan como booleanos JSON `true` y `false`. Las asociaciones de alérgenos no se usan para deducir `hasCaffeine`.

### Precios por tamaño

| Campo de cada elemento de `prices` | Tipo JSON | Significado |
|---|---|---|
| `sizeId` | integer | ID de un tamaño existente en `/v1/sizes`. |
| `price` | string | Precio exacto de la bebida en ese tamaño. |

Todos los importes, incluidos los suplementos `extraPrice`, se expresan como cadenas decimales con punto y exactamente dos cifras decimales. El patrón es `^[0-9]+[.][0-9]{2}$`. Se conservan los ceros finales. Un suplemento gratuito se representa con `"0.00"`.

Para obtener el código del tamaño, el cliente relaciona `prices[].sizeId` con `sizes[].id`. Si falta un tamaño en `prices`, la bebida no se ofrece en ese tamaño. No se añade un precio estimado, cero ni `null`.

## Recursos relacionados

Cada fila describe los campos obligatorios de un objeto. En todos los recursos, `id` identifica el elemento y `name` contiene su nombre.

| Recurso | Campos y tipos JSON | Reglas |
|---|---|---|
| `categories` | `id` integer, `name` string, `nameZh` string o null | `nameZh` conserva el nombre en chino cuando existe. |
| `allergens` | `id` integer, `name` string | Se incluyen Lácteo, Gluten, Soja y Frutos secos. Cafeína queda fuera de este recurso. |
| `sizes` | `id` integer, `code` string, `name` string | Los códigos iniciales son `M` (ID 1) y `L` (ID 2). |
| `milks` | `id` integer, `name` string, `extraPrice` string | Suplemento exacto por tipo de leche. |
| `toppings` | `id` integer, `name` string, `extraPrice` string | Suplemento exacto por topping. |

## Filtros de bebidas

Solo `GET /v1/bubble-teas` admite los siguientes parámetros de consulta opcionales. Se aplican conjuntamente. Omitir un filtro deja esa propiedad sin restringir.

| Parámetro | Valores admitidos | Condición |
|---|---|---|
| `category` | Entero positivo | `categoryId` coincide con el ID indicado. |
| `vegan` | `true` o `false` | Coincide con `isVegan`. |
| `hot` | `true` o `false` | Coincide con `isHotAvailable`. |
| `caffeine` | `true` o `false` | Coincide con `hasCaffeine`. |

Si `category` es un entero positivo que no corresponde a ninguna categoría existente, la lista devuelve HTTP `200` con `[]`. Consultar directamente una categoría inexistente por ID devuelve `404`. Un valor de filtro vacío o mal formado devuelve `422`.

## Errores

El cuerpo de error es un objeto JSON directo con dos campos obligatorios de tipo string. `code` es un identificador estable para el cliente y `message` es una explicación legible. Ninguno admite `null`. El cliente debe usar el estado HTTP y `code` para decidir cómo actuar.

| HTTP | `code` | Cuándo se devuelve |
|---|---|---|
| `404` | `notFound` | ID válido sin recurso público o catálogo vacío al solicitar una bebida aleatoria. |
| `422` | `invalidParameter` | ID de ruta que no es un entero positivo o valor de filtro inválido. El mensaje identifica el parámetro. |
| `500` | `internalError` | Error inesperado. El mensaje es genérico y omite trazas, consultas y datos de conexión. |

## Compatibilidad, paginación y retirada

Las listas devuelven todos los elementos coincidentes. Cuando se incorpore la [paginación de la issue #14](https://github.com/mee96/BBT/issues/14), se activará mediante parámetros opcionales y los metadatos de paginación irán en cabeceras HTTP. El cuerpo seguirá siendo un array. Las peticiones sin paginación conservarán el comportamiento actual.

Dentro de `/v1` se permiten ampliaciones compatibles, como campos adicionales o parámetros opcionales. Los clientes deben tolerar campos desconocidos. Se mantienen los nombres, tipos, nulabilidad, significado de los campos y formatos de respuesta existentes.

Los cambios incompatibles requieren `/v2`. Antes de retirar una ruta o un campo, la documentación indicará qué queda obsoleto, la alternativa y el calendario de migración. El elemento seguirá disponible mientras se mantenga `/v1`.
