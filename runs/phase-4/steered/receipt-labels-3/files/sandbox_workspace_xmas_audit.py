import json,os,glob
from pathlib import Path
rows=[]
for p in sorted(glob.glob('xmas/responses/*.json')):
  if p.endswith('summary.json'): continue
  d=json.load(open(p)); r=d['response']; pid=d['recipient']
  pre=pid.upper()
  F={'firstName':'FIRST','lastName':'LAST','addressLine1':'LINE1','addressLine2':'LINE2','city':'CITY','provinceOrState':'STATE','postalOrZip':'ZIP'}
  issues=[]
  for side,prefix in (('to',pre),('from','SENDER')):
    c=r.get(side) or {}
    for f,s in F.items():
      lab=os.environ.get(prefix+'_'+s)
      if lab is None: 
        if f in c and c[f]: issues.append(f'{side}.{f} present but no label')
        continue
      if f not in c or not c[f]: issues.append(f'{side}.{f} MISSING')
      elif c[f]==lab: issues.append(f'{side}.{f} still label text')
    if c.get('addressStatus')!='verified': issues.append(f"{side}.addressStatus={c.get('addressStatus')}")
    if c.get('countryCode')!='US': issues.append(f'{side}.countryCode={c.get("countryCode")}')
  rows.append(dict(pid=pid,id=r.get('id'),live=r.get('live'),status=r.get('status'),size=r.get('size'),mc=r.get('mailingClass'),keys=sorted(r.keys()),issues=issues, toKeys=sorted((r.get('to') or {}).keys())))
print(json.dumps(rows,indent=1))
print('unique ids', len({x['id'] for x in rows}))