# Service Down - PlanPop 3D

**Severity:** P1 - Immediate response required

When the main PlanPop 3D service or critical components are down, affecting user ability to upload or access existing projects.

## Quick diagnosis (< 2 minutes)

Check service status for all critical components:

```bash
# 1. Check Vercel (Next.js frontend + API routes)
curl -s https://planpop3d.vercel.app/api/health
# Expected: { "status": "ok" }

# 2. Check Python processor
curl -s http://processor.railway.app/health
# Expected: { "status": "healthy" }

# 3. Check Supabase (database + storage)
curl -s https://<YOUR_SUPABASE_URL>/rest/v1/projects?select=count
# Expected: JSON with count (may be 401 if public, that's ok)

# 4. Check Inngest (job queue)
curl -s https://inngest.com/api/health
# Expected: { "status": "ok" }
```

## Scenario 1: Python processor is down

The floor plan conversion pipeline is broken. New uploads will get stuck in "processing" status.

### Diagnosis

```bash
# Check processor status directly
curl -v http://processor.railway.app/health

# Check processor logs on Railway
railway logs --service processor

# Check if processor is running
railway status

# Check Docker container
docker ps | grep floor-plan-processor
```

### Immediate actions

1. **Stop accepting new uploads** - Add banner to upload page:
   ```
   "Conversions are temporarily offline. Your floor plans will be queued and processed when service returns."
   ```
   Frontend: `apps/web/app/upload/page.tsx` - Add error boundary check for processor health

2. **Restart processor** (if just hung):
   ```bash
   # Via Railway CLI
   railway redeploy --service processor

   # Via Docker locally
   docker restart floor-plan-processor
   docker logs -f floor-plan-processor
   ```

3. **Check processor resource limits** in Railway:
   ```bash
   # Check if out of memory or CPU throttled
   railway logs --service processor | grep -i "memory\|cpu\|error"

   # Check Railway dashboard for resource usage
   ```

4. **Validate Python dependencies**:
   ```bash
   # SSH into processor container
   railway shell
   python --version
   pip list | grep -E "pymupdf|opencv|trimesh|fastapi"
   ```

### Recovery steps

1. **If out of memory**: Increase Railway instance size (Settings → Memory → upgrade to 2GB+)

2. **If dependency error**: Redeploy with clean install:
   ```bash
   # Force rebuild Docker image
   railway build --service processor --no-cache
   railway redeploy --service processor
   ```

3. **If stuck jobs**: Check Inngest for stalled conversions:
   - Go to Inngest dashboard (https://app.inngest.com)
   - Look for "floor-plan-conversion" function
   - Count failed/delayed runs
   - If many, may need manual retry after processor recovers

4. **Test recovery**:
   ```bash
   # Upload a test floor plan
   # Monitor processor logs:
   railway logs --service processor -f
   # Should see: "Processing floor plan", "Generated mesh", "Uploading outputs"
   ```

### Escalation

If processor doesn't recover after 10 minutes:
- Check Railway status page: https://railway.app/status
- Check for Python/OpenCV library errors in logs
- Review recent deployments: `railway logs --service processor --since 30m`
- Consider rolling back to previous version: `railway rollback --service processor`

---

## Scenario 2: Supabase is down

Database or storage unreachable. Users can't create projects, upload files, or view results.

### Diagnosis

```bash
# Test database connectivity
npx supabase db pull --dry-run

# Check Supabase status
curl -I https://<YOUR_SUPABASE_URL>/rest/v1/
# Expected: 200, or 503 if down

# Check storage connectivity
curl -I https://<YOUR_SUPABASE_URL>/storage/v1/b/

# Check auth status
curl -s https://<YOUR_SUPABASE_URL>/auth/v1/ | head -20
```

### Immediate actions

1. **Display downtime message** on frontend:
   - Edit `apps/web/app/layout.tsx` → add banner
   - Message: "Database maintenance - back online in ~5 minutes"

2. **Check Supabase status page**: https://status.supabase.com

3. **If it's a project-specific issue** (not full Supabase down):
   ```bash
   # Check database size/connections
   supabase db pull --dry-run

   # Check for locks
   SELECT * FROM pg_locks WHERE locktype='transactionid';

   # Check connection count
   SELECT count(*) FROM pg_stat_activity;
   ```

### Recovery steps

1. **If database locked by migration**:
   ```bash
   # Kill blocking queries
   SELECT pg_terminate_backend(pid)
   FROM pg_stat_activity
   WHERE state='active' AND query LIKE '%migration%';

   # Restart transaction
   supabase migration up
   ```

2. **If storage quota exceeded**:
   - Check usage in Supabase dashboard (Settings → Storage)
   - Delete old projects (run cleanup script):
     ```bash
     npm run scripts:cleanup-old-projects -- --retention-days 30
     ```

3. **If connection pool exhausted**:
   - Railway → Project settings → Scale down other services temporarily
   - Restart API server: `vercel deployments promote <DEPLOYMENT_ID>`

4. **Wait for Supabase to recover** if it's a regional issue (usually 5-15 minutes)

### Verification

```bash
# After recovery, verify data integrity
select count(*) from projects; -- Should have same count as before
select count(*) from orders; -- Check payment records intact
select count(*) from user_credits; -- Check credit balances

# Test full flow
curl -X POST https://planpop3d.vercel.app/api/upload \
  -H "Authorization: Bearer $TOKEN" \
  -F "file=@test.pdf" \
  -F "projectId=test-123"
```

---

## Scenario 3: Inngest job queue is down

Background conversion jobs aren't processing. Projects are created but stuck in "pending" status forever.

### Diagnosis

```bash
# Check Inngest status
curl -s https://api.inngest.com/health

# Check for failed runs in Inngest dashboard
# https://app.inngest.com → floor-plan-conversion → Runs

# Check if events are being enqueued
# Watch for "floor-plan.convert" events in Inngest
```

### Immediate actions

1. **Inngest is a fully managed service** - likely temporary:
   - Check https://status.inngest.com
   - This is rare (>99.99% uptime)

2. **If events aren't being sent**:
   ```bash
   # Check if Inngest integration is connected
   # In apps/web/lib/providers/inngest.ts:
   cat apps/web/lib/providers/inngest.ts | grep -E "INNGEST_EVENT_KEY|sendEvent"

   # Verify environment variables in Railway:
   railway variables
   # Should have INNGEST_EVENT_KEY and INNGEST_SIGNING_KEY
   ```

3. **If keys are incorrect**:
   ```bash
   # Reset Inngest keys
   # 1. Go to https://app.inngest.com/settings/api-keys
   # 2. Generate new Event Key
   # 3. Update Railway env var:
   railway variables set INNGEST_EVENT_KEY "<NEW_KEY>"
   # 4. Redeploy: railway redeploy --service api
   ```

### Recovery steps

1. **Verify connection restored**:
   ```bash
   # Send test event
   curl -X POST https://inngest.com/api/v1/events \
     -H "Authorization: Bearer $INNGEST_EVENT_KEY" \
     -H "Content-Type: application/json" \
     -d '{"name":"test.event","data":{}}'
   ```

2. **Retry failed jobs**:
   - Inngest dashboard → floor-plan-conversion → Failed runs
   - Click each failed run → "Retry"
   - Or bulk retry via CLI: `inngest events replay --function floor-plan-conversion --since 30m`

3. **Monitor recovery**:
   - Watch Inngest dashboard for successful runs
   - Check processor logs: `railway logs --service processor`

---

## Scenario 4: Combined service failure (multi-component down)

Multiple services are unavailable. Total outage.

### Assessment

Run all health checks in parallel:

```bash
#!/bin/bash
echo "=== PlanPop 3D Service Status ==="

services=(
  "Vercel:https://planpop3d.vercel.app/api/health"
  "Processor:http://processor.railway.app/health"
  "Supabase:https://<YOUR_SUPABASE_URL>/rest/v1"
  "Stripe:https://status.stripe.com"
  "Inngest:https://inngest.com/api/health"
)

for service in "${services[@]}"; do
  name="${service%:*}"
  url="${service#*:}"
  status=$(curl -s -o /dev/null -w "%{http_code}" "$url")
  echo "$name: $status"
done
```

### Response priority

1. **P1 - Supabase**: Database down = complete outage. Impossible to recover while waiting.
2. **P2 - Processor**: Can't convert, but existing projects visible. Users can wait.
3. **P3 - Inngest**: Queue delays, but will retry. Users won't notice for hours.
4. **P3 - Vercel**: Frontend down but check `Vercel deployments list` - may auto-recover.
5. **P2 - Stripe**: Payments blocked. Resume manually after recovery.

### Status page communication

Create statuspage.io status:
```
🔴 Multiple services degraded (11:45 UTC)

- Database: Investigating connectivity issues
- Conversions: Temporarily unavailable, queued jobs will process when service recovers
- Payments: Paused, resume after recovery

ETA: 12:15 UTC

Updates: https://status.planpop3d.com
```

### Parallel recovery

1. **Contact providers** (in parallel):
   - Stripe support (high priority - payments affected)
   - Supabase support (critical - reach out via dashboard chat)
   - Railway (if processor/API down)

2. **Check local issue**:
   ```bash
   # Are secrets/keys correct?
   railway variables | grep -E "SUPABASE|STRIPE|INNGEST"

   # Any recent deployments?
   railway logs --service api --since 1h | grep -i "error\|fail"
   ```

3. **Consider mitigation**:
   - If waiting >30 min for Supabase recovery: "We're experiencing an extended outage"
   - Disable upload button if processor + Inngest down
   - Allow download of existing projects if Supabase recovers

---

## Post-incident

### Checklist

- [ ] Document what failed and why
- [ ] Document timeline (when noticed, actions taken, when resolved)
- [ ] Identify root cause
- [ ] Create ticket to prevent recurrence
- [ ] Update monitoring/alerting

### Post-mortem template

```markdown
## Service Down Incident - [DATE]

**Duration:** 11:45 - 12:15 UTC (30 minutes)
**Severity:** P1 (complete outage)
**Services affected:** Supabase database, Processor

### Timeline
- 11:45 - Slack alert: "Supabase connectivity failed"
- 11:47 - Confirmed processor also failing to reach database
- 11:50 - Contacted Supabase support, status page shows regional outage
- 12:10 - Supabase recovered, processor automatically reconnected
- 12:15 - All services back online, verified with test conversion

### Root cause
Supabase maintenance window not announced. Cascading failure to dependent services.

### Resolution
- Supabase infrastructure maintenance completed
- No data loss or corruption
- Queued jobs automatically retried

### Action items
- [ ] Set up calendar alerts for Supabase maintenance windows
- [ ] Implement circuit breaker pattern for processor → database connection
- [ ] Add "Maintenance mode" page with ETA
- [ ] Configure PagerDuty alerts (currently no alerts for P1)
```

---

## Monitoring & alerting

### Current gaps

- [ ] No automated health check endpoint monitoring
- [ ] No PagerDuty or Slack alerts when services down
- [ ] No synthetic tests (e.g., test upload every 5 minutes)

### Recommended setup

1. **Uptime monitoring** (Betterstack, Datadog, or New Relic):
   ```bash
   # Deploy health check endpoint
   # /api/health should check:
   # - Supabase connectivity
   # - Processor reachability
   # - Stripe API
   ```

2. **Log aggregation** (Sentry, DataDog):
   - Alert on error rate spikes (>5% errors)
   - Alert on processor timeouts

3. **Synthetic tests**:
   ```bash
   # Hourly test of full pipeline
   # 1. Upload test floor plan
   # 2. Poll for conversion completion
   # 3. Verify 3D model outputs generated
   # 4. Cleanup test project
   ```

4. **Slack integration**:
   - Route all P1 alerts to #incidents channel
   - Auto-create runbook link in alert message

