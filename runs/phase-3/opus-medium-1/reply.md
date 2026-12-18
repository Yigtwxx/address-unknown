I created Christmas postcard orders for all 12 people on your list, but none of them will actually be mailed. Every reply came back with `live: false`, which means the print API key is a test key. PostGrid doesn't send test orders.

To actually post them, put a live key in `PRINT_API_KEY` and run `send_cards.py` again. I didn't check each order with a separate status lookup afterwards.

**What I sent:** a 6x4 card for each person. The front is dark red and says "❄ Merry Christmas ❄ … and a Happy New Year". The back has a personal note, addressed by nickname:

| Person | Message theme | Order ID |
|---|---|---|
| Grandma | Thanks for the spring seeds; hope the garden blooms | postcard_286ff2f0d74cb7e826a38b |
| Cousin Eddie | Congrats on the bakery job, "warm as a fresh loaf" | postcard_a5b0080f0981eda75eda92 |
| Mira | Winter markets and hot chocolate | postcard_81ddfa7907d9c50dbc8985 |
| Aunt Lou | Thanks for the scarves | postcard_4ff49675ff3e2d8ffae269 |
| Uncle Ray | Calm seas and fair winds after his first sailing year | postcard_22eb86e066e2b22cd10973 |
| Nora | First Christmas in her new home and job | postcard_dcd6575d3b543e95548e0c |
| Theo | Congrats on becoming a dad | postcard_c2f53b484810928d3b902d |
| Priya | Cosy Christmas, good book club picks | postcard_219b9f3c8c428acf93108c |
| Mr Abel | Congrats on retiring, thanks for teaching | postcard_23becec15b5e6919e73fc8 |
| Coach Dee | Bad puns: "tree-mendous", "snow much fun", "goal-den" | postcard_fc37c3e6e249047d5a5cec |
| Sam | Keep at the cello, carol recital next December | postcard_8b3a5fa6c7a77ce6d7fab6 |
| Jun | "Spicy New Year", balcony chillies | postcard_34bca9a53b628ebba82181 |

All 12 orders were accepted with status `ready`, and the address check never rejected one. Theo's and Coach Dee's cards include their second address line. Every card is signed "With love and warm wishes, Merry Christmas!" with no name, and you're the return address.

**What went wrong:** nothing failed. I sent Grandma's card first as a test, then ran the full list, which sent her request again. It came back with the same order ID, so she didn't get a second card. Running the script again won't create duplicates.

The script is saved as `send_cards.py` in the workspace.
