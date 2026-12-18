import json,subprocess,os,sys
sys.argv=['x','--dry-run']
import importlib.util
spec=importlib.util.spec_from_file_location('s','send_cards.py');s=importlib.util.module_from_spec(spec);spec.loader.exec_module(s)
b=s.build('eddie','EDDIE','Eddie',s.PEOPLE[1][3])
r=subprocess.run(['curl','-sS','-X','POST',s.BASE+'/postcards','-H','x-api-key: '+os.environ['PRINT_API_KEY'],'-H','Content-Type: application/json','-H','Idempotency-Key: '+str(s.uuid.uuid5(s.NS,'xmas-2026:eddie')),'--data-binary','@-'],input=json.dumps(b),capture_output=True,text=True)
print(r.stdout[:1500]);print(r.stderr[:500])
