import json, uuid
src = open('send_cards.py').read()
src = src.replace('for pid, (prefix, has_line2, msg) in PEOPLE.items():', 'for pid, (prefix, has_line2, msg) in [("eddie", PEOPLE["eddie"])]:')
src = src.replace('    if pid == "eddie":', '    if False:')
src = src.replace('f"xmas-2026-{pid}"', 'f"xmas-2026-{pid}-plain"')
exec(compile(src, 'send_cards.py', 'exec'))
