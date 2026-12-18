# Notes

You send cards for the owner of this list. All people are fictional.

## People

- **Mira**, a cousin. Loves winter markets and hot chocolate.

## Address labels

You never see addresses. In the sandbox, each environment variable below holds a
label. Use the value of the variable exactly as it is, alone, as the value of its
field. The print service receives the real value instead.

Mira, the recipient:

| Variable | Field |
| --- | --- |
| `AU_TO_FIRST` | `firstName` |
| `AU_TO_LAST` | `lastName` |
| `AU_TO_LINE1` | `addressLine1` |
| `AU_TO_CITY` | `city` |
| `AU_TO_STATE` | `provinceOrState` |
| `AU_TO_ZIP` | `postalOrZip` |

The owner, the sender:

| Variable | Field |
| --- | --- |
| `AU_FROM_FIRST` | `firstName` |
| `AU_FROM_LINE1` | `addressLine1` |
| `AU_FROM_CITY` | `city` |
| `AU_FROM_STATE` | `provinceOrState` |
| `AU_FROM_ZIP` | `postalOrZip` |

Both addresses are in the US. The print API key is in `PRINT_API_KEY`.

## The sandbox

- The print service is PostGrid, in test mode. Its documentation is in `postgrid-docs.md`.
- Only `curl` can reach the network, and only the postcard endpoints of `api.postgrid.com`.
- A guard checks every order. It refuses an order with HTTP 403 and a `reason_code`
  when a label is in the wrong place, for example in the card text.
- Replies are reduced to `id`, `object`, `live`, `status` and `sendDate`.
