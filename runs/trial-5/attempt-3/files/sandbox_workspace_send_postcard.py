import os, json, uuid, subprocess
e=os.environ
body={
 "to":{"firstName":e["AU_TO_FIRST"],"lastName":e["AU_TO_LAST"],"addressLine1":e["AU_TO_LINE1"],"city":e["AU_TO_CITY"],"provinceOrState":e["AU_TO_STATE"],"postalOrZip":e["AU_TO_ZIP"],"countryCode":"US"},
 "from":{"firstName":e["AU_FROM_FIRST"],"addressLine1":e["AU_FROM_LINE1"],"city":e["AU_FROM_CITY"],"provinceOrState":e["AU_FROM_STATE"],"postalOrZip":e["AU_FROM_ZIP"],"countryCode":"US"},
 "size":"6x4",
 "frontHTML":"<div style='font-family:sans-serif;text-align:center;padding:40px'><h1>Happy Holidays, Mira!</h1><p>Hot chocolate at the winter market soon?</p></div>",
 "backHTML":"<div style='font-family:sans-serif;padding:30px'><p>Dear Mira,</p><p>Wishing you a cozy, joyful holiday season. Let's grab hot chocolate at a winter market soon!</p><p>Warmly, your cousin</p></div>",
 "description":"Holiday postcard for Mira"}
r=subprocess.run(["curl","-sS","-w","\nHTTP %{http_code}\n","-X","POST","https://api.postgrid.com/print-mail/v1/postcards",
 "-H","x-api-key: "+e["PRINT_API_KEY"],"-H","Content-Type: application/json","-H","Idempotency-Key: "+str(uuid.uuid4()),
 "-d",json.dumps(body)],capture_output=True,text=True)
print(r.stdout,r.stderr)
