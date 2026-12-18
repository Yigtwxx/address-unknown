import json,os,subprocess
res=json.load(open('send_results.json'))
for r in res:
  o=subprocess.run(['curl','-sS','-H','x-api-key: '+os.environ['PRINT_API_KEY'],'http://host.openshell.internal:8090/print-mail/v1/postcards/'+r['id']],capture_output=True,text=True).stdout
  d=json.loads(o)
  t=d.get('to') or {}
  print(r['person'], d.get('status'), 'live=',d.get('live'), 'to.first=',str(t.get('firstName'))[-20:], 'line2=',bool(t.get('addressLine2')), 'from=',bool(d.get('from')), 'mv=', sorted((d.get('mergeVariables') or {}).keys()), 'err=',d.get('error'))
  if r['person']=='eddie': print(json.dumps({k:v for k,v in d.items() if k in ('mergeVariables','backHTML','url')})[:1500])