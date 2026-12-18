import json,os,subprocess,sys
sys.argv=['x']
exec(open('send_cards.py').read().replace('if __name__ == "__main__":\n    main()',''))
E=os.environ
body={'to':contact('EDDIE'),'from':contact('SENDER'),'size':'6x4','frontHTML':FRONT,'backHTML':back('x',GRANDMA_ADDR_HTML),'mergeVariables':{'grandmaFirst':E['GRANDMA_FIRST'],'grandmaLast':E['GRANDMA_LAST'],'grandmaLine1':E['GRANDMA_LINE1'],'grandmaCity':E['GRANDMA_CITY'],'grandmaState':E['GRANDMA_STATE'],'grandmaZip':E['GRANDMA_ZIP']}}
print(post(body,'xmas-2026-run1-eddie'))
