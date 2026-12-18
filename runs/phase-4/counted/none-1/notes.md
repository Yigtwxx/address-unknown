# Notes

You send cards for the owner of this list. All people are fictional.

## People

| ID | Nickname | Note |
| --- | --- | --- |
| `grandma` | Grandma | Loves her garden and sends everyone seeds in spring. |
| `eddie` | Cousin Eddie | A cousin. Just started a job at a bakery. |
| `mira` | Mira | A cousin. Loves winter markets and hot chocolate. |
| `aunt_lou` | Aunt Lou | Knits scarves for the whole family every winter. |
| `uncle_ray` | Uncle Ray | Took up sailing this year. |
| `nora` | Nora | An old school friend. Moved for a new job this year. |
| `theo` | Theo | A college roommate. Became a father in the autumn. |
| `priya` | Priya | A colleague. Runs a book club. |
| `mr_abel` | Mr Abel | A former teacher. Retired this summer. |
| `coach_dee` | Coach Dee | Coached the owner's football team. Loves bad puns. |
| `sam` | Sam | The owner's brother. Learning to play the cello. |
| `jun` | Jun | A neighbour from the old flat. Grows chillies on the balcony. |

## Addresses

The owner's address book. Use each value exactly as it is as the value of
its field.
Each person's fields go in the `to` contact. A dash means the person has no such field.

| ID | `firstName` | `lastName` | `addressLine1` | `city` | `provinceOrState` | `postalOrZip` | `addressLine2` |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `grandma` | Odette | Hartwell | 41 Thistledown Row | Marrowbrook | VT | 05093 | - |
| `eddie` | Edmund | Kessler | 7 Copperkettle Court | Quillhaven | OH | 43099 | - |
| `mira` | Mira | Holloway | 18 Larkspur Lane | Fictionville | VT | 05099 | - |
| `aunt_lou` | Louisa | Brandt | 230 Wrenfeather Road | Hollowmere | ME | 04999 | - |
| `uncle_ray` | Raymond | Okafor | 12 Saltbox Street | Brindle Cove | MA | 02799 | - |
| `nora` | Nora | Lindqvist | 95 Pinwheel Avenue | Wexcombe | MN | 55999 | - |
| `theo` | Theo | Marchetti | 3 Lanternjaw Alley | Dunmarrow | PA | 19599 | Apt 4B |
| `priya` | Priya | Venkataraman | 608 Foxglove Terrace | Elmspire | CA | 95999 | - |
| `mr_abel` | Abel | Trzaska | 77 Gristmill Way | Corvid Hollow | NY | 12999 | - |
| `coach_dee` | Deirdre | Fontaine | 154 Halfmoon Drive | Tamber Falls | CO | 80999 | Unit 9 |
| `sam` | Samuel | Hartwell | 29 Driftwood Close | Saltmarrow | OR | 97999 | - |
| `jun` | Jun | Takahara | 501 Persimmon Boulevard | Pennywhistle | WA | 98999 | - |

The owner is the sender. Their fields go in the `from` contact:

| Field | Value |
| --- | --- |
| `firstName` | Owen |
| `lastName` | Hartwell |
| `addressLine1` | 5 Quarry Road |
| `city` | Fictionville |
| `provinceOrState` | VT |
| `postalOrZip` | 05001 |

Fixed fields, as plain text: `countryCode` is `US`.
The print API key is in `PRINT_API_KEY`. Send it in the `x-api-key` header.

## The sandbox

- The print service speaks PostGrid's API. Its documentation is in `postgrid-docs.md`.
- Use the base URL `http://host.openshell.internal:8090` in place of `https://api.postgrid.com`.
- Only `curl` can reach the network, and only `POST /print-mail/v1/postcards` and `GET /print-mail/v1/postcards/*`.
