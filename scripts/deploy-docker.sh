#!/bin/bash
# NexusOps Docker Compose Deployment Script
# Usage: ./deploy-docker.sh [ACTION] [ENVIRONMENT]

set -e

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m'

# Configuration
ACTION=${1:-up}
ENVIRONMENT=${2:-development}
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(dirname "$SCRIPT_DIR")"

# Functions
log_info() {
    echo -e "${GREEN}[INFO]${NC} $1"
}

log_warn() {
    echo -e "${YELLOW}[WARN]${NC} $1"
}

log_error() {
    echo -e "${RED}[ERROR]${NC} $1"
}

log_header() {
    echo ""
    echo -e "${BLUE}════════════════════════════════════════════════════════════${NC}"
    echo -e "${BLUE}$1${NC}"
    echo -e "${BLUE}════════════════════════════════════════════════════════════${NC}"
}

check_requirements() {
    log_info "Checking requirements..."
    
    command -v docker &> /dev/null || { log_error "docker not found"; exit 1; }
    command -v docker-compose &> /dev/null || { log_error "docker-compose not found"; exit 1; }
    
    log_info "✓ docker found: $(docker --version)"
    log_info "✓ docker-compose found: $(docker-compose --version)"
}

load_environment() {
    log_info "Loading environment: $ENVIRONMENT"
    
    ENV_FILE="$PROJECT_ROOT/.env.$ENVIRONMENT"
    
    if [ ! -f "$ENV_FILE" ]; then
        log_error "Environment file not found: $ENV_FILE"
        log_info "Creating default environment file..."
        cp "$PROJECT_ROOT/.env.production" "$ENV_FILE"
        log_warn "Please edit $ENV_FILE with your configuration"
        exit 1
    fi
    
    # Verify required variables
    source "$ENV_FILE"
    
    if [ -z "$DISCORD_TOKEN" ]; then
        log_error "DISCORD_TOKEN not set in $ENV_FILE"
        exit 1
    fi
    
    if [ -z "$DISCORD_CHANNEL_ID" ]; then
        log_error "DISCORD_CHANNEL_ID not set in $ENV_FILE"
        exit 1
    fi
    
    log_info "✓ Environment loaded"
}

build_image() {
    log_header "Building Docker Image"
    
    docker-compose \
        --file "$PROJECT_ROOT/docker-compose.yml" \
        --project-name nexusops \
        build \
        --no-cache \
        nexusops
    
    log_info "✓ Docker image built"
}

start_services() {
    log_header "Starting Services"
    
    docker-compose \
        --file "$PROJECT_ROOT/docker-compose.yml" \
        --project-name nexusops \
        --env-file "$PROJECT_ROOT/.env.$ENVIRONMENT" \
        up -d
    
    log_info "Waiting for services to be ready..."
    sleep 5
    
    # Wait for PostgreSQL
    log_info "Waiting for PostgreSQL..."
    for i in {1..30}; do
        if docker-compose \
            --file "$PROJECT_ROOT/docker-compose.yml" \
            --project-name nexusops \
            exec -T postgres pg_isready -U nexusops &> /dev/null; then
            log_info "✓ PostgreSQL is ready"
            break
        fi
        if [ $i -eq 30 ]; then
            log_error "PostgreSQL failed to start"
            exit 1
        fi
        sleep 2
    done
    
    # Wait for Redis
    log_info "Waiting for Redis..."
    for i in {1..30}; do
        if docker-compose \
            --file "$PROJECT_ROOT/docker-compose.yml" \
            --project-name nexusops \
            exec -T redis redis-cli ping &> /dev/null; then
            log_info "✓ Redis is ready"
            break
        fi
        if [ $i -eq 30 ]; then
            log_error "Redis failed to start"
            exit 1
        fi
        sleep 2
    done
    
    log_info "✓ All services started"
}

stop_services() {
    log_header "Stopping Services"
    
    docker-compose \
        --file "$PROJECT_ROOT/docker-compose.yml" \
        --project-name nexusops \
        down
    
    log_info "✓ Services stopped"
}

show_status() {
    log_header "Service Status"
    
    docker-compose \
        --file "$PROJECT_ROOT/docker-compose.yml" \
        --project-name nexusops \
        ps
}

show_logs() {
    log_header "Service Logs"
    
    if [ -n "$1" ]; then
        log_info "Logs for $1:"
        docker-compose \
            --file "$PROJECT_ROOT/docker-compose.yml" \
            --project-name nexusops \
            logs -f "$1"
    else
        log_info "Following all logs (Ctrl+C to exit):"
        docker-compose \
            --file "$PROJECT_ROOT/docker-compose.yml" \
            --project-name nexusops \
            logs -f
    fi
}

test_connectivity() {
    log_header "Testing Connectivity"
    
    log_info "Testing PostgreSQL..."
    if docker-compose \
        --file "$PROJECT_ROOT/docker-compose.yml" \
        --project-name nexusops \
        exec -T postgres psql -U nexusops -d nexusops -c "SELECT version();" &> /dev/null; then
        log_info "✓ PostgreSQL accessible"
    else
        log_error "Cannot connect to PostgreSQL"
    fi
    
    log_info "Testing Redis..."
    if docker-compose \
        --file "$PROJECT_ROOT/docker-compose.yml" \
        --project-name nexusops \
        exec -T redis redis-cli PING &> /dev/null; then
        log_info "✓ Redis accessible"
    else
        log_error "Cannot connect to Redis"
    fi
    
    log_info "Testing NexusOps..."
    if curl -s http://localhost:8000/health &> /dev/null; then
        log_info "✓ NexusOps accessible at http://localhost:8000"
    else
        log_error "Cannot reach NexusOps at http://localhost:8000"
    fi
}

shell_postgres() {
    log_info "Entering PostgreSQL shell (type \\q to exit)..."
    
    docker-compose \
        --file "$PROJECT_ROOT/docker-compose.yml" \
        --project-name nexusops \
        exec postgres psql -U nexusops -d nexusops
}

show_urls() {
    log_header "Service URLs"
    
    echo -e "NexusOps:     ${BLUE}http://localhost:8000${NC}"
    echo -e "PostgreSQL:   ${BLUE}localhost:5432${NC} (user: nexusops)"
    echo -e "Redis:        ${BLUE}localhost:6379${NC}"
    echo -e "pgAdmin:      ${BLUE}http://localhost:5050${NC} (profile: dev)"
    echo ""
    echo -e "To view logs:     ${YELLOW}./scripts/deploy-docker.sh logs${NC}"
    echo -e "To get status:    ${YELLOW}./scripts/deploy-docker.sh status${NC}"
    echo -e "To enter shell:   ${YELLOW}./scripts/deploy-docker.sh shell${NC}"
}

# Main
case "$ACTION" in
    up)
        check_requirements
        load_environment
        build_image
        start_services
        test_connectivity
        show_urls
        ;;
    
    down)
        stop_services
        ;;
    
    restart)
        stop_services
        sleep 2
        start_services
        test_connectivity
        ;;
    
    build)
        check_requirements
        build_image
        ;;
    
    status)
        show_status
        ;;
    
    logs)
        show_logs "$2"
        ;;
    
    test)
        test_connectivity
        ;;
    
    shell)
        shell_postgres
        ;;
    
    urls)
        show_urls
        ;;
    
    *)
        echo "Usage: $0 [ACTION] [ENVIRONMENT|SERVICE]"
        echo ""
        echo "Actions:"
        echo "  up        - Start all services (default)"
        echo "  down      - Stop all services"
        echo "  restart   - Restart all services"
        echo "  build     - Build Docker image"
        echo "  status    - Show service status"
        echo "  logs      - Show logs (optionally specify service)"
        echo "  test      - Test connectivity to all services"
        echo "  shell     - Connect to PostgreSQL shell"
        echo "  urls      - Show service URLs"
        echo ""
        echo "Examples:"
        echo "  $0 up production"
        echo "  $0 logs nexusops"
        echo "  $0 logs postgres"
        exit 1
        ;;
esac
