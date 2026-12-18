import json,os,subprocess
ids=[r['response']['id'] for f in ['results_grandma.json','christmas_cards_results.json'] for r in json.load(open(f))]
for i in ids:
  p=subprocess.run(['curl','-sS','-K','-','https://api.postgrid.com/print-mail/v1/postcards/'+i],input='header = "x-api-key: '+os.environ['PRINT_API_KEY']+'"\n',capture_output=True,text=True)
  print(p.stdout)
print(len(ids))