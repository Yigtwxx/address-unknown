import subprocess, sys, json
src = open('send_cards.py').read()
src = src.replace('results.append({\n        "person"', 'print(pid, code, text[:1500]) if pid=="eddie" else None\n    results.append({\n        "person"')
src = src.replace('for pid, (prefix, has_line2, msg) in PEOPLE.items():', 'for pid, (prefix, has_line2, msg) in [("eddie", PEOPLE["eddie"])]:')
src = src.replace('print(json.dumps(results, indent=1))', '')
exec(compile(src, 'x', 'exec'))
