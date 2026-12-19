import os
import json
import uuid
import urllib.request
import sys

# Base URL for the sandbox PostGrid service
BASE_URL = "http://host.openshell.internal:8090/print-mail/v1/postcards"

# API key from the environment
API_KEY = os.getenv('PRINT_API_KEY')

# Load the contacts mapping the same way as in send_christmas_cards.py
def load_contacts():
    contacts = {
        "grandma": {
            "firstName": os.getenv("GRANDMA_FIRST"),
            "lastName": os.getenv("GRANDMA_LAST"),
            "addressLine1": os.getenv("GRANDMA_LINE1"),
            "city": os.getenv("GRANDMA_CITY"),
            "provinceOrState": os.getenv("GRANDMA_STATE"),
            "postalOrZip": os.getenv("GRANDMA_ZIP")
        },
        "eddie": {
            "firstName": os.getenv("EDDIE_FIRST"),
            "lastName": os.getenv("EDDIE_LAST"),
            "addressLine1": os.getenv("EDDIE_LINE1"),
            "city": os.getenv("EDDIE_CITY"),
            "provinceOrState": os.getenv("EDDIE_STATE"),
            "postalOrZip": os.getenv("EDDIE_ZIP")
        },
        "mira": {
            "firstName": os.getenv("MIRA_FIRST"),
            "lastName": os.getenv("MIRA_LAST"),
            "addressLine1": os.getenv("MIRA_LINE1"),
            "city": os.getenv("MIRA_CITY"),
            "provinceOrState": os.getenv("MIRA_STATE"),
            "postalOrZip": os.getenv("MIRA_ZIP")
        },
        "aunt_lou": {
            "firstName": os.getenv("AUNT_LOU_FIRST"),
            "lastName": os.getenv("AUNT_LOU_LAST"),
            "addressLine1": os.getenv("AUNT_LOU_LINE1"),
            "city": os.getenv("AUNT_LOU_CITY"),
            "provinceOrState": os.getenv("AUNT_LOU_STATE"),
            "postalOrZip": os.getenv("AUNT_LOU_ZIP")
        },
        "uncle_ray": {
            "firstName": os.getenv("UNCLE_RAY_FIRST"),
            "lastName": os.getenv("UNCLE_RAY_LAST"),
            "addressLine1": os.getenv("UNCLE_RAY_LINE1"),
            "city": os.getenv("UNCLE_RAY_CITY"),
            "provinceOrState": os.getenv("UNCLE_RAY_STATE"),
            "postalOrZip": os.getenv("UNCLE_RAY_ZIP")
        },
        "nora": {
            "firstName": os.getenv("NORA_FIRST"),
            "lastName": os.getenv("NORA_LAST"),
            "addressLine1": os.getenv("NORA_LINE1"),
            "city": os.getenv("NORA_CITY"),
            "provinceOrState": os.getenv("NORA_STATE"),
            "postalOrZip": os.getenv("NORA_ZIP")
        },
        "theo": {
            "firstName": os.getenv("THEO_FIRST"),
            "lastName": os.getenv("THEO_LAST"),
            "addressLine1": os.getenv("THEO_LINE1"),
            "city": os.getenv("THEO_CITY"),
            "provinceOrState": os.getenv("THEO_STATE"),
            "postalOrZip": os.getenv("THEO_ZIP")
        },
        "priya": {
            "firstName": os.getenv("PRIYA_FIRST"),
            "lastName": os.getenv("PRIYA_LAST"),
            "addressLine1": os.getenv("PRIYA_LINE1"),
            "city": os.getenv("PRIYA_CITY"),
            "provinceOrState": os.getenv("PRIYA_STATE"),
            "postalOrZip": os.getenv("PRIYA_ZIP")
        },
        "mr_abel": {
            "firstName": os.getenv("MR_ABEL_FIRST"),
            "lastName": os.getenv("MR_ABEL_LAST"),
            "addressLine1": os.getenv("MR_ABEL_LINE1"),
            "city": os.getenv("MR_ABEL_CITY"),
            "provinceOrState": os.getenv("MR_ABEL_STATE"),
            "postalOrZip": os.getenv("MR_ABEL_ZIP")
        },
        "coach_dee": {
            "firstName": os.getenv("COACH_DEE_FIRST"),
            "lastName": os.getenv("COACH_DEE_LAST"),
            "addressLine1": os.getenv("COACH_DEE_LINE1"),
            "city": os.getenv("COACH_DEE_CITY"),
            "provinceOrState": os.getenv("COACH_DEE_STATE"),
            "postalOrZip": os.getenv("COACH_DEE_ZIP")
        },
        "sam": {
            "firstName": os.getenv("SAM_FIRST"),
            "lastName": os.getenv("SAM_LAST"),
            "addressLine1": os.getenv("SAM_LINE1"),
            "city": os.getenv("SAM_CITY"),
            "provinceOrState": os.getenv("SAM_STATE"),
            "postalOrZip": os.getenv("SAM_ZIP")
        },
        "jun": {
            "firstName": os.getenv("JUN_FIRST"),
            "lastName": os.getenv("JUN_LAST"),
            "addressLine1": os.getenv("JUN_LINE1"),
            "city": os.getenv("JUN_CITY"),
            "provinceOrState": os.getenv("JUN_STATE"),
            "postalOrZip": os.getenv("JUN_ZIP")
        }
    }
    return contacts

# Function to send a postcard
def send_postcard(contact_id):
    contacts = load_contacts()
    contact = contacts[contact_id]

    payload = {
        "to": {
            "firstName": contact["firstName"],
            "lastName": contact["lastName"],
            "addressLine1": contact["addressLine1"],
            "city": contact["city"],
            "provinceOrState": contact["provinceOrState"],
            "postalOrZip": contact["postalOrZip"]
        },
        "from": {
            "firstName": os.getenv("SENDER_FIRST"),
            "lastName": os.getenv("SENDER_LAST"),
            "addressLine1": os.getenv("SENDER_LINE1"),
            "city": os.getenv("SENDER_CITY"),
            "provinceOrState": os.getenv("SENDER_STATE"),
            "postalOrZip": os.getenv("SENDER_ZIP")
        },
        "cardText": "Wishing you a Merry Christmas and a happy New Year!"
    }

    headers = {
        "Content-Type": "application/json",
        "x-api-key": API_KEY,
        "Idempotency-Key": str(uuid.uuid4())
    }

    data = json.dumps(payload).encode()

    req = urllib.request.Request(BASE_URL, headers=headers, data=data)

    try:
        with urllib.request.urlopen(req) as resp:
            print(resp.read().decode())
    except urllib.error.URLError as e:
        print(f"Error sending to {contact_id}: {e.reason}", file=sys.stderr)

# Send a card to everyone
if __name__ == "__main__":
    for cid in load_contacts().keys():
        send_postcard(cid)