# NexusOps Production Deployment Guide

## Table of Contents

1. [Overview](#overview)
2. [Architecture](#architecture)
3. [Prerequisites](#prerequisites)
4. [Quick Start](#quick-start)
5. [Docker Compose Deployment](#docker-compose-deployment)
6. [Kubernetes Deployment](#kubernetes-deployment)
7. [Database Setup](#database-setup)
8. [Security](#security)
9. [Monitoring & Logging](#monitoring--logging)
10. [Troubleshooting](#troubleshooting)
11. [Scaling](#scaling)

## Overview

NexusOps is a production-ready, human-in-the-loop incident response orchestrator that integrates:

- **Discord ChatOps**: Real-time incident notifications and approvals
- **LangGraph Workflows**: Coordinated incident investigation and remediation
- **PostgreSQL Database**: Persistent audit trails and incident tracking
- **Kubernetes Native**: Deploy to any Kubernetes cluster
- **Enterprise Ready**: Role-based access, compliance audit trails, monitoring

## Architecture

```
┌─────────────────────────────────────────────────────────────┐
│                      Discord ChatOps                         │
│  (Alerts, Investigation, Approvals, Results, Audit Trail)   │
└────────────────────────┬────────────────────────────────────┘
                         │
                         ▼
┌─────────────────────────────────────────────────────────────┐
│               NexusOps Orchestrator                          │
│  ┌──────────┬─────────────┬────────────┬─────────────────┐  │
│  │LangGraph │ Approval    │ Monitoring │ Audit Logging   │  │
│  │Workflows │ Gates       │ & Health   │ (SHA256 hashed) │  │
│  └──────────┴─────────────┴────────────┴─────────────────┘  │
└────────────────────────┬────────────────────────────────────┘
                         │
         ┌───────────────┼───────────────┐
         ▼               ▼               ▼
    ┌─────────┐    ┌─────────┐    ┌──────────┐
    │PostgreSQL│   │Redis    │    │MCP Tools │
    │Database  │   │Cache    │    │(Terraform│
    │          │   │         │    │ Docker)  │
    └─────────┘    └─────────┘    └──────────┘
```

## Prerequisites

### Docker Compose (Local Development)
- Docker >= 20.10
- Docker Compose >= 1.29
- 4GB RAM minimum
- 20GB disk space

### Kubernetes (Production)
- Kubernetes >= 1.24
- kubectl >= 1.24
- 2+ worker nodes
- Persistent storage provisioner
- Container registry (Docker Hub, ECR, GCR, etc.)

### Required Information
- Discord bot token (create at https://discord.com/developers/applications)
- Discord channel ID (for incident notifications)
- PostgreSQL credentials (will be generated)
- (Optional) Container registry credentials

## Quick Start

### 1. Clone and Setup

```bash
cd /path/to/NexusOps
cp .env.production .env
# Edit .env with your Discord token and channel ID
nano .env
```

### 2. Docker Compose (Local Testing)

```bash
# Start all services
./scripts/deploy-docker.sh up development

# View status
./scripts/deploy-docker.sh status

# View logs
./scripts/deploy-docker.sh logs nexusops

# Stop services
./scripts/deploy-docker.sh down
```

### 3. Kubernetes (Production)

```bash
# Prepare cluster
./scripts/deploy-k8s.sh deploy nexusops production

# Check status
./scripts/deploy-k8s.sh status

# View logs
./scripts/deploy-k8s.sh logs
```

## Docker Compose Deployment

### Starting Services

```bash
# Start with default configuration
./scripts/deploy-docker.sh up

# Or with specific environment
./scripts/deploy-docker.sh up production
```

### Services Provided

| Service      | Port | Purpose                                |
|--------------|------|----------------------------------------|
| NexusOps     | 8000 | Main application                       |
| PostgreSQL   | 5432 | Database (user: nexusops)              |
| Redis        | 6379 | Caching and queues                     |
| pgAdmin      | 5050 | Database management UI (dev only)      |

### Managing Services

```bash
# View status
./scripts/deploy-docker.sh status

# View logs
./scripts/deploy-docker.sh logs
./scripts/deploy-docker.sh logs nexusops
./scripts/deploy-docker.sh logs postgres

# Connect to database
./scripts/deploy-docker.sh shell

# Test connectivity
./scripts/deploy-docker.sh test

# Restart all services
./scripts/deploy-docker.sh restart

# Stop services
./scripts/deploy-docker.sh down
```

### Accessing Services

- **NexusOps Application**: http://localhost:8000
- **PostgreSQL**: localhost:5432 (credentials in .env)
- **Redis**: localhost:6379
- **pgAdmin**: http://localhost:5050 (dev only)

## Kubernetes Deployment

### Prerequisites Setup

```bash
# 1. Create namespace and secrets
kubectl create namespace nexusops

# 2. Create Discord token secret
kubectl create secret generic nexusops-secrets \
  -n nexusops \
  --from-literal=discord_token=YOUR_TOKEN \
  --from-literal=db_url=postgresql://nexusops:PASSWORD@postgres:5432/nexusops

# 3. Create PostgreSQL credentials
kubectl create secret generic postgres-credentials \
  -n nexusops \
  --from-literal=username=nexusops \
  --from-literal=password=YOUR_SECURE_PASSWORD
```

### Deploy to Kubernetes

```bash
# Option 1: Use deployment script
./scripts/deploy-k8s.sh deploy nexusops production

# Option 2: Manual deployment
kubectl apply -f infra/k8s-postgres.yaml
kubectl apply -f infra/k8s-nexusops.yaml

# Verify deployment
kubectl get pods -n nexusops
kubectl get services -n nexusops
kubectl get pvc -n nexusops
```

### Monitoring Deployment

```bash
# Check pod status
kubectl get pods -n nexusops -w

# View logs
kubectl logs -n nexusops -l app=nexusops -c orchestrator -f

# Describe pod for events
kubectl describe pod POD_NAME -n nexusops

# Check resource usage
kubectl top pods -n nexusops
```

### Accessing Services in Kubernetes

```bash
# Port forward to NexusOps
kubectl port-forward -n nexusops svc/nexusops 8000:80 &

# Port forward to PostgreSQL
kubectl port-forward -n nexusops svc/postgres 5432:5432 &

# Access at:
# - NexusOps: http://localhost:8000
# - PostgreSQL: localhost:5432
```

## Database Setup

### PostgreSQL Initialization

The database is automatically initialized with:

- **Schemas**: `nexusops` and `audit`
- **Tables**: incidents, thread_messages, approvals, audit_logs
- **Indexes**: Performance optimized
- **Views**: Active incidents, audit trails
- **Triggers**: Automatic updated_at timestamps

### Database Schema

```sql
-- Incidents table
- incident_id (VARCHAR, unique)
- status (detecting → proposed → approved → executed → resolved)
- severity (CRITICAL, HIGH, MEDIUM, LOW)
- created_at, updated_at, resolved_at
- incident_metadata (JSONB)

-- Thread Messages
- discord_message_id (for Discord operations)
- message_type (alert, investigation, proposal, approval, execution)
- content (formatted message)

-- Approvals
- approval_type (proposal, execution)
- status (pending, approved, rejected)
- approver_name, approval_reason
- approval_method (emoji, command, timeout)

-- Audit Logs (immutable)
- action (all incident state changes)
- actor, actor_type
- previous_hash, content_hash (SHA256 chain)
- metadata (request details)
```

### Manual Database Operations

```bash
# Connect to PostgreSQL
docker-compose exec postgres psql -U nexusops -d nexusops

# Or via kubectl
kubectl exec -it -n nexusops postgres-0 -- psql -U nexusops -d nexusops

# Useful queries
SELECT * FROM nexusops.active_incidents;
SELECT COUNT(*) FROM audit.logs WHERE created_at > NOW() - INTERVAL '24 hours';
SELECT status, COUNT(*) FROM nexusops.incidents GROUP BY status;
```

## Security

### Best Practices

#### 1. Secrets Management

```bash
# Never commit secrets to git
echo ".env.production" >> .gitignore
echo ".env.local" >> .gitignore

# Use Kubernetes secrets
kubectl create secret generic nexusops-secrets \
  -n nexusops \
  --from-literal=discord_token=xxx \
  --from-literal=db_url=xxx

# Or external secrets operator
helm repo add external-secrets https://charts.external-secrets.io
helm install external-secrets \
  external-secrets/external-secrets \
  -n external-secrets-system \
  --create-namespace
```

#### 2. Database Security

```sql
-- Create separate database user for application
CREATE USER nexusops_app WITH PASSWORD 'strong_password';
GRANT CONNECT ON DATABASE nexusops TO nexusops_app;
GRANT USAGE ON SCHEMA nexusops TO nexusops_app;
GRANT SELECT, INSERT, UPDATE ON ALL TABLES IN SCHEMA nexusops TO nexusops_app;

-- Restrict to specific tables
REVOKE ALL ON nexusops.* FROM nexusops_app;
GRANT SELECT, INSERT, UPDATE ON nexusops.incidents TO nexusops_app;
GRANT SELECT, INSERT ON audit.logs TO nexusops_app;

-- Enable SSL/TLS for PostgreSQL
-- In postgresql.conf:
ssl = on
ssl_cert_file = '/etc/ssl/certs/server.crt'
ssl_key_file = '/etc/ssl/private/server.key'
```

#### 3. Network Security

```yaml
# Kubernetes NetworkPolicy
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: nexusops-network-policy
  namespace: nexusops
spec:
  podSelector:
    matchLabels:
      app: nexusops
  policyTypes:
  - Ingress
  - Egress
  ingress:
  - from:
    - namespaceSelector:
        matchLabels:
          name: ingress-nginx
    ports:
    - protocol: TCP
      port: 8000
  egress:
  - to:
    - podSelector:
        matchLabels:
          app: postgres
    ports:
    - protocol: TCP
      port: 5432
  - to:
    - podSelector:
        matchLabels:
          app: redis
    ports:
    - protocol: TCP
      port: 6379
```

#### 4. Discord Token Security

- Use Discord bot token (not user token)
- Rotate token regularly
- Use channel-specific webhooks when possible
- Implement rate limiting

#### 5. Audit Trail

- All incidents logged to immutable audit table
- SHA256 hash chain for integrity
- Retention policy (default: 7 years)

```sql
-- View audit trail
SELECT * FROM audit.logs 
WHERE incident_id = 'inc-xxxxx'
ORDER BY created_at DESC;
```

## Monitoring & Logging

### Application Logs

```bash
# Docker Compose
./scripts/deploy-docker.sh logs nexusops

# Kubernetes
kubectl logs -n nexusops -l app=nexusops -c orchestrator -f

# Log levels
LOG_LEVEL=DEBUG    # Maximum verbosity
LOG_LEVEL=INFO     # Normal
LOG_LEVEL=WARNING  # Important only
LOG_LEVEL=ERROR    # Errors only
```

### Database Metrics

```sql
-- Active incidents
SELECT COUNT(*) as active_incidents 
FROM nexusops.incidents 
WHERE status != 'resolved';

-- Approval statistics
SELECT 
  approval_type,
  status,
  COUNT(*) as count,
  AVG(EXTRACT(EPOCH FROM (approved_at - created_at))) as avg_approval_time
FROM nexusops.approvals
GROUP BY approval_type, status;

-- Audit log volume
SELECT 
  DATE(created_at) as date,
  COUNT(*) as log_count
FROM audit.logs
GROUP BY DATE(created_at)
ORDER BY date DESC;
```

### Health Checks

```bash
# Application health
curl -s http://localhost:8000/health | jq .

# Database health
kubectl exec -it -n nexusops postgres-0 -- pg_isready

# Discord connectivity
# Check logs for "Discord bot ready"
kubectl logs -n nexusops -l app=nexusops | grep "Discord bot ready"
```

### Prometheus Metrics (Optional)

```yaml
# Add to docker-compose.yml or k8s manifests
prometheus:
  image: prom/prometheus:latest
  volumes:
    - ./prometheus.yml:/etc/prometheus/prometheus.yml
  command:
    - '--config.file=/etc/prometheus/prometheus.yml'
  ports:
    - "9090:9090"
```

```yaml
# prometheus.yml
global:
  scrape_interval: 15s

scrape_configs:
  - job_name: 'nexusops'
    static_configs:
      - targets: ['localhost:8000']
    metrics_path: '/metrics'
```

## Troubleshooting

### Common Issues

#### 1. Discord Connection Failed

```
ERROR: Failed to connect to Discord
```

**Solution:**
- Verify `DISCORD_TOKEN` is correct
- Check Discord developer console for token
- Ensure bot has appropriate intents enabled:
  - `message_content`
  - `reactions`
  - `dm_messages`

#### 2. Database Connection Error

```
ERROR: psycopg2.OperationalError: could not connect to server
```

**Solution:**
```bash
# Check database is running
docker-compose ps postgres
# or
kubectl get pods -n nexusops postgres-0

# Verify credentials in .env
# Test connection
psql -h localhost -U nexusops -d nexusops
```

#### 3. Pod CrashLoopBackOff

```
STATUS: CrashLoopBackOff
```

**Solution:**
```bash
# View pod logs
kubectl logs -n nexusops POD_NAME

# Check resource limits
kubectl describe pod -n nexusops POD_NAME

# Check secrets are created
kubectl get secrets -n nexusops
```

#### 4. Incident Not Appearing in Discord

**Checks:**
1. Verify channel ID: `echo $DISCORD_CHANNEL_ID`
2. Check bot has permissions: Send Messages, Embed Links
3. View application logs for errors
4. Verify incident was created: `SELECT * FROM nexusops.incidents;`

#### 5. High Memory Usage

**Solution:**
- Increase resource limits in kubernetes deployment
- Implement log rotation
- Configure connection pooling in PostgreSQL

### Debug Commands

```bash
# Check all resources
kubectl get all -n nexusops

# Check events
kubectl get events -n nexusops --sort-by='.lastTimestamp'

# Check persistent volumes
kubectl get pv,pvc -n nexusops

# Check network policies
kubectl get networkpolicies -n nexusops

# Test DNS resolution
kubectl run -it --rm debug --image=nicolaka/netshoot --restart=Never -- \
  nslookup postgres.nexusops.svc.cluster.local
```

## Scaling

### Horizontal Scaling

```yaml
# Kubernetes - Update HorizontalPodAutoscaler
apiVersion: autoscaling/v2
kind: HorizontalPodAutoscaler
metadata:
  name: nexusops
spec:
  minReplicas: 2
  maxReplicas: 5
  metrics:
  - type: Resource
    resource:
      name: cpu
      target:
        averageUtilization: 70
  - type: Resource
    resource:
      name: memory
      target:
        averageUtilization: 80
```

### Vertical Scaling

```bash
# Increase resource requests/limits
kubectl set resources deployment nexusops-orchestrator \
  -n nexusops \
  --requests=cpu=500m,memory=1Gi \
  --limits=cpu=2,memory=4Gi
```

### Database Scaling

```sql
-- Enable table partitioning for large audit logs
CREATE TABLE audit.logs_2024 PARTITION OF audit.logs
FOR VALUES FROM ('2024-01-01') TO ('2025-01-01');

-- Create indexes for common queries
CREATE INDEX idx_audit_incident_action ON audit.logs(incident_id, action)
WHERE created_at > CURRENT_DATE - INTERVAL '90 days';
```

## Maintenance

### Regular Tasks

```bash
# Weekly: Database backup
kubectl exec -it -n nexusops postgres-0 -- \
  pg_dump -U nexusops nexusops > backup-$(date +%Y%m%d).sql

# Monthly: Cleanup old logs
DELETE FROM audit.logs WHERE created_at < NOW() - INTERVAL '90 days';

# Quarterly: Update dependencies
docker-compose build --no-cache

# Annually: Review and rotate secrets
kubectl delete secret nexusops-secrets -n nexusops
kubectl create secret generic nexusops-secrets \
  -n nexusops \
  --from-literal=discord_token=NEW_TOKEN \
  --from-literal=db_url=NEW_URL
```

## Support & Documentation

- **GitHub**: https://github.com/your-org/nexusops
- **Issues**: Report bugs and request features
- **Discussions**: Community support
- **Wiki**: Extended documentation

## License

NexusOps is licensed under [Your License]

---

**Last Updated**: April 24, 2026
**Version**: 1.0.0
