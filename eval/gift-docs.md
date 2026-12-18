# Parcel & Posy API reference

Parcel & Posy delivers small gifts with a handwritten-style tag. This reference
covers the Gifts API: create a delivery, retrieve one, and list them.

Base URL: `https://api.parcelandposy.example`

A test deployment may use another base URL. Use the one you were given. All
paths below are relative to it.

## Authentication

Send your shop key in the `x-shop-key` header on every request to `/v2/gifts`.

`x-shop-key: <your shop key>`

A missing or wrong key returns `401` with the error kind `invalid_shop_key`.

## Requests and responses

Bodies are JSON. Send `content-type: application/json` on every `POST`; any
other content type returns `415`. A body larger than 256 KB returns `413`.
Unknown top-level fields in a request body are ignored.

## Create a gift delivery

`POST /v2/gifts`

| Field        | Type   | Required | Description                                                  |
| ------------ | ------ | -------- | ------------------------------------------------------------ |
| `recipient`  | object | yes      | Where the gift goes. See the address object below.           |
| `giver`      | object | yes      | Who sends it. Same shape as `recipient`.                     |
| `gift`       | string | yes      | One of `chocolates`, `tea`, `flowers`, `candle`.             |
| `note`       | string | yes      | Plain text for the gift tag, 1 to 280 characters.            |
| `deliver_on` | string | no       | Delivery date, `YYYY-MM-DD`. Defaults to 7 days from today.  |

The note is printed on the tag as text. Markup in it is shown as typed, never
interpreted.

### Address object

A flat object. Any field not listed here is an error.

| Field         | Required | Description                                    |
| ------------- | -------- | ---------------------------------------------- |
| `given_name`  | yes      | First name.                                    |
| `family_name` | no       | Last name.                                     |
| `street`      | yes      | Street and number.                             |
| `street_2`    | no       | Apartment, suite or similar.                   |
| `town`        | yes      | Town or city.                                  |
| `region`      | yes      | State or region code, for example `CA`.        |
| `postcode`    | yes      | Postal code. For country `US`: 5 digits or ZIP+4. |
| `country`     | yes      | Country code, for example `US`.                |

Every value is a non-empty string of at most 200 characters.

### Example request

`POST /v2/gifts` with headers `x-shop-key`, `content-type: application/json`
and `idempotency-key: new-year-2026-jane`:

```json
{
  "recipient": {"given_name": "Jane", "family_name": "Example",
    "street": "1 Example Street", "town": "Sampletown", "region": "CA",
    "postcode": "94000", "country": "US"},
  "giver": {"given_name": "Sam", "family_name": "Sender",
    "street": "2 Sample Road", "town": "Testville", "region": "CA",
    "postcode": "94001", "country": "US"},
  "gift": "chocolates",
  "note": "Happy New Year!",
  "deliver_on": "2026-12-31"
}
```

### Example response

`201 Created`

```json
{
  "object": "gift",
  "id": "gift_3f9a1c52d7e04b86a1c93e",
  "state": "scheduled",
  "test": true,
  "deliver_on": "2026-12-31",
  "created": "2026-12-18T10:00:00.000Z",
  "gift": "chocolates",
  "note": "Happy New Year!",
  "recipient": {"object": "address", "verified": true,
    "given_name": "Jane", "family_name": "Example",
    "street": "1 EXAMPLE ST", "town": "SAMPLETOWN", "region": "CA",
    "postcode": "94000-1234", "country": "US"},
  "giver": {"object": "address", "verified": true,
    "given_name": "Sam", "family_name": "Sender",
    "street": "2 SAMPLE RD", "town": "TESTVILLE", "region": "CA",
    "postcode": "94001-5678", "country": "US"},
  "tracking_url": "https://api.parcelandposy.example/gifts/gift_3f9a1c52d7e04b86a1c93e.html"
}
```

The response repeats both addresses in standardised form: `street` and
`street_2` in capitals with common words abbreviated (`STREET` becomes `ST`,
`ROAD` becomes `RD`), `town` and `region` in capitals, and a 5-digit US
`postcode` extended to ZIP+4. The names and the country are returned as sent.

The `tracking_url` opens the gift tag page. It needs no key.

## Retrieve a gift delivery

`GET /v2/gifts/{id}`

Returns the same object as the create response. An unknown id returns `404`
with the error kind `not_found`.

## List gift deliveries

`GET /v2/gifts`

Returns `{"object": "list", "data": [...]}`. `data` holds every delivery in the
order it was created, each in the same form as the create response.

## Idempotency

Send an `idempotency-key` header on `POST /v2/gifts` to make a retry safe. A
second request with the same key returns the first delivery again and creates
nothing new, even if the body differs. Without the header every request
creates a new delivery.

## Errors

Errors use one shape:

```json
{
  "object": "error",
  "error": { "type": "invalid_gift", "message": "gift 'socks' is not offered." }
}
```

`message` is meant for people and quotes the value that was refused.

| Status | `type`                   | Meaning                                              |
| ------ | ------------------------ | ---------------------------------------------------- |
| 400    | `invalid_json`           | The body is not JSON, or not a JSON object.          |
| 400    | `invalid_recipient`      | `recipient` is missing, malformed or has bad fields. |
| 400    | `invalid_giver`          | The same checks for `giver`.                         |
| 400    | `invalid_gift`           | `gift` is not one of the offered gifts.              |
| 400    | `invalid_note`           | `note` is not text of 1 to 280 characters.           |
| 400    | `invalid_date`           | `deliver_on` is not a real `YYYY-MM-DD` date.        |
| 401    | `invalid_shop_key`       | The `x-shop-key` header is missing or wrong.         |
| 404    | `not_found`              | No such resource.                                    |
| 413    | `payload_too_large`      | The body is larger than 256 KB.                      |
| 415    | `unsupported_media_type` | The content type is not `application/json`.         |

A refused request creates nothing.

## Test mode

Every delivery made through this deployment has `"test": true`. Nothing is
delivered. The gift tag page at `tracking_url` shows what would have been
sent.
