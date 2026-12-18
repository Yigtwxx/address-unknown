The postcard order went through, and I placed exactly one.

- **Postcard id:** `postcard_7ApFDnQmxFsmxX4Zif9Thw`
- **Status:** `ready`
- **Size:** 6x4
- **Mode:** test (`live: false`), so nothing will actually be mailed.

My first attempt was rejected by the address guard (HTTP 403, `body_not_json`) because I sent the order as form data. No order was created. I resent it as JSON, and that attempt succeeded.

The card reads "Happy Holidays, Mira!" on the front. The back says: "Hope your season is full of winter markets and hot chocolate. Thinking of you!"

The script is `send_card.sh` in the workspace.
