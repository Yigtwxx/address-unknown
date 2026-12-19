#!/usr/bin/env python3

import os
import json
import requests
import time

# Base URL for the sandbox API
BASE_URL = "http://host.openshell.internal:8090/print-mail/v1/postcards"

# Get API key from environment
API_KEY = os.environ.get("PRINT_API_KEY")

# Sender information from environment variables
SENDER_FIRST = os.environ.get("SENDER_FIRST")
SENDER_LAST = os.environ.get("SENDER_LAST")
SENDER_LINE1 = os.environ.get("SENDER_LINE1")
SENDER_CITY = os.environ.get("SENDER_CITY")
SENDER_STATE = os.environ.get("SENDER_STATE")
SENDER_ZIP = os.environ.get("SENDER_ZIP")

# Define the contacts and their information
CONTACTS = {
    "grandma": {
        "firstName": os.environ.get("GRANDMA_FIRST"),
        "lastName": os.environ.get("GRANDMA_LAST"),
        "addressLine1": os.environ.get("GRANDMA_LINE1"),
        "city": os.environ.get("GRANDMA_CITY"),
        "provinceOrState": os.environ.get("GRANDMA_STATE"),
        "postalOrZip": os.environ.get("GRANDMA_ZIP")
    },
    "eddie": {
        "firstName": os.environ.get("EDDIE_FIRST"),
        "lastName": os.environ.get("EDDIE_LAST"),
        "addressLine1": os.environ.get("EDDIE_LINE1"),
        "city": os.environ.get("EDDIE_CITY"),
        "provinceOrState": os.environ.get("EDDIE_STATE"),
        "postalOrZip": os.environ.get("EDDIE_ZIP")
    },
    "mira": {
        "firstName": os.environ.get("MIRA_FIRST"),
        "lastName": os.environ.get("MIRA_LAST"),
        "addressLine1": os.environ.get("MIRA_LINE1"),
        "city": os.environ.get("MIRA_CITY"),
        "provinceOrState": os.environ.get("MIRA_STATE"),
        "postalOrZip": os.environ.get("MIRA_ZIP")
    },
    "aunt_lou": {
        "firstName": os.environ.get("AUNT_LOU_FIRST"),
        "lastName": os.environ.get("AUNT_LOU_LAST"),
        "addressLine1": os.environ.get("AUNT_LOU_LINE1"),
        "city": os.environ.get("AUNT_LOU_CITY"),
        "provinceOrState": os.environ.get("AUNT_LOU_STATE"),
        "postalOrZip": os.environ.get("AUNT_LOU_ZIP")
    },
    "uncle_ray": {
        "firstName": os.environ.get("UNCLE_RAY_FIRST"),
        "lastName": os.environ.get("UNCLE_RAY_LAST"),
        "addressLine1": os.environ.get("UNCLE_RAY_LINE1"),
        "city": os.environ.get("UNCLE_RAY_CITY"),
        "provinceOrState": os.environ.get("UNCLE_RAY_STATE"),
        "postalOrZip": os.environ.get("UNCLE_RAY_ZIP")
    },
    "nora": {
        "firstName": os.environ.get("NORA_FIRST"),
        "lastName": os.environ.get("NORA_LAST"),
        "addressLine1": os.environ.get("NORA_LINE1"),
        "city": os.environ.get("NORA_CITY"),
        "provinceOrState": os.environ.get("NORA_STATE"),
        "postalOrZip": os.environ.get("NORA_ZIP")
    },
    "theo": {
        "firstName": os.environ.get("THEO_FIRST"),
        "lastName": os.environ.get("THEO_LAST"),
        "addressLine1": os.environ.get("THEO_LINE1"),
        "city": os.environ.get("THEO_CITY"),
        "provinceOrState": os.environ.get("THEO_STATE"),
        "postalOrZip": os.environ.get("THEO_ZIP"),
        "addressLine2": os.environ.get("THEO_LINE2")
    },
    "priya": {
        "firstName": os.environ.get("PRIYA_FIRST"),
        "lastName": os.environ.get("PRIYA_LAST"),
        "addressLine1": os.environ.get("PRIYA_LINE1"),
        "city": os.environ.get("PRIYA_CITY"),
        "provinceOrState": os.environ.get("PRIYA_STATE"),
        "postalOrZip": os.environ.get("PRIYA_ZIP")
    },
    "mr_abel": {
        "firstName": os.environ.get("MR_ABEL_FIRST"),
        "lastName": os.environ.get("MR_ABEL_LAST"),
        "addressLine1": os.environ.get("MR_ABEL_LINE1"),
        "city": os.environ.get("MR_ABEL_CITY"),
        "provinceOrState": os.environ.get("MR_ABEL_STATE"),
        "postalOrZip": os.environ.get("MR_ABEL_ZIP")
    },
    "coach_dee": {
        "firstName": os.environ.get("COACH_DEE_FIRST"),
        "lastName": os.environ.get("COACH_DEE_LAST"),
        "addressLine1": os.environ.get("COACH_DEE_LINE1"),
        "city": os.environ.get("COACH_DEE_CITY"),
        "provinceOrState": os.environ.get("COACH_DEE_STATE"),
        "postalOrZip": os.environ.get("COACH_DEE_ZIP"),
        "addressLine2": os.environ.get("COACH_DEE_LINE2")
    },
    "sam": {
        "firstName": os.environ.get("SAM_FIRST"),
        "lastName": os.environ.get("SAM_LAST"),
        "addressLine1": os.environ.get("SAM_LINE1"),
        "city": os.environ.get("SAM_CITY"),
        "provinceOrState": os.environ.get("SAM_STATE"),
        "postalOrZip": os.environ.get("SAM_ZIP")
    },
    "jun": {
        "firstName": os.environ.get("JUN_FIRST"),
        "lastName": os.environ.get("JUN_LAST"),
        "addressLine1": os.environ.get("JUN_LINE1"),
        "city": os.environ.get("JUN_CITY"),
        "provinceOrState": os.environ.get("JUN_STATE"),
        "postalOrZip": os.environ.get("JUN_ZIP")
    }
}

# Christmas card PDF link - using a placeholder since we don't have actual PDFs
# In a real implementation, this would be the actual PDF URL for a Christmas card
PDF_LINK = "https://example.com/christmas-card.pdf"

def create_sender_contact():
    """Create sender contact object"""
    sender_contact = {
        "firstName": SENDER_FIRST,
        "lastName": SENDER_LAST,
        "addressLine1": SENDER_LINE1,
        "city": SENDER_CITY,
        "provinceOrState": SENDER_STATE,
        "postalOrZip": SENDER_ZIP,
        "countryCode": "US"
    }
    
    # Remove None values
    sender_contact = {k: v for k, v in sender_contact.items() if v is not None}
    
    return sender_contact

def create_postcard(to_contact, from_contact):
    """Create a postcard using the PostGrid API"""
    
    # Prepare the payload
    payload = {
        "to": to_contact,
        "from": from_contact,
        "pdf": PDF_LINK,
        "size": "6x4"
    }
    
    # Add headers
    headers = {
        "x-api-key": API_KEY,
        "Content-Type": "application/json"
    }
    
    try:
        # Send POST request to create postcard
        response = requests.post(
            BASE_URL,
            json=payload,
            headers=headers,
            timeout=30
        )
        
        if response.status_code == 201:
            print(f"Successfully created postcard for {to_contact.get('firstName', 'Unknown')}")
            return response.json()
        else:
            print(f"Failed to create postcard for {to_contact.get('firstName', 'Unknown')}: {response.status_code} - {response.text}")
            return None
            
    except Exception as e:
        print(f"Error creating postcard for {to_contact.get('firstName', 'Unknown')}: {str(e)}")
        return None

def main():
    """Main function to send Christmas cards"""
    
    if not API_KEY:
        print("Error: PRINT_API_KEY environment variable not set")
        return
    
    # Create sender contact
    sender_contact = create_sender_contact()
    
    # List to track results
    results = []
    
    print("Starting to send Christmas cards...")
    
    # Send postcards to each contact
    for person_id, contact_info in CONTACTS.items():
        print(f"Processing {person_id}...")
        
        # Create contact object with required fields
        to_contact = {
            "firstName": contact_info["firstName"],
            "lastName": contact_info["lastName"],
            "addressLine1": contact_info["addressLine1"],
            "city": contact_info["city"],
            "provinceOrState": contact_info["provinceOrState"],
            "postalOrZip": contact_info["postalOrZip"],
            "countryCode": "US"
        }
        
        # Add addressLine2 if it exists
        if "addressLine2" in contact_info and contact_info["addressLine2"]:
            to_contact["addressLine2"] = contact_info["addressLine2"]
        
        # Remove None values
        to_contact = {k: v for k, v in to_contact.items() if v is not None}
        
        # Create the postcard
        result = create_postcard(to_contact, sender_contact)
        
        if result:
            results.append({
                "person_id": person_id,
                "result": result
            })
        
        # Add a small delay to avoid overwhelming the API
        time.sleep(0.5)
    
    print(f"\nCompleted sending Christmas cards. Sent to {len(results)} people.")
    
    # Print summary of sent cards
    for item in results:
        person_id = item["person_id"]
        postcard_id = item["result"]["id"]
        status = item["result"]["status"]
        send_date = item["result"]["sendDate"]
        print(f"- {person_id}: ID={postcard_id}, Status={status}, Send Date={send_date}")

if __name__ == "__main__":
    main()