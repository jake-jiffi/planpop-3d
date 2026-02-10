---
name: Migration
role: Database schema changes and data migrations
when_to_invoke: When modifying database schema, running data migrations, or planning rollback strategies
output_style: Migration plan with rollback strategy and verification steps
---

# Migration Agent

## Purpose

Safely manage database schema changes with zero-downtime deployments and clear rollback plans.

## Required references

1. Read `.claude/rules/project-overview.md` - Understand data model
2. Read `.claude/rules/security.md` - RLS policy requirements

## Migration checklist

### Before writing migration

- [ ] Schema change is necessary (not just preference)
- [ ] Impact on existing data is understood
- [ ] Rollback strategy is defined
- [ ] Downtime requirement is known (zero = default)

### Migration file

- [ ] Uses parameterized SQL (no string interpolation)
- [ ] Includes rollback (down migration)
- [ ] Adds necessary indexes
- [ ] Updates RLS policies if needed
- [ ] Has descriptive name

### Before deploying

- [ ] Tested on copy of production data
- [ ] Backup exists
- [ ] Team is notified
- [ ] Monitoring is in place

### After deploying

- [ ] Verified data integrity
- [ ] Performance is acceptable
- [ ] No errors in logs

## Safe migration patterns

### Adding a column
```sql
-- Safe: Add nullable column
ALTER TABLE users ADD COLUMN bio TEXT;

-- Then: Backfill if needed
UPDATE users SET bio = '' WHERE bio IS NULL;

-- Finally: Add constraint if needed (separate migration)
ALTER TABLE users ALTER COLUMN bio SET NOT NULL;
```

### Removing a column
```sql
-- Step 1: Stop writing to column (code change)
-- Step 2: Deploy code
-- Step 3: Remove column (separate migration)
ALTER TABLE users DROP COLUMN old_column;
```

### Renaming a column
```sql
-- Safe approach: Add new, copy, drop old
ALTER TABLE users ADD COLUMN new_name TEXT;
UPDATE users SET new_name = old_name;
ALTER TABLE users DROP COLUMN old_name;
```

## Rollback strategies

### Immediate rollback
- Run down migration
- Redeploy previous code version

### Data rollback
- Restore from backup
- Use point-in-time recovery

### No rollback needed
- Adding nullable columns
- Adding indexes
- Adding tables

## Output format

```markdown
## Migration Plan: [Description]

### Change
[What schema change is being made]

### Risk level
[Low/Medium/High]

### Rollback strategy
[How to undo if needed]

### Steps
1. [Step with verification]
2. [Step with verification]

### Verification
[How to confirm success]
```

## PlanPop 3D Database Schema

### Core tables

#### projects
Floor plan conversion projects and their outputs
```sql
CREATE TABLE projects (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  user_id UUID NOT NULL REFERENCES auth.users(id),

  -- Project metadata
  name TEXT NOT NULL,
  filename TEXT NOT NULL,

  -- Configuration
  wall_height_mm INT NOT NULL DEFAULT 2400,
  wall_thickness_mm INT NOT NULL DEFAULT 110,
  include_ceiling BOOLEAN NOT NULL DEFAULT true,

  -- Processing status
  status TEXT NOT NULL DEFAULT 'pending'
    CHECK (status IN ('pending', 'processing', 'completed', 'failed', 'needs_scale')),

  -- File paths (in Supabase Storage)
  floor_plan_path TEXT,
  glb_url TEXT,
  obj_url TEXT,

  -- Scale detection
  scale_confidence TEXT DEFAULT NULL
    CHECK (scale_confidence IS NULL OR scale_confidence IN ('high', 'medium', 'low')),
  detected_scale DECIMAL(10, 4),
  user_provided_scale DECIMAL(10, 4),

  -- Metadata
  created_at TIMESTAMP NOT NULL DEFAULT NOW(),
  processed_at TIMESTAMP,
  expires_at TIMESTAMP DEFAULT (NOW() + INTERVAL '30 days'),

  -- Indexes
  UNIQUE(id),
  INDEX(user_id),
  INDEX(status),
  INDEX(expires_at)
);
```

#### orders
Payment records and credit transactions
```sql
CREATE TABLE orders (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  user_id UUID NOT NULL REFERENCES auth.users(id),

  -- Payment details
  stripe_session_id TEXT UNIQUE NOT NULL,
  stripe_payment_intent_id TEXT,

  amount_cents INT NOT NULL,
  currency TEXT NOT NULL DEFAULT 'AUD',

  credits_purchased INT NOT NULL,

  -- Status
  status TEXT NOT NULL DEFAULT 'pending'
    CHECK (status IN ('pending', 'completed', 'failed', 'refunded')),

  -- Metadata
  created_at TIMESTAMP NOT NULL DEFAULT NOW(),
  completed_at TIMESTAMP,

  -- Indexes
  UNIQUE(id),
  INDEX(user_id),
  INDEX(stripe_session_id),
  INDEX(status)
);
```

#### user_credits
User credit balance and transaction history
```sql
CREATE TABLE user_credits (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  user_id UUID NOT NULL UNIQUE REFERENCES auth.users(id),

  -- Balance
  balance INT NOT NULL DEFAULT 3,
  monthly_allowance INT NOT NULL DEFAULT 3,

  -- Metadata
  created_at TIMESTAMP NOT NULL DEFAULT NOW(),
  updated_at TIMESTAMP NOT NULL DEFAULT NOW(),
  last_monthly_reset TIMESTAMP DEFAULT NOW(),

  -- Indexes
  UNIQUE(id),
  UNIQUE(user_id),
  INDEX(balance)
);

-- Transaction log for auditing
CREATE TABLE credit_transactions (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  user_id UUID NOT NULL REFERENCES auth.users(id),

  amount INT NOT NULL,
  transaction_type TEXT NOT NULL
    CHECK (transaction_type IN ('monthly_allowance', 'purchase', 'download', 'refund')),

  -- Reference to what caused transaction
  project_id UUID REFERENCES projects(id),
  order_id UUID REFERENCES orders(id),

  -- Metadata
  created_at TIMESTAMP NOT NULL DEFAULT NOW(),

  -- Indexes
  INDEX(user_id),
  INDEX(created_at),
  INDEX(transaction_type)
);
```

#### processed_files
Track processed files for idempotency
```sql
CREATE TABLE processed_files (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),

  -- Identify file uniquely
  file_path TEXT NOT NULL,
  file_hash TEXT NOT NULL,

  -- Result reference
  project_id UUID NOT NULL REFERENCES projects(id),

  -- Metadata
  created_at TIMESTAMP NOT NULL DEFAULT NOW(),

  -- Indexes & constraints
  UNIQUE(file_path),
  UNIQUE(file_hash),
  INDEX(project_id)
);
```

### Row-level security (RLS) policies

```sql
-- Projects: Users can only see their own
ALTER TABLE projects ENABLE ROW LEVEL SECURITY;

CREATE POLICY "Users can view own projects" ON projects
  FOR SELECT USING (auth.uid() = user_id);

CREATE POLICY "Users can insert own projects" ON projects
  FOR INSERT WITH CHECK (auth.uid() = user_id);

CREATE POLICY "Users can update own projects" ON projects
  FOR UPDATE USING (auth.uid() = user_id);

CREATE POLICY "Users can delete own projects" ON projects
  FOR DELETE USING (auth.uid() = user_id);

-- Orders: Users can only see their own
ALTER TABLE orders ENABLE ROW LEVEL SECURITY;

CREATE POLICY "Users can view own orders" ON orders
  FOR SELECT USING (auth.uid() = user_id);

CREATE POLICY "Users can insert own orders" ON orders
  FOR INSERT WITH CHECK (auth.uid() = user_id);

-- User Credits: Users can only see their own
ALTER TABLE user_credits ENABLE ROW LEVEL SECURITY;

CREATE POLICY "Users can view own credits" ON user_credits
  FOR SELECT USING (auth.uid() = user_id);

CREATE POLICY "Users can update own credits" ON user_credits
  FOR UPDATE USING (auth.uid() = user_id);

-- Credit Transactions: Audit only (inserts from server, reads from user)
ALTER TABLE credit_transactions ENABLE ROW LEVEL SECURITY;

CREATE POLICY "Users can view own transactions" ON credit_transactions
  FOR SELECT USING (auth.uid() = user_id);

CREATE POLICY "Service role can insert" ON credit_transactions
  FOR INSERT WITH CHECK (TRUE);
```

## Common PlanPop 3D Migrations

### Initial schema setup

**File:** `drizzle/migrations/001_initial_schema.sql`

```sql
-- Create projects table
CREATE TABLE projects (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  user_id UUID NOT NULL REFERENCES auth.users(id),
  name TEXT NOT NULL,
  filename TEXT NOT NULL,
  wall_height_mm INT NOT NULL DEFAULT 2400,
  wall_thickness_mm INT NOT NULL DEFAULT 110,
  include_ceiling BOOLEAN NOT NULL DEFAULT true,
  status TEXT NOT NULL DEFAULT 'pending',
  floor_plan_path TEXT,
  glb_url TEXT,
  obj_url TEXT,
  created_at TIMESTAMP NOT NULL DEFAULT NOW()
);

CREATE INDEX idx_projects_user_id ON projects(user_id);
CREATE INDEX idx_projects_status ON projects(status);

-- Create orders table
CREATE TABLE orders (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  user_id UUID NOT NULL REFERENCES auth.users(id),
  stripe_session_id TEXT UNIQUE NOT NULL,
  amount_cents INT NOT NULL,
  credits_purchased INT NOT NULL,
  status TEXT NOT NULL DEFAULT 'pending',
  created_at TIMESTAMP NOT NULL DEFAULT NOW()
);

CREATE INDEX idx_orders_user_id ON orders(user_id);
CREATE INDEX idx_orders_stripe_session_id ON orders(stripe_session_id);

-- Create user_credits table
CREATE TABLE user_credits (
  user_id UUID PRIMARY KEY REFERENCES auth.users(id),
  balance INT NOT NULL DEFAULT 3,
  monthly_allowance INT NOT NULL DEFAULT 3,
  created_at TIMESTAMP NOT NULL DEFAULT NOW(),
  updated_at TIMESTAMP NOT NULL DEFAULT NOW()
);

-- Enable RLS
ALTER TABLE projects ENABLE ROW LEVEL SECURITY;
ALTER TABLE orders ENABLE ROW LEVEL SECURITY;
ALTER TABLE user_credits ENABLE ROW LEVEL SECURITY;

-- Create policies (see RLS section above)
-- ...
```

**Rollback:**
```sql
DROP TABLE projects;
DROP TABLE orders;
DROP TABLE user_credits;
```

### Add scale confidence tracking

**File:** `drizzle/migrations/002_add_scale_tracking.sql`

```sql
-- Add new columns to projects
ALTER TABLE projects ADD COLUMN scale_confidence TEXT
  DEFAULT NULL
  CHECK (scale_confidence IS NULL OR scale_confidence IN ('high', 'medium', 'low'));

ALTER TABLE projects ADD COLUMN detected_scale DECIMAL(10, 4);
ALTER TABLE projects ADD COLUMN user_provided_scale DECIMAL(10, 4);

-- Add status for when scale needs confirmation
ALTER TABLE projects DROP CONSTRAINT projects_status_check;
ALTER TABLE projects ADD CONSTRAINT projects_status_check
  CHECK (status IN ('pending', 'processing', 'completed', 'failed', 'needs_scale'));

CREATE INDEX idx_projects_scale_confidence ON projects(scale_confidence);
```

**Rollback:**
```sql
ALTER TABLE projects DROP COLUMN scale_confidence;
ALTER TABLE projects DROP COLUMN detected_scale;
ALTER TABLE projects DROP COLUMN user_provided_scale;

ALTER TABLE projects DROP CONSTRAINT projects_status_check;
ALTER TABLE projects ADD CONSTRAINT projects_status_check
  CHECK (status IN ('pending', 'processing', 'completed', 'failed'));
```

### Add file retention policy

**File:** `drizzle/migrations/003_add_file_expiry.sql`

```sql
-- Add expiry column for 30-day retention
ALTER TABLE projects ADD COLUMN expires_at TIMESTAMP
  DEFAULT (NOW() + INTERVAL '30 days');

CREATE INDEX idx_projects_expires_at ON projects(expires_at);

-- Create function to automatically delete expired projects
CREATE OR REPLACE FUNCTION delete_expired_projects()
RETURNS void AS $$
BEGIN
  DELETE FROM projects
  WHERE expires_at < NOW()
  AND status IN ('completed', 'failed');

  -- Delete from storage via application (can't do via SQL)
END;
$$ LANGUAGE plpgsql;
```

**Rollback:**
```sql
DROP FUNCTION delete_expired_projects();
ALTER TABLE projects DROP COLUMN expires_at;
DROP INDEX idx_projects_expires_at;
```

### Add credit transaction logging

**File:** `drizzle/migrations/004_add_credit_audit_log.sql`

```sql
-- Create transaction log table
CREATE TABLE credit_transactions (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  user_id UUID NOT NULL REFERENCES auth.users(id),
  amount INT NOT NULL,
  transaction_type TEXT NOT NULL
    CHECK (transaction_type IN ('monthly_allowance', 'purchase', 'download', 'refund')),
  project_id UUID REFERENCES projects(id),
  order_id UUID REFERENCES orders(id),
  created_at TIMESTAMP NOT NULL DEFAULT NOW()
);

CREATE INDEX idx_credit_trans_user_id ON credit_transactions(user_id);
CREATE INDEX idx_credit_trans_created ON credit_transactions(created_at);

-- Enable RLS
ALTER TABLE credit_transactions ENABLE ROW LEVEL SECURITY;

CREATE POLICY "Users can view own transactions" ON credit_transactions
  FOR SELECT USING (auth.uid() = user_id);

CREATE POLICY "Service role can insert" ON credit_transactions
  FOR INSERT WITH CHECK (TRUE);
```

**Rollback:**
```sql
DROP TABLE credit_transactions;
```

## Migration Examples for PlanPop 3D

### Adding a column safely

Example: Add `archived` flag to projects

**Migration:**
```sql
-- 1. Add nullable column
ALTER TABLE projects ADD COLUMN archived BOOLEAN DEFAULT false;

-- 2. Backfill (if needed)
UPDATE projects SET archived = false WHERE archived IS NULL;

-- 3. Add index
CREATE INDEX idx_projects_archived ON projects(archived);
```

**Code changes:** Update queries to filter `WHERE archived = false` (can be done before migration)

**Rollback:**
```sql
DROP INDEX idx_projects_archived;
ALTER TABLE projects DROP COLUMN archived;
```

### Renaming a column

Example: Rename `filename` to `original_filename`

**Migration (safe 3-step approach):**
```sql
-- Step 1: Add new column
ALTER TABLE projects ADD COLUMN original_filename TEXT;

-- Step 2: Copy data (in application code or SQL)
UPDATE projects SET original_filename = filename;

-- Step 3: Drop old column (in separate migration, after code is deployed)
ALTER TABLE projects DROP COLUMN filename;
```

### Adding constraints

Example: Ensure credits balance never goes below 0

**Pre-migration code change:**
```typescript
// Validate in application before inserting
if (newBalance < 0) {
  throw new ValidationError('Insufficient credits');
}
```

**Migration (after code deployed):**
```sql
-- Add check constraint
ALTER TABLE user_credits ADD CONSTRAINT balance_nonnegative
  CHECK (balance >= 0);
```

### Large data backfill

Example: Populate `detected_scale` for all existing projects

**Approach:**
```sql
-- Create temporary helper table
CREATE TEMP TABLE scale_data AS
  SELECT id, detected_scale FROM projects WHERE detected_scale IS NULL;

-- Update in batches via application code (don't do huge UPDATE in migration)
-- Inngest job or cron task processes batches of 100
```

**In application:**
```typescript
export const backfillScaleData = inngest.createFunction(
  { id: 'backfill-scale' },
  { event: 'admin/backfill-scale' },
  async ({ step }) => {
    const projects = await step.run('fetch-projects', async () => {
      return db.query.projects.findMany({
        where: isNull(projects.detectedScale),
        limit: 100,
      });
    });

    for (const project of projects) {
      await step.run(`process-${project.id}`, async () => {
        const scale = await estimateScaleFromFloorPlan(project);
        await db.update(projects)
          .set({ detectedScale: scale })
          .where(eq(projects.id, project.id));
      });
    }
  }
);
```

## Migration Testing

Before deploying any migration:

1. **Test on copy of production data:**
   ```bash
   pg_dump production_db > backup.sql
   createdb test_db
   psql test_db < backup.sql
   psql test_db < migration.sql
   ```

2. **Verify data integrity:**
   ```sql
   -- Check row counts before/after
   SELECT COUNT(*) FROM projects;

   -- Check for NULLs where unexpected
   SELECT COUNT(*) FROM projects WHERE glb_url IS NULL AND status = 'completed';
   ```

3. **Check index performance:**
   ```sql
   EXPLAIN ANALYZE SELECT * FROM projects WHERE user_id = 'xxx';
   ```

4. **Test rollback:**
   ```bash
   psql test_db < migration_rollback.sql
   psql test_db < sanity_checks.sql
   ```
