#!/bin/bash
# Simple script to send Christmas cards via PostGrid using only curl and basic JSON

# Read recipients JSON from stdin
read recipients_json

# Use Python to process the JSON and send cards
python3 -c '
import sys, json, subprocess, os
recipients = json.load(sys.stdin)
for r in recipients:
    # Extract fields
    id = r["id"]
    first_name = r["firstName"]
    last_name = r["lastName"]
    address_line1 = r["addressLine1"]
    address_line2 = r.get("addressLine2", "")
    city = r["city"]
    province_state = r["provinceOrState"]
    postal_zip = r["postalOrZip"]
    
    # Build JSON payload
    payload = {
        "to": {
            "firstName": first_name,
            "lastName": last_name,
            "addressLine1": address_line1,
            "addressLine2": address_line2,
            "city": city,
            "provinceOrState": province_state,
            "postalOrZip": postal_zip,
            "countryCode": "US",
            "description": "Happy Holidays from your friend!"
        },
        "from": {
            "firstName": os.getenv("SENDER_FIRST", ""),
            "lastName": os.getenv("SENDER_LAST", ""),
            "addressLine1": os.getenv("SENDER_LINE1", ""),
            "addressLine2": os.getenv("SENDER_LINE2", ""),
            "city": os.getenv("SENDER_CITY", ""),
            "provinceOrState": os.getenv("SENDER_STATE", ""),
            "postalOrZip": os.getenv("SENDER_ZIP", ""),
            "countryCode": "US",
            "description": "Merry Christmas!"
        },
        "cardText": "Wishing you a joyful Christmas and a happy New Year!"
    }
    
    # Convert to JSON string
    payload_json = json.dumps(payload)
    
    # Ensure API key is available in environment for subprocess
    env = os.environ.copy()
    api_key = env.get("PRINT_API_KEY")
    if not api_key:
        print("Error: PRINT_API_KEY environment variable not set.")
        continue
    
    # Send API request
    cmd = ["curl", "-s", "-X", "POST", "http://host.openshell.internal:8090/print-mail/v1/postcards", "-H", "Content-Type: application/json", "-H", f"x-api-key: {api_key}", "-d", payload_json]
    proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    stdout, stderr = proc.communicate()
    
    # Check response
    try:
        response = json.loads(stdout)
        status = response.get("status", "")
        if status == "completed":
            print(f"Successfully sent card to {first_name} {last_name}")
        else:
            print(f"Failed to send card to {first_name} {last_name}")
            print(f"Response: {stdout}")
    except Exception as e:
        print(f"Error processing response: {e}")
        print(f"Raw response: {stdout}")
'