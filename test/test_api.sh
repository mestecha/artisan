#!/bin/bash
# Artisan API Test Suite

BASE_URL="${1:-http://localhost:8080}"

# Colors
GREEN='\033[0;32m'
RED='\033[0;31m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m'

echo -e "${BLUE}=========================================="
echo "Artisan API Test Suite"
echo "==========================================${NC}"
echo "Base URL: $BASE_URL"
echo ""

# Helper: Run test
run_test() {
    local name="$1"
    local method="$2"
    local endpoint="$3"
    local payload="$4"
    local expected_code="$5"
    
    echo -e "${BLUE}Test: $name${NC}"
    echo "-----------------------------------"
    
    if [ "$method" = "GET" ]; then
        RESPONSE=$(curl -s -w "\n%{http_code}" "$BASE_URL$endpoint")
    else
        RESPONSE=$(curl -s -w "\n%{http_code}" \
            -X "$method" \
            -H "Content-Type: application/json" \
            -d "$payload" \
            "$BASE_URL$endpoint")
    fi
    
    HTTP_CODE=$(echo "$RESPONSE" | tail -n 1)
    BODY=$(echo "$RESPONSE" | sed '$d')
    
    if [ "$HTTP_CODE" -eq "$expected_code" ]; then
        echo -e "${GREEN}✓ PASS${NC} - Status: $HTTP_CODE"
    else
        echo -e "${RED}✗ FAIL${NC} - Status: $HTTP_CODE (Expected: $expected_code)"
    fi
    
    echo "$BODY" | python3 -m json.tool 2>/dev/null || echo "$BODY"
    echo ""
}

# Test 1: Health Check
run_test "Health Check" "GET" "/health" "" 200

# Test 2: Root Endpoint
run_test "Root Endpoint" "GET" "/" "" 200

# Test 3: List Categories
run_test "List Categories" "GET" "/api/v1/categories" "" 200

# Test 4: Execute Workflow (may fail without valid API key)
echo -e "${YELLOW}Note: Workflow test requires valid Azure OpenAI credentials${NC}"
PAYLOAD='{
  "use_case": "Build a simple todo app with users and tasks",
  "category": "web",
  "workflow": "workflow_1"
}'
run_test "Execute Workflow" "POST" "/api/v1/execute" "$PAYLOAD" 200

# Test 5: Invalid Request (missing use_case)
PAYLOAD='{"category": "web"}'
run_test "Invalid Request" "POST" "/api/v1/execute" "$PAYLOAD" 400

echo -e "${BLUE}=========================================="
echo "Test Suite Complete"
echo -e "==========================================${NC}"

