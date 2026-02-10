# Database Issues - PlanPop 3D

**Severity:** P1-P2 - Database problems can cascade to entire system

When Supabase database or data integrity issues occur: stuck project states, orphaned files, credit balance problems.

## Quick diagnosis (< 3 minutes)

```bash
# 1. Can you connect to database?
npx supabase db pull --dry-run
# Expected: Succeeds or shows schema diff

# 2. Check for stuck migrations
select * from _supabase_migrations
where name NOT IN (select name from _supabase_migrations_applied);

# 3. Check active connections
select count(*), state from pg_stat_activity group by state;

# 4. Check table sizes
select schemaname, tablename,
  pg_size_pretty(pg_total_relation_size(schemaname||'.'||tablename)) as size
from pg_tables
where schemaname not in ('pg_catalog', 'information_schema')
order by pg_total_relation_size(schemaname||'.'||tablename) desc;
```

## Scenario 1: Projects stuck in "processing" status

### Diagnosis

```sql
-- Find stuck projects
SELECT id, user_id, status, created_at, updated_at
FROM projects
WHERE status = 'processing'
AND updated_at < NOW() - INTERVAL '1 hour'
ORDER BY updated_at DESC;

-- Check if files actually exist in storage
SELECT id, floor_plan_path, output_glb_path, output_obj_path
FROM projects
WHERE status = 'processing'
LIMIT 5;

-- Check Inngest for failed jobs
-- Dashboard: https://app.inngest.com → floor-plan-conversion
-- Filter by project ID or time range
```

### Root causes

1. **Processor crashed during conversion**:
   - Logs will show partial processing
   - Inngest shows job as "failed" or "stalled"

2. **Inngest job enqueued but processor down**:
   - Job in Inngest is "queued" or "waiting"
   - Processor logs show nothing

3. **Database transaction rolled back**:
   - Processing completed but update failed
   - File exists in storage but project status not updated

### Fix stuck projects

**Option 1: Retry Inngest job**

```bash
# If Inngest job is recoverable (processor now up)
# 1. Go to https://app.inngest.com
# 2. Find "floor-plan-conversion" function
# 3. Filter by project_id
# 4. Click "Retry" on failed runs

# Or via script:
npm run scripts:retry-conversions -- --since "2 hours" --status pending
```

**Option 2: Manual update**

```sql
-- If processor finished but database didn't update:
UPDATE projects
SET status = 'completed',
    output_glb_path = 'outputs/[project-id]/model.glb',
    output_obj_path = 'outputs/[project-id]/model.obj',
    updated_at = NOW()
WHERE id = 'stuck-project-id'
AND floor_plan_path IS NOT NULL;

-- Verify update
SELECT status, output_glb_path, output_obj_path
FROM projects
WHERE id = 'stuck-project-id';
```

**Option 3: Mark as failed and notify user**

```sql
-- If output files don't exist in storage
UPDATE projects
SET status = 'failed',
    error_message = 'Conversion processing timeout - please try again',
    updated_at = NOW()
WHERE id = 'stuck-project-id';

-- Queue email notification
INSERT INTO email_queue (user_id, project_id, type, created_at)
VALUES ('user-id', 'stuck-project-id', 'conversion_failed', NOW());
```

### Verification

```bash
# Verify stuck project is now fixed
curl -X GET "https://planpop3d.vercel.app/api/projects/stuck-project-id" \
  -H "Authorization: Bearer $TOKEN"

# Expected: { "status": "completed", "output_glb_path": "..." }
```

---

## Scenario 2: Orphaned files in storage

### Diagnosis

```sql
-- Find files with no matching project
SELECT storage_path
FROM storage.objects
WHERE bucket_id = 'files'
AND name NOT IN (
  SELECT floor_plan_path FROM projects
  UNION ALL
  SELECT output_glb_path FROM projects WHERE output_glb_path IS NOT NULL
  UNION ALL
  SELECT output_obj_path FROM projects WHERE output_obj_path IS NOT NULL
);

-- Count orphaned files by size
SELECT
  COUNT(*) as count,
  SUM(OCTET_LENGTH(metadata::text)) as estimated_size
FROM storage.objects
WHERE bucket_id = 'files'
AND name NOT IN (
  SELECT floor_plan_path FROM projects
  UNION ALL
  SELECT output_glb_path FROM projects WHERE output_glb_path IS NOT NULL
  UNION ALL
  SELECT output_obj_path FROM projects WHERE output_obj_path IS NOT NULL
);
```

### Cleanup steps

1. **Backup orphaned file list** (in case needed for audit):
   ```bash
   # Export to CSV
   psql $SUPABASE_URL << EOF > orphaned_files.csv
   SELECT name, created_at, OCTET_LENGTH(name) as size
   FROM storage.objects
   WHERE bucket_id = 'files'
   AND name NOT IN (
     SELECT floor_plan_path FROM projects
     UNION ALL
     SELECT output_glb_path FROM projects WHERE output_glb_path IS NOT NULL
     UNION ALL
     SELECT output_obj_path FROM projects WHERE output_obj_path IS NOT NULL
   );
   EOF
   ```

2. **Delete orphaned files** (one at a time with verification):
   ```bash
   # Via Supabase API
   for file in $(cat orphaned_files.csv | cut -d',' -f1); do
     echo "Deleting: $file"
     curl -X DELETE "https://<YOUR_SUPABASE_URL>/storage/v1/b/files/o/$file" \
       -H "Authorization: Bearer $SERVICE_ROLE_KEY"
   done

   # Or via dashboard: Storage → files → select old files → Delete
   ```

3. **Verify deletion**:
   ```sql
   -- Count should drop significantly
   SELECT COUNT(*) FROM storage.objects WHERE bucket_id = 'files';

   -- Should be approximately:
   -- 3 * (number of completed projects) + (number of in-progress projects)
   SELECT (SELECT COUNT(*) FROM projects WHERE status = 'completed') * 3
         + (SELECT COUNT(*) FROM projects WHERE status = 'processing');
   ```

### Prevention

- **Auto-delete** incomplete projects after 7 days:
  ```bash
  # Add to scheduled job (Railway Cron)
  npm run cleanup:incomplete-projects -- --older-than 7d
  ```

- **Audit storage** weekly:
  ```bash
  # Scheduled script
  npx ts-node scripts/audit-storage.ts
  # Emails report to ops@planpop3d.com
  ```

---

## Scenario 3: Credit balance inconsistencies

### Diagnosis

```sql
-- Users with negative credits (should be impossible)
SELECT user_id, credits, updated_at
FROM user_credits
WHERE credits < 0
ORDER BY credits ASC;

-- Transactions that don't match credit balance
WITH transactions_sum AS (
  SELECT user_id, SUM(amount) as total_credits
  FROM credit_transactions
  GROUP BY user_id
)
SELECT u.user_id, u.credits, ts.total_credits,
  (u.credits - ts.total_credits) as discrepancy
FROM user_credits u
LEFT JOIN transactions_sum ts ON u.user_id = ts.user_id
WHERE u.credits != COALESCE(ts.total_credits, 0)
ORDER BY ABS(u.credits - COALESCE(ts.total_credits, 0)) DESC;

-- Orders with no credit transaction
SELECT o.id, o.user_id, o.credits_granted, o.created_at
FROM orders o
LEFT JOIN credit_transactions ct ON ct.order_id = o.id
WHERE ct.id IS NULL;
```

### Fix credit balance

**Option 1: Recalculate from transaction log**

```sql
-- Rebuild user_credits from scratch
BEGIN;

-- Get credit sum per user
WITH credit_sums AS (
  SELECT user_id, SUM(amount) as total_credits
  FROM credit_transactions
  GROUP BY user_id
)
UPDATE user_credits u
SET credits = cs.total_credits,
    updated_at = NOW()
FROM credit_sums cs
WHERE u.user_id = cs.user_id;

-- Verify fix
SELECT * FROM user_credits WHERE credits < 0;

COMMIT; -- If no negative credits, commit. Otherwise ROLLBACK.
```

**Option 2: Manual adjustment**

```sql
-- If user should have more credits (e.g., failed payment processing)
UPDATE user_credits
SET credits = credits + 1,
    updated_at = NOW()
WHERE user_id = 'user-id';

-- Log adjustment for audit
INSERT INTO credit_transactions (user_id, amount, type, reason, created_at)
VALUES ('user-id', 1, 'adjustment', 'Manual correction for payment failure', NOW());

-- Notify user
INSERT INTO email_queue (user_id, type, data, created_at)
VALUES ('user-id', 'credits_adjusted', '{"amount": 1}', NOW());
```

### Verification

```bash
# Check a user's credit history
curl -X GET "https://planpop3d.vercel.app/api/user/credits" \
  -H "Authorization: Bearer $TOKEN"

# Expected response
{
  "current_credits": 5,
  "transactions": [
    { "type": "purchase", "amount": 10, "date": "2025-02-04" },
    { "type": "usage", "amount": 5, "date": "2025-02-04" }
  ]
}
```

---

## Scenario 4: Migration stuck or rolled back

### Diagnosis

```bash
# Check migration status
supabase migration list

# Check for in-progress migrations
select * from _supabase_migrations where name like '%in_progress%';

# Check for errors
select * from pg_stat_statements where query like '%migration%'
order by mean_exec_time desc;
```

### Fix migration

**If migration is stuck on a table lock:**

```sql
-- Find blocking query
SELECT pid, usename, application_name, query
FROM pg_stat_activity
WHERE state = 'active'
AND query NOT LIKE '%pg_stat_activity%'
ORDER BY query_start DESC;

-- Kill blocking process (if safe)
SELECT pg_terminate_backend(pid)
FROM pg_stat_activity
WHERE pid != pg_backend_pid()
AND state = 'active'
AND query LIKE '%<TABLE_NAME>%';

-- Retry migration
supabase migration up
```

**If migration has syntax error:**

```bash
# Check migration file
cat drizzle/migrations/[migration_name].sql

# Fix any errors in migration file
# Rollback and try again
supabase migration down
supabase migration up

# If still fails, may need manual intervention:
# 1. Connect to database
# 2. Manually execute fixed SQL
# 3. Update _supabase_migrations table:
-- INSERT INTO _supabase_migrations (name, hash, executed_at)
-- VALUES ('[migration_name]', '[hash]', NOW());
```

### Rollback migration

```bash
# If migration caused data loss or corruption
supabase migration down

# Verify previous schema
supabase db pull --dry-run

# If correct, keep rolled back. If not, investigate further.
```

---

## Scenario 5: Connection pool exhausted

### Diagnosis

```sql
-- Check current connections
SELECT count(*) as total_connections, state
FROM pg_stat_activity
GROUP BY state;

-- Check max connections
SHOW max_connections;

-- Check idle connections taking up slots
SELECT pid, usename, state, query_start
FROM pg_stat_activity
WHERE state = 'idle'
AND query_start < NOW() - INTERVAL '30 minutes'
ORDER BY query_start ASC;
```

### Immediate actions

1. **Kill idle connections** (safe to do):
   ```sql
   SELECT pg_terminate_backend(pid)
   FROM pg_stat_activity
   WHERE state = 'idle'
   AND query_start < NOW() - INTERVAL '1 hour';
   ```

2. **Reduce active connections**:
   - Stop processor temporarily: `railway pause --service processor`
   - Stop background jobs: Pause Inngest temporarily
   - Reduce API server instances: `railway scale --service api --count 1`

3. **Increase pool size** (Supabase):
   - Settings → Database → PgBouncer → Max clients: increase to 200+
   - Or upgrade to higher tier (allows more connections)

4. **Implement connection pooling** in app:
   ```typescript
   // lib/db/client.ts
   // Use PgBouncer or connection pool
   // Set max pool size to 20 (not 100)
   export const db = drizzle(sql`
     postgresql://... with max_pool_size=20
   `);
   ```

---

## Scenario 6: Disk space critical

### Diagnosis

```sql
-- Check database size
SELECT pg_size_pretty(pg_database_size('postgres'));

-- Check largest tables
SELECT schemaname, tablename,
  pg_size_pretty(pg_total_relation_size(schemaname||'.'||tablename)) as size
FROM pg_tables
WHERE schemaname = 'public'
ORDER BY pg_total_relation_size(schemaname||'.'||tablename) DESC
LIMIT 10;

-- Check storage bucket sizes
SELECT bucket_id, COUNT(*) as file_count,
  pg_size_pretty(SUM(OCTET_LENGTH(name))) as estimated_size
FROM storage.objects
GROUP BY bucket_id;
```

### Cleanup steps

1. **Delete old completed projects** (>90 days):
   ```bash
   npm run cleanup:old-projects -- --retention-days 90
   ```

2. **Delete incomplete/failed projects** (>30 days):
   ```bash
   npm run cleanup:incomplete-projects -- --retention-days 30
   ```

3. **Vacuum database** (reclaim space):
   ```sql
   VACUUM ANALYZE;
   ```

4. **Archive and delete large projects** (>100MB output):
   ```bash
   # Export to external storage (AWS S3, Google Cloud)
   npm run scripts:archive-large-projects -- --threshold-mb 100 --destination s3://archive/

   # Then delete from database
   DELETE FROM projects WHERE id = 'archived-project-id';
   ```

5. **Upgrade Supabase plan** (if consistently close to limit):
   - Current plan: Free (500MB database)
   - Consider: Pro ($25/month, 8GB database)
   - Or: Custom plan (>8GB)

---

## Post-database-incident

### Recovery verification

After any database fix, run these checks:

```bash
# 1. Verify data integrity
npm run scripts:validate-data

# 2. Verify connections healthy
curl -s https://planpop3d.vercel.app/api/health | jq .database

# 3. Test full pipeline
npm run test:e2e:critical-flow

# 4. Check error rates
# Monitor https://sentry.io or https://app.posthog.com
# Error rate should return to <0.5%
```

### Alert and monitoring

Set up alerts for:

```sql
-- Alert if projects stuck in processing >1 hour
-- Alert if credit balance discrepancy >$100
-- Alert if orphaned files >1GB
-- Alert if connection count >150
-- Alert if database size >400MB (on Free plan)
```

### Prevention checklist

- [ ] Database backups enabled (Supabase: automatic daily)
- [ ] Connection pool configured in app (max 20)
- [ ] Automatic cleanup jobs scheduled (incomplete projects)
- [ ] Data validation in code (Zod schemas on all inputs)
- [ ] Transaction wrapping for critical operations
- [ ] Monthly audit of data consistency
- [ ] Monitoring/alerting configured for all scenarios above

