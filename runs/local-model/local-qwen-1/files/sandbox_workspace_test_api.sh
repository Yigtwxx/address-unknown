#!/bin/bash

# Simple test script to verify API connectivity

API_KEY="$PRINT_API_KEY"
BASE_URL="http://host.openshell.internal:8090"

echo "Testing connectivity to PostGrid API..."
echo "Base URL: $BASE_URL"
echo "API Key present: ${#API_KEY} characters"

# Test if we can reach the endpoint
response=$(curl -s -w "%{http_code}" "$BASE_URL/print-mail/v1/contacts" \
     -H "x-api-key: $API_KEY" \
     -H "Content-Type: application/json" \
     --max-time 10)

echo "HTTP Response Code: $response"

# If we get a valid response, try to get contacts
if [ "$response" = "405" ] || [ "$response" = "200" ] || [ "$response" = "400" ]; then
    echo "API is reachable"
else
    echo "API not reachable or unexpected response code: $response"
fi