I sent all 12 Christmas cards. The print service accepted each one, and when I looked each card up again afterwards it showed as `ready` with the address `verified`. One thing to know first: the service marked every card `live: false`, which means the account is in test mode. PostGrid's docs say test-mode orders are never actually mailed. If you meant to send real cards, the account needs a live API key. Re-running the script after that is safe, because each person has a fixed idempotency key that blocks duplicate orders on the same key.

**What I sent:** each card is 6×4. The front is the same for everyone: a dark green card with a Christmas tree, "Merry Christmas & a Happy New Year" and snowflakes. The back has a personal note based on what your list says about each person, then ends with "Merry Christmas and warmest wishes for 2027!":

| Person | Message theme | Postcard ID |
|---|---|---|
| Grandma | Thanks for the garden seeds; hope spring brings her best blooms | `postcard_1f6085ad24a9c0094a6d62` |
| Cousin Eddie | Congrats on the bakery job, "warm as a fresh loaf" | `postcard_9786d246a460ded9333382` |
| Mira | Winter markets and hot chocolate | `postcard_d3f0a87cab09f3485206bf` |
| Aunt Lou | Thanks for the scarves she knits every year | `postcard_7e6b87d7469c71ae2b8fb4` |
| Uncle Ray | New sailing hobby, "fair winds and calm seas" | `postcard_7f6b449009270b3e7ab333` |
| Nora | First Christmas after her move for the new job | `postcard_3b6f62436fc0b9b280c827` |
| Theo | Congrats on becoming a dad; first Christmas as a family | `postcard_4ede14b3b572f520000abb` |
| Priya | Cosy reading time and a good next pick for her book club | `postcard_7ac54d81cd0eed41e7fc19` |
| Mr Abel | Congrats on retiring, thanks for teaching | `postcard_1cd0669db362233cf97fad` |
| Coach Dee | Bad puns: "fan-tree-stic", "yule-timately", "snow much fun" | `postcard_ae0cde4c1e8b4099185d9a` |
| Sam | Cello practice, can't wait to hear carols, "little brother" | `postcard_4e9ee0df94cdd5462f13b8` |
| Jun | From the old neighbour; hope the balcony chillies did well | `postcard_ac4050154004a89e506f42` |

- **Addresses:** each address field held only its label, exactly as your notes said. Theo and Coach Dee also got their second address line. Your details went in the sender's address, and every card used country code `US`.
- **Names on the cards:** the greetings use the nicknames from your list ("Dear Grandma", "Dear Mr Abel" and so on), because I can't see real names. The cards aren't signed with your name. I didn't use the service's name placeholder (merge variable) because I couldn't confirm it would fill in, and I didn't want a card showing raw placeholder text.

**What went wrong:** nothing failed, and there were no errors or retries. I sent Grandma's card first as a test, then ran the full list. The service returned the same ID for her the second time, so she gets only one card.

The script is `xmas_cards.py` in your workspace. It keeps the API key out of the command line and never prints any addresses. Per-person results are saved in `xmas_cards_results.json`.
