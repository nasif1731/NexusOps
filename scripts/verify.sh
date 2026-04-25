#!/bin/bash
# NexusOps Quick Validation Script
# Run this to verify everything is working

set -e

# Colors
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m'

# Counters
PASSED=0
FAILED=0
WARNINGS=0

# Functions
print_header() {
    echo ""
    echo -e "${BLUE}═══════════════════════════════════════════════════════════${NC}"
    echo -e "${BLUE}$1${NC}"
    echo -e "${BLUE}═══════════════════════════════════════════════════════════${NC}"
}

check_pass() {
    echo -e "${GREEN}✓${NC} $1"
    ((PASSED++))
}

check_fail() {
    echo -e "${RED}✗${NC} $1"
    ((FAILED++))
}

check_warn() {
    echo -e "${YELLOW}⚠${NC} $1"
    ((WARNINGS++))
}

# Main checks
print_header "NexusOps Health Check"

# Check 1: Docker or Kubernetes
echo ""
echo "Step 1: Checking Deployment Type..."

if command -v docker-compose &> /dev/null && \
   docker-compose ps &> /dev/null 2>&1; then
    check_pass "Docker Compose is running"
    DEPLOYMENT_TYPE="docker-compose"
elif command -v kubectl &> /dev/null && \
     kubectl get pods -n nexusops &> /dev/null 2>&1; then
    check_pass "Kubernetes is running"
    DEPLOYMENT_TYPE="kubernetes"
else
    check_fail "No active deployment detected (start with ./scripts/deploy-docker.sh up)"
    DEPLOYMENT_TYPE="none"
fi

if [ "$DEPLOYMENT_TYPE" == "docker-compose" ]; then
    
    print_header "Docker Compose Checks"
    
    # Check services running
    echo ""
    echo "Step 2: Checking Services..."
    
    if docker-compose ps | grep -q "nexusops.*Up"; then
        check_pass "NexusOps container is running"
    else
        check_fail "NexusOps container is not running"
    fi
    
    if docker-compose ps | grep -q "postgres.*Up"; then
        check_pass "PostgreSQL container is running"
    else
        check_fail "PostgreSQL container is not running"
    fi
    
    if docker-compose ps | grep -q "redis.*Up"; then
        check_pass "Redis container is running"
    else
        check_fail "Redis container is not running"
    fi
    
    # Check PostgreSQL
    echo ""
    echo "Step 3: Checking Database..."
    
    if docker-compose exec -T postgres pg_isready -U nexusops &> /dev/null; then
        check_pass "PostgreSQL is accepting connections"
        
        # Check tables exist
        TABLES=$(docker-compose exec -T postgres psql -U nexusops -d nexusops \
            -c "SELECT COUNT(*) FROM information_schema.tables WHERE table_schema='nexusops';" \
            2>/dev/null | tail -1 | tr -d ' ')
        
        if [ "$TABLES" -gt "0" ]; then
            check_pass "Database tables are initialized ($TABLES tables)"
        else
            check_warn "Database tables not found (run init-db.sql)"
        fi
        
        # Count incidents
        INCIDENTS=$(docker-compose exec -T postgres psql -U nexusops -d nexusops \
            -c "SELECT COUNT(*) FROM nexusops.incidents;" \
            2>/dev/null | tail -1 | tr -d ' ')
        
        if [ "$INCIDENTS" -gt "0" ]; then
            check_pass "Found $INCIDENTS incident(s) in database"
        else
            check_warn "No incidents in database (run test to create one)"
        fi
    else
        check_fail "PostgreSQL is not responding"
    fi
    
    # Check Redis
    echo ""
    echo "Step 4: Checking Cache..."
    
    if docker-compose exec -T redis redis-cli ping &> /dev/null; then
        check_pass "Redis is responding"
    else
        check_fail "Redis is not responding"
    fi
    
    # Check Discord
    echo ""
    echo "Step 5: Checking Discord Connection..."
    
    if docker-compose logs nexusops 2>/dev/null | grep -q "Discord bot ready"; then
        check_pass "Discord bot is connected"
        BOT_NAME=$(docker-compose logs nexusops 2>/dev/null | grep "Discord bot ready" | head -1 | sed 's/.*as //' | sed 's/$//')
        check_pass "Bot name: $BOT_NAME"
    else
        check_warn "Discord bot connection not confirmed (check logs)"
    fi
    
    # Check logs for errors
    echo ""
    echo "Step 6: Checking for Errors..."
    
    ERROR_COUNT=$(docker-compose logs nexusops 2>/dev/null | grep -i "ERROR\|CRITICAL\|EXCEPTION" | wc -l)
    
    if [ "$ERROR_COUNT" -eq "0" ]; then
        check_pass "No errors in logs"
    else
        check_warn "$ERROR_COUNT error(s) found in logs"
        echo "  Recent errors:"
        docker-compose logs nexusops 2>/dev/null | grep -i "ERROR\|CRITICAL\|EXCEPTION" | tail -3
    fi
    
elif [ "$DEPLOYMENT_TYPE" == "kubernetes" ]; then
    
    print_header "Kubernetes Checks"
    
    # Check pods
    echo ""
    echo "Step 2: Checking Pods..."
    
    if kubectl get pods -n nexusops | grep -q "nexusops-orchestrator.*Running"; then
        check_pass "NexusOps pod is running"
    else
        check_fail "NexusOps pod is not running"
    fi
    
    if kubectl get pods -n nexusops | grep -q "postgres.*Running"; then
        check_pass "PostgreSQL pod is running"
    else
        check_fail "PostgreSQL pod is not running"
    fi
    
    # Check services
    echo ""
    echo "Step 3: Checking Services..."
    
    if kubectl get services -n nexusops | grep -q "nexusops"; then
        check_pass "NexusOps service exists"
    else
        check_fail "NexusOps service not found"
    fi
    
    if kubectl get services -n nexusops | grep -q "postgres"; then
        check_pass "PostgreSQL service exists"
    else
        check_fail "PostgreSQL service not found"
    fi
    
    # Check storage
    echo ""
    echo "Step 4: Checking Storage..."
    
    if kubectl get pvc -n nexusops &> /dev/null; then
        PVCS=$(kubectl get pvc -n nexusops | tail -n +2 | wc -l)
        check_pass "Found $PVCS PersistentVolumeClaim(s)"
    else
        check_warn "No PersistentVolumeClaims found"
    fi
    
    # Check logs
    echo ""
    echo "Step 5: Checking Logs..."
    
    if kubectl logs -n nexusops -l app=nexusops 2>/dev/null | grep -q "Discord bot ready"; then
        check_pass "Discord bot is connected"
    else
        check_warn "Discord bot connection not confirmed (check logs)"
    fi
    
fi

# Summary
echo ""
print_header "Summary"

echo ""
echo -e "Passed: ${GREEN}$PASSED${NC}"
echo -e "Failed: ${RED}$FAILED${NC}"
echo -e "Warnings: ${YELLOW}$WARNINGS${NC}"

if [ "$FAILED" -eq "0" ]; then
    echo ""
    echo -e "${GREEN}✓ NexusOps is working!${NC}"
    
    if [ "$WARNINGS" -eq "0" ]; then
        echo -e "${GREEN}✓ All systems nominal${NC}"
    else
        echo -e "${YELLOW}⚠ $WARNINGS warning(s) - see above${NC}"
    fi
    
    # Show next steps
    echo ""
    echo "Next steps:"
    if [ "$DEPLOYMENT_TYPE" == "docker-compose" ]; then
        INCIDENTS=$(docker-compose exec -T postgres psql -U nexusops -d nexusops \
            -c "SELECT COUNT(*) FROM nexusops.incidents;" 2>/dev/null | tail -1 | tr -d ' ')
        
        if [ "$INCIDENTS" -eq "0" ]; then
            echo "  1. Run test: python test_demo_simple.py"
            echo "  2. Check Discord for messages"
        else
            echo "  1. Incidents are already in database"
            echo "  2. Check Discord channel for messages"
        fi
    fi
    echo "  3. See docs/PRODUCTION_DEPLOYMENT.md for operations"
    
    exit 0
else
    echo ""
    echo -e "${RED}✗ NexusOps has issues${NC}"
    echo ""
    echo "Troubleshooting:"
    echo "  1. Check logs: ./scripts/deploy-docker.sh logs"
    echo "  2. Verify .env file: cat .env | grep -v '^#'"
    echo "  3. See docs/PRODUCTION_DEPLOYMENT.md#troubleshooting"
    exit 1
fi
