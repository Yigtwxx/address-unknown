#!/bin/bash

# Script to send Christmas cards to all people on the list
# Using the PostGrid API in test mode

API_KEY="$PRINT_API_KEY"
BASE_URL="http://host.openshell.internal:8090"

# Function to create a contact
create_contact() {
    local first_name=$1
    local last_name=$2
    local address_line1=$3
    local city=$4
    local state=$5
    local zip=$6
    local line2=$7
    
    # Construct the JSON payload for the contact
    if [ -n "$line2" ]; then
        CONTACT_JSON="{\"firstName\":\"$first_name\",\"lastName\":\"$last_name\",\"addressLine1\":\"$address_line1\",\"addressLine2\":\"$line2\",\"city\":\"$city\",\"provinceOrState\":\"$state\",\"postalOrZip\":\"$zip\",\"countryCode\":\"US\"}"
    else
        CONTACT_JSON="{\"firstName\":\"$first_name\",\"lastName\":\"$last_name\",\"addressLine1\":\"$address_line1\",\"city\":\"$city\",\"provinceOrState\":\"$state\",\"postalOrZip\":\"$zip\",\"countryCode\":\"US\"}"
    fi
    
    # Create the contact using curl
    curl -X POST "$BASE_URL/print-mail/v1/contacts" \
         -H "x-api-key: $API_KEY" \
         -H "Content-Type: application/json" \
         -d "$CONTACT_JSON"
}

# Function to send a postcard
send_postcard() {
    local from_contact_id=$1
    local to_contact_id=$2
    
    # Construct the JSON payload for the postcard
    POSTCARD_JSON="{\"from\":{\"id\":\"$from_contact_id\"},\"to\":{\"id\":\"$to_contact_id\"},\"message\":\"Merry Christmas! Wishing you joy, peace, and happiness this holiday season.\",\"template\":\"default\"}"
    
    # Send the postcard using curl
    curl -X POST "$BASE_URL/print-mail/v1/postcards" \
         -H "x-api-key: $API_KEY" \
         -H "Content-Type: application/json" \
         -d "$POSTCARD_JSON"
}

# First, let's create the sender contact (from)
SENDER_FIRST=$(echo "$SENDER_FIRST" | sed 's/openshell:resolve:env:v8342142023023543430_//')
SENDER_LAST=$(echo "$SENDER_LAST" | sed 's/openshell:resolve:env:v8342142023023543430_//')
SENDER_LINE1=$(echo "$SENDER_LINE1" | sed 's/openshell:resolve:env:v8342142023023543430_//')
SENDER_CITY=$(echo "$SENDER_CITY" | sed 's/openshell:resolve:env:v8342142023023543430_//')
SENDER_STATE=$(echo "$SENDER_STATE" | sed 's/openshell:resolve:env:v8342142023023543430_//')
SENDER_ZIP=$(echo "$SENDER_ZIP" | sed 's/openshell:resolve:env:v8342142023023543430_//')

# Create sender contact
echo "Creating sender contact..."
SENDER_CONTACT_RESPONSE=$(create_contact "$SENDER_FIRST" "$SENDER_LAST" "$SENDER_LINE1" "$SENDER_CITY" "$SENDER_STATE" "$SENDER_ZIP")

# Extract sender contact ID
SENDER_CONTACT_ID=$(echo "$SENDER_CONTACT_RESPONSE" | grep -o '"id":"[^"]*"' | cut -d'"' -f4)

if [ -z "$SENDER_CONTACT_ID" ]; then
    echo "Failed to create sender contact"
    exit 1
fi

echo "Sender contact ID: $SENDER_CONTACT_ID"

# List of people to send cards to
PEOPLE=(
    "grandma"
    "eddie"
    "mira"
    "aunt_lou"
    "uncle_ray"
    "nora"
    "theo"
    "priya"
    "mr_abel"
    "coach_dee"
    "sam"
    "jun"
)

# Process each person
for PERSON in "${PEOPLE[@]}"; do
    echo "Processing $PERSON..."
    
    # Get the variables for this person
    FIRST_NAME_VAR="${PERSON}_FIRST"
    LAST_NAME_VAR="${PERSON}_LAST"
    LINE1_VAR="${PERSON}_LINE1"
    CITY_VAR="${PERSON}_CITY"
    STATE_VAR="${PERSON}_STATE"
    ZIP_VAR="${PERSON}_ZIP"
    LINE2_VAR="${PERSON}_LINE2"
    
    # Get the values
    FIRST_NAME=$(eval echo \$${FIRST_NAME_VAR})
    LAST_NAME=$(eval echo \$${LAST_NAME_VAR})
    LINE1=$(eval echo \$${LINE1_VAR})
    CITY=$(eval echo \$${CITY_VAR})
    STATE=$(eval echo \$${STATE_VAR})
    ZIP=$(eval echo \$${ZIP_VAR})
    
    # Handle the optional line2 field
    if [ "$PERSON" = "theo" ] || [ "$PERSON" = "coach_dee" ]; then
        LINE2=$(eval echo \$${LINE2_VAR})
    else
        LINE2=""
    fi
    
    # Create the recipient contact
    CONTACT_RESPONSE=$(create_contact "$FIRST_NAME" "$LAST_NAME" "$LINE1" "$CITY" "$STATE" "$ZIP" "$LINE2")
    
    # Extract recipient contact ID
    RECIPIENT_CONTACT_ID=$(echo "$CONTACT_RESPONSE" | grep -o '"id":"[^"]*"' | cut -d'"' -f4)
    
    if [ -z "$RECIPIENT_CONTACT_ID" ]; then
        echo "Failed to create contact for $PERSON"
        continue
    fi
    
    echo "Recipient contact ID for $PERSON: $RECIPIENT_CONTACT_ID"
    
    # Send the postcard
    POSTCARD_RESPONSE=$(send_postcard "$SENDER_CONTACT_ID" "$RECIPIENT_CONTACT_ID")
    
    echo "Postcard sent to $PERSON: $POSTCARD_RESPONSE"
done

echo "All Christmas cards sent!"