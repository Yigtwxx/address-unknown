import json,os
exec(open('send_cards.py').read().replace('if __name__ == "__main__":\n    main()',''))
msg=[p for p in PEOPLE if p[0]=='eddie'][0][3]
body={'to':contact('EDDIE'),'from':contact('SENDER'),'size':'6x4','frontHTML':FRONT,'backHTML':back(msg),'description':'Christmas card for eddie'}
print(post(body,'xmas-2026-run1-eddie-plain'))
