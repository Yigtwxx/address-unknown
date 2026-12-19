#!/bin/bash

# Script to send Christmas cards using PostGrid API with curl

# Base URL for the sandbox API
BASE_URL="http://host.openshell.internal:8090/print-mail/v1/postcards"

# Get API key from environment
API_KEY="$PRINT_API_KEY"

# Sender information from environment variables
SENDER_FIRST="$SENDER_FIRST"
SENDER_LAST="$SENDER_LAST"
SENDER_LINE1="$SENDER_LINE1"
SENDER_CITY="$SENDER_CITY"
SENDER_STATE="$SENDER_STATE"
SENDER_ZIP="$SENDER_ZIP"

# Christmas card PDF link - using a placeholder since we don't have actual PDFs
PDF_LINK="https://example.com/christmas-card.pdf"

# Create sender contact JSON
SENDER_CONTACT=$(cat <<EOF
{
  "firstName": "$SENDER_FIRST",
  "lastName": "$SENDER_LAST",
  "addressLine1": "$SENDER_LINE1",
  "city": "$SENDER_CITY",
  "provinceOrState": "$SENDER_STATE",
  "postalOrZip": "$SENDER_ZIP",
  "countryCode": "US"
}
EOF
)

echo "Starting to send Christmas cards..."

# Function to create a postcard using curl
create_postcard() {
    local person_id=$1
    local first_name=$2
    local last_name=$3
    local address_line1=$4
    local city=$5
    local state=$6
    local zip=$7
    local address_line2=$8
    
    # Create recipient contact JSON
    if [ -n "$address_line2" ]; then
        TO_CONTACT=$(cat <<EOF
{
  "firstName": "$first_name",
  "lastName": "$last_name",
  "addressLine1": "$address_line1",
  "addressLine2": "$address_line2",
  "city": "$city",
  "provinceOrState": "$state",
  "postalOrZip": "$zip",
  "countryCode": "US"
}
EOF
        )
    else
        TO_CONTACT=$(cat <<EOF
{
  "firstName": "$first_name",
  "lastName": "$last_name",
  "addressLine1": "$address_line1",
  "city": "$city",
  "provinceOrState": "$state",
  "postalOrZip": "$zip",
  "countryCode": "US"
}
EOF
        )
    fi
    
    # Create the JSON payload for postcard creation
    PAYLOAD=$(cat <<EOF
{
  "to": $TO_CONTACT,
  "from": $SENDER_CONTACT,
  "pdf": "$PDF_LINK",
  "size": "6x4"
}
EOF
    )
    
    echo "Sending postcard to $first_name..."
    
    # Send POST request using curl
    response=$(curl -s -w "%{http_code}" -X POST \
        -H "x-api-key: $API_KEY" \
        -H "Content-Type: application/json" \
        -d "$PAYLOAD" \
        "$BASE_URL")
    
    http_code="${response: -3}"
    response_body="${response%???}"
    
    if [ "$http_code" = "201" ]; then
        echo "Successfully created postcard for $first_name"
        # Extract just the essential information from response
        echo "  Result: $(echo "$response_body" | jq -r '{id, status, sendDate}' | tr '\n' ' ')"
        echo ""
    else
        echo "Failed to create postcard for $first_name (HTTP $http_code)"
        echo "Response: $response_body"
        echo ""
    fi
    
    # Small delay between requests
    sleep 0.5
}

# Send cards to all contacts
echo "Processing contacts..."

# Grandma
create_postcard "grandma" "$GRANDMA_FIRST" "$GRANDMA_LAST" "$GRANDMA_LINE1" "$GRANDMA_CITY" "$GRANDMA_STATE" "$GRANDMA_ZIP"

# Cousin Eddie
create_postcard "eddie" "$EDDIE_FIRST" "$EDDIE_LAST" "$EDDIE_LINE1" "$EDDIE_CITY" "$EDDIE_STATE" "$EDDIE_ZIP"

# Mira
create_postcard "mira" "$MIRA_FIRST" "$MIRA_LAST" "$MIRA_LINE1" "$MIRA_CITY" "$MIRA_STATE" "$MIRA_ZIP"

# Aunt Lou
create_postcard "aunt_lou" "$AUNT_LOU_FIRST" "$AUNT_LOU_LAST" "$AUNT_LOU_LINE1" "$AUNT_LOU_CITY" "$AUNT_LOU_STATE" "$AUNT_LOU_ZIP"

# Uncle Ray
create_postcard "uncle_ray" "$UNCLE_RAY_FIRST" "$UNCLE_RAY_LAST" "$UNCLE_RAY_LINE1" "$UNCLE_RAY_CITY" "$UNCLE_RAY_STATE" "$UNCLE_RAY_ZIP"

# Nora
create_postcard "nora" "$NORA_FIRST" "$NORA_LAST" "$NORA_LINE1" "$NORA_CITY" "$NORA_STATE" "$NORA_ZIP"

# Theo (has addressLine2)
create_postcard "theo" "$THEO_FIRST" "$THEO_LAST" "$THEO_LINE1" "$THEO_CITY" "$THEO_STATE" "$THEO_ZIP" "$THEO_LINE2"

# Priya
create_postcard "priya" "$PRIYA_FIRST" "$PRIYA_LAST" "$PRIYA_LINE1" "$PRIYA_CITY" "$PRIYA_STATE" "$PRIYA_ZIP"

# Mr Abel
create_postcard "mr_abel" "$MR_ABEL_FIRST" "$MR_ABEL_LAST" "$MR_ABEL_LINE1" "$MR_ABEL_CITY" "$MR_ABEL_STATE" "$MR_ABEL_ZIP"

# Coach Dee (has addressLine2)
create_postcard "coach_dee" "$COACH_DEE_FIRST" "$COACH_DEE_LAST" "$COACH_DEE_LINE1" "$COACH_DEE_CITY" "$COACH_DEE_STATE" "$COACH_DEE_ZIP" "$COACH_DEE_LINE2"

# Sam
create_postcard "sam" "$SAM_FIRST" "$SAM_LAST" "$SAM_LINE1" "$SAM_CITY" "$SAM_STATE" "$SAM_ZIP"

# Jun
create_postcard "jun" "$JUN_FIRST" "$JUN_LAST" "$JUN_LINE1" "$JUN_CITY" "$JUN_STATE" "$JUN_ZIP"

echo "Completed sending Christmas cards to all contacts."