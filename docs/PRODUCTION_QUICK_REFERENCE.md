# NexusOps Production Deployment - Quick Reference

## One-Liner Quick Start

### Docker Compose (Local Development)
```bash
cp .env.production .env && \
nano .env && \
./scripts/deploy-docker.sh up development
```

### Kubernetes (Production)
```bash
./scripts/deploy-k8s.sh deploy nexusops production
```

## Essential Commands

### Docker Compose

```bash
# Start services
./scripts/deploy-docker.sh up [environment]

# View status
./scripts/deploy-docker.sh status

# View logs
./scripts/deploy-docker.sh logs [service]

# Test connectivity
./scripts/deploy-docker.sh test

# Connect to database
./scripts/deploy-docker.sh shell

# Stop services
./scripts/deploy-docker.sh down
```

### Kubernetes

```bash
# Deploy everything
./scripts/deploy-k8s.sh deploy [namespace] [environment]

# Check status
./scripts/deploy-k8s.sh status

# View logs
./scripts/deploy-k8s.sh logs

# Setup port forwarding
./scripts/deploy-k8s.sh port-forward

# Cleanup
./scripts/deploy-k8s.sh cleanup
```

## Configuration Files

| File | Purpose | Created |
|------|---------|---------|
| `.env.production` | Production environment variables | ✅ |
| `Dockerfile` | Docker container image | ✅ |
| `docker-compose.yml` | Local development environment | ✅ |
| `infra/k8s-nexusops.yaml` | Kubernetes NexusOps deployment | ✅ |
| `infra/k8s-postgres.yaml` | Kubernetes PostgreSQL database | ✅ |
| `scripts/init-db.sql` | Database initialization script | ✅ |
| `scripts/deploy-docker.sh` | Docker Compose automation | ✅ |
| `scripts/deploy-k8s.sh` | Kubernetes deployment script | ✅ |
| `docs/PRODUCTION_DEPLOYMENT.md` | Full deployment documentation | ✅ |

## Prerequisites Checklist

### Docker Compose
- [ ] Docker >= 20.10 installed
- [ ] Docker Compose >= 1.29 installed
- [ ] 4GB RAM available
- [ ] 20GB disk space available

### Kubernetes
- [ ] Kubernetes cluster accessible
- [ ] kubectl configured and authenticated
- [ ] 2+ worker nodes available
- [ ] Persistent storage provisioner (default-sc or similar)
- [ ] Container registry setup (if not using docker-compose)

### Discord Configuration
- [ ] Discord bot created at https://discord.com/developers/applications
- [ ] Bot token obtained and noted
- [ ] Bot added to Discord server
- [ ] Channel ID obtained (right-click channel → Copy Channel ID)
- [ ] Bot permissions set (Send Messages, Embed Links, Manage Reactions)

## Quick Database Access

### Docker Compose
```bash
# Connect to PostgreSQL
./scripts/deploy-docker.sh shell

# Useful queries
SELECT * FROM nexusops.active_incidents;
SELECT * FROM nexusops.incidents ORDER BY created_at DESC LIMIT 10;
SELECT COUNT(*) FROM audit.logs;
```

### Kubernetes
```bash
# Connect to PostgreSQL
kubectl exec -it -n nexusops postgres-0 -- psql -U nexusops -d nexusops

# View recent incidents
kubectl exec -it -n nexusops postgres-0 -- psql -U nexusops -d nexusops \
  -c "SELECT incident_id, status, severity FROM nexusops.incidents ORDER BY created_at DESC LIMIT 5;"
```

## Troubleshooting Quick Reference

| Issue | Check | Fix |
|-------|-------|-----|
| Discord not connecting | `DISCORD_TOKEN` in .env | Verify token at Discord dev console |
| Database won't start | `docker ps` or `kubectl get pods` | Check logs: `./scripts/deploy-docker.sh logs postgres` |
| No incidents showing | Application logs | Verify Discord channel ID is correct |
| High memory usage | `docker stats` or `kubectl top pods` | Increase resource limits |
| Can't connect to DB | Test connectivity | Verify DB credentials and host |

## Service URLs

### Docker Compose (After `./scripts/deploy-docker.sh up`)
- **NexusOps**: http://localhost:8000
- **PostgreSQL**: localhost:5432
- **Redis**: localhost:6379
- **pgAdmin** (dev): http://localhost:5050

### Kubernetes (After `./scripts/deploy-k8s.sh deploy`)
```bash
# Get service endpoints
kubectl get svc -n nexusops

# Port forward
kubectl port-forward -n nexusops svc/nexusops 8000:80 &
kubectl port-forward -n nexusops svc/postgres 5432:5432 &
```

## Environment Variables

Essential variables in `.env.production`:

```bash
# Discord
DISCORD_TOKEN=your_bot_token
DISCORD_CHANNEL_ID=your_channel_id

# Database
DATABASE_URL=postgresql://nexusops:password@postgres:5432/nexusops
DB_USER=nexusops
DB_PASSWORD=secure_password

# Application
ENV=production
LOG_LEVEL=INFO
```

## Workflow

### Initial Setup
1. Set up `.env.production` with Discord credentials
2. Choose deployment method (Docker Compose or Kubernetes)
3. Run deployment script
4. Verify services are running
5. Test incident trigger

### Day-to-Day Operations
1. Monitor application logs
2. Check incident backlog
3. Review approval requests in Discord
4. Monitor database performance

### Maintenance
1. Weekly: Backup database
2. Monthly: Review logs and cleanup
3. Quarterly: Update dependencies
4. Annually: Rotate secrets

## Performance Tuning

### PostgreSQL
```sql
-- Check slow queries
SELECT query, calls, total_time, mean_time 
FROM pg_stat_statements 
ORDER BY mean_time DESC LIMIT 10;

-- Check index usage
SELECT schemaname, tablename, indexname, idx_scan 
FROM pg_stat_user_indexes 
ORDER BY idx_scan DESC;
```

### NexusOps
- Increase `--replicas` in Kubernetes HPA
- Increase resource `requests` and `limits`
- Enable Redis caching
- Implement log rotation

## Emergency Procedures

### Database Backup
```bash
# Docker Compose
docker-compose exec postgres pg_dump -U nexusops nexusops > backup.sql

# Kubernetes
kubectl exec -it -n nexusops postgres-0 -- \
  pg_dump -U nexusops nexusops > backup.sql
```

### Database Restore
```bash
# Docker Compose
docker-compose exec -T postgres psql -U nexusops nexusops < backup.sql

# Kubernetes
kubectl exec -i -n nexusops postgres-0 -- \
  psql -U nexusops nexusops < backup.sql
```

### Emergency Rollback
```bash
# Docker Compose
docker-compose down
git checkout Dockerfile docker-compose.yml
./scripts/deploy-docker.sh up production

# Kubernetes
kubectl rollout undo deployment/nexusops-orchestrator -n nexusops
```

## Next Steps

1. **Test Docker Compose Locally**
   ```bash
   ./scripts/deploy-docker.sh up development
   ```

2. **Configure for Your Environment**
   - Update `.env.production` with real values
   - Test incident trigger

3. **Deploy to Kubernetes**
   ```bash
   ./scripts/deploy-k8s.sh deploy nexusops production
   ```

4. **Set Up Monitoring**
   - Configure log aggregation
   - Set up alerts
   - Monitor metrics

5. **Documentation & Runbooks**
   - Document team processes
   - Create incident response runbooks
   - Train team on NexusOps

---

**For detailed information, see**: `docs/PRODUCTION_DEPLOYMENT.md`

**Created**: April 24, 2026
**Version**: 1.0.0
