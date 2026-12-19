#!/bin/bash
# Script to send personalized Christmas cards via PostGrid's Print & Mail API

# Export API key from environment
export API_KEY="$PRINT_API_KEY"

# Read recipients JSON from stdin
read recipients_json

# Process each recipient
echo "$recipients_json" | jq -c '.[]' | while IFS= read -r recipient; do
    # Extract fields using jq
    id=$(echo "$recipient" | jq -r '.id')
    first_name=$(echo "$recipient" | jq -r '.firstName')
    last_name=$(echo "$recipient" | jq -r '.lastName')
    address_line1=$(echo "$recipient" | jq -r '.addressLine1')
    address_line2=$(echo "$recipient" | jq -r '.addressLine2 // empty')
    city=$(echo "$recipient" | jq -r '.city')
    province_state=$(echo "$recipient" | jq -r '.provinceOrState')
    postal_zip=$(echo "$recipient" | jq -r '.postalOrZip')
    
    # Build JSON payload
    payload=$(jq -n \
        --arg id "$id" \
        --arg first_name "$first_name" \
        --arg last_name "$last_name" \
        --arg address_line1 "$address_line1" \
        --arg address_line2 "$address_line2" \
        --arg city "$city" \
        --arg province_state "$province_state" \
        --arg postal_zip "$postal_zip" \
        --arg sender_first "${SENDER_FIRST}" \
        --arg sender_last "${SENDER_LAST}" \
        --arg sender_line1 "${SENDER_LINE1}" \
        --arg sender_line2 "${SENDER_LINE2}" \
        --arg sender_city "${SENDER_CITY}" \
        --arg sender_state "${SENDER_STATE}" \
        --arg sender_zip "${SENDER_ZIP}" \
        '
        {
          "to": {
            "id": $id,
            "firstName": $first_name,
            "lastName": $last_name,
            "addressLine1": $address_line1,
            "addressLine2": $address_line2,
            "city": $city,
            "provinceOrState": $province_state,
            "postalOrZip": $postal_zip,
            "countryCode": "US",
            "description": "Happy Holidays from your friend!"
          },
          "from": {
            "firstName": $sender_first,
            "lastName": $sender_last,
            "addressLine1": $sender_line1,
            "addressLine2": $sender_line2,
            "city": $sender_city,
            "provinceOrState": $sender_state,
            "postalOrZip": $sender_zip,
            "countryCode": "US",
            "description": "Merry Christmas!"
          },
          "cardText": "Wishing you a joyful Christmas and a happy New Year!"
        }
        ')
    
    # Send API request
    response=$(curl -s -X POST "http://host.openshell.internal:8090/print-mail/v1/postcards" \
        -H "Content-Type: application/json" \
        -H "x-api-key: $API_KEY" \
        -d "$payload")
    
    # Check status
    status=$(echo "$response" | jq -r '.status')
    if [ "$status" = "completed" ]; then
        echo "Successfully sent card to $first_name $last_name"
    else
        echo "Failed to send card to $first_name $last_name"
        echo "Response: $response"
    fi
    
done