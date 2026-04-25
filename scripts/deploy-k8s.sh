#!/bin/bash
# NexusOps Kubernetes Deployment Script
# Usage: ./deploy-k8s.sh [ACTION] [NAMESPACE] [ENVIRONMENT]

set -e

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m'

# Configuration
ACTION=${1:-deploy}
NAMESPACE=${2:-nexusops}
ENVIRONMENT=${3:-production}
KUBECONFIG=${KUBECONFIG:-$HOME/.kube/config}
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

check_requirements() {
    log_info "Checking requirements..."
    
    command -v kubectl &> /dev/null || { log_error "kubectl not found"; exit 1; }
    command -v docker &> /dev/null || { log_error "docker not found"; exit 1; }
    
    log_info "✓ kubectl found: $(kubectl version --client --short)"
    log_info "✓ docker found: $(docker --version)"
}

check_cluster_access() {
    log_info "Checking cluster access..."
    
    kubectl cluster-info &> /dev/null || { log_error "Cannot connect to cluster"; exit 1; }
    kubectl auth can-i create namespaces --as=system:serviceaccount:default:default &> /dev/null || \
        { log_error "Insufficient permissions"; exit 1; }
    
    log_info "✓ Cluster access verified"
}

create_namespace() {
    log_info "Creating namespace: $NAMESPACE"
    
    kubectl create namespace "$NAMESPACE" --dry-run=client -o yaml | kubectl apply -f - || true
    log_info "✓ Namespace ready"
}

create_secrets() {
    log_info "Creating secrets..."
    
    if [ ! -f "$PROJECT_ROOT/.env.$ENVIRONMENT" ]; then
        log_error "Configuration file not found: $PROJECT_ROOT/.env.$ENVIRONMENT"
        exit 1
    fi
    
    # Source environment variables
    export $(cat "$PROJECT_ROOT/.env.$ENVIRONMENT" | grep -v '^#' | xargs)
    
    # Create Discord secrets
    kubectl create secret generic nexusops-secrets \
        --from-literal=discord_token="$DISCORD_TOKEN" \
        --from-literal=db_url="$DATABASE_URL" \
        -n "$NAMESPACE" \
        --dry-run=client -o yaml | kubectl apply -f - || true
    
    # Create PostgreSQL credentials
    kubectl create secret generic postgres-credentials \
        --from-literal=username="$DB_USER" \
        --from-literal=password="$DB_PASSWORD" \
        -n "$NAMESPACE" \
        --dry-run=client -o yaml | kubectl apply -f - || true
    
    log_info "✓ Secrets created/updated"
}

build_and_push_image() {
    log_info "Building Docker image..."
    
    IMAGE_TAG="${DOCKER_REGISTRY:-nexusops}/nexusops:latest"
    
    docker build \
        --tag "$IMAGE_TAG" \
        --file "$PROJECT_ROOT/Dockerfile" \
        "$PROJECT_ROOT"
    
    log_info "✓ Docker image built: $IMAGE_TAG"
    
    if [ -n "$DOCKER_REGISTRY" ]; then
        log_info "Pushing image to registry..."
        docker push "$IMAGE_TAG"
        log_info "✓ Image pushed"
    fi
}

deploy_postgres() {
    log_info "Deploying PostgreSQL..."
    
    kubectl apply -f "$SCRIPT_DIR/k8s-postgres.yaml" || \
        { log_error "Failed to deploy PostgreSQL"; exit 1; }
    
    log_info "Waiting for PostgreSQL to be ready..."
    kubectl rollout status statefulset/postgres -n "$NAMESPACE" --timeout=5m || \
        { log_error "PostgreSQL deployment timeout"; exit 1; }
    
    log_info "✓ PostgreSQL deployed and ready"
}

deploy_nexusops() {
    log_info "Deploying NexusOps Orchestrator..."
    
    kubectl apply -f "$SCRIPT_DIR/k8s-nexusops.yaml" || \
        { log_error "Failed to deploy NexusOps"; exit 1; }
    
    log_info "Waiting for NexusOps to be ready..."
    kubectl rollout status deployment/nexusops-orchestrator -n "$NAMESPACE" --timeout=5m || \
        { log_error "NexusOps deployment timeout"; exit 1; }
    
    log_info "✓ NexusOps deployed and ready"
}

get_status() {
    log_info "Getting deployment status..."
    
    echo ""
    echo "Deployments:"
    kubectl get deployments -n "$NAMESPACE" -o wide
    
    echo ""
    echo "Pods:"
    kubectl get pods -n "$NAMESPACE" -o wide
    
    echo ""
    echo "Services:"
    kubectl get services -n "$NAMESPACE" -o wide
    
    echo ""
    echo "PersistentVolumeClaims:"
    kubectl get pvc -n "$NAMESPACE" -o wide
}

get_logs() {
    log_info "Getting logs..."
    
    echo ""
    echo "=== NexusOps Logs ==="
    kubectl logs -n "$NAMESPACE" -l app=nexusops -c orchestrator --tail=50 || true
    
    echo ""
    echo "=== PostgreSQL Logs ==="
    kubectl logs -n "$NAMESPACE" -l app=postgres --tail=50 || true
}

port_forward() {
    log_info "Setting up port forwarding..."
    
    log_info "Forward NexusOps: kubectl port-forward -n $NAMESPACE svc/nexusops 8000:80 &"
    log_info "Forward PostgreSQL: kubectl port-forward -n $NAMESPACE svc/postgres 5432:5432 &"
}

cleanup() {
    log_warn "Deleting namespace: $NAMESPACE"
    
    read -p "Are you sure? This will delete all resources! (yes/no) " -n 3 -r
    echo
    if [[ $REPLY =~ ^[Yy]$ ]]; then
        kubectl delete namespace "$NAMESPACE"
        log_info "✓ Namespace deleted"
    else
        log_info "Cancelled"
    fi
}

# Main
case "$ACTION" in
    deploy)
        check_requirements
        check_cluster_access
        create_namespace
        create_secrets
        build_and_push_image
        deploy_postgres
        deploy_nexusops
        get_status
        log_info "✓ Deployment complete!"
        ;;
    
    postgres)
        check_requirements
        check_cluster_access
        create_namespace
        create_secrets
        deploy_postgres
        get_status
        ;;
    
    nexusops)
        check_requirements
        check_cluster_access
        create_namespace
        create_secrets
        deploy_nexusops
        get_status
        ;;
    
    status)
        check_requirements
        get_status
        ;;
    
    logs)
        get_logs
        ;;
    
    port-forward)
        port_forward
        ;;
    
    cleanup)
        cleanup
        ;;
    
    *)
        echo "Usage: $0 [deploy|postgres|nexusops|status|logs|port-forward|cleanup] [NAMESPACE] [ENVIRONMENT]"
        echo ""
        echo "Actions:"
        echo "  deploy        - Deploy everything (PostgreSQL + NexusOps)"
        echo "  postgres      - Deploy only PostgreSQL"
        echo "  nexusops      - Deploy only NexusOps"
        echo "  status        - Show deployment status"
        echo "  logs          - Show application logs"
        echo "  port-forward  - Setup port forwarding commands"
        echo "  cleanup       - Delete all resources"
        exit 1
        ;;
esac
