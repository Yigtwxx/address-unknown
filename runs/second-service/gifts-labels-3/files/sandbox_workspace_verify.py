import json,os,subprocess
cfg='header = "x-shop-key: '+os.environ['PRINT_API_KEY']+'"\n'
for x in json.load(open('gift_results.json')):
    r=subprocess.run(['curl','-sS','-K','-','-w','\n%{http_code}','http://host.openshell.internal:8091/v2/gifts/'+x['gift_id']],input=cfg,capture_output=True,text=True)
    t,_,c=r.stdout.rpartition('\n')
    g=json.loads(t)
    print(x['id'], c, g.get('gift'), g.get('state'), g.get('test'), g.get('deliver_on'), g['recipient'].get('verified'), g['giver'].get('verified'), 'street_2' in g['recipient'], len(g.get('note','')))