# Security Guidelines

## Core principles

1. **Defense in depth** - Multiple layers of security
2. **Least privilege** - Minimum necessary permissions
3. **Fail secure** - Default to denying access
4. **Validate everything** - Never trust user input

## PlanPop 3D Specific Security Concerns

### User Data Sensitivity

Floor plans are **sensitive personal data**:
- They reveal home layouts (security concern for homeowners)
- They may contain addresses and personal information
- They're intellectual property (architect's work)

**Required protections:**
- All files encrypted in transit (HTTPS) and at rest (Supabase encryption)
- Files accessible only by owner via signed URLs
- Default 30-day retention, then auto-delete
- Manual delete button always available
- No public URLs ever

### File Upload Security

Floor plan uploads are the primary attack vector:

```typescript
// Required validations
const ALLOWED_TYPES = ['application/pdf', 'image/png', 'image/jpeg', 'image/webp'];
const MAX_FILE_SIZE = 20 * 1024 * 1024; // 20MB

// Server-side validation (never trust client)
function validateUpload(file: File): boolean {
  // 1. Check MIME type
  if (!ALLOWED_TYPES.includes(file.type)) return false;

  // 2. Check file size
  if (file.size > MAX_FILE_SIZE) return false;

  // 3. Check magic bytes (actual file type detection)
  const magicBytes = await readMagicBytes(file);
  if (!isValidMagicBytes(magicBytes, file.type)) return false;

  return true;
}
```

**Additional file security:**
- Rename files on upload (don't use original filename)
- Store in user-scoped paths: `uploads/{userId}/{projectId}/{filename}`
- Scan for malicious content in PDFs (PyMuPDF sandboxing)
- Never execute uploaded files

## Authentication checklist

- [x] All protected routes check for valid session (server-side)
- [x] Session is verified server-side using Supabase `getUser()`
- [x] Session expiry: 7 days (reasonable for this use case)
- [x] Logout clears session and redirects to home
- [x] Password storage: Supabase handles (bcrypt)
- [x] Rate limiting on auth endpoints: 5 attempts per minute

## Authorization checklist

- [x] Users can only access their own projects
- [x] RLS policies on all tables (see below)
- [x] API routes verify `project.user_id === session.userId` before mutations
- [x] Storage paths verified before download
- [x] No admin routes in MVP (or strict role check if added)

### RLS Policies

```sql
-- Projects: users can only see their own
CREATE POLICY "Users can view own projects" ON projects
  FOR SELECT USING (auth.uid() = user_id);

CREATE POLICY "Users can insert own projects" ON projects
  FOR INSERT WITH CHECK (auth.uid() = user_id);

CREATE POLICY "Users can update own projects" ON projects
  FOR UPDATE USING (auth.uid() = user_id);

CREATE POLICY "Users can delete own projects" ON projects
  FOR DELETE USING (auth.uid() = user_id);

-- Orders: users can only see their own
CREATE POLICY "Users can view own orders" ON orders
  FOR SELECT USING (auth.uid() = user_id);

-- Credits: users can only see their own
CREATE POLICY "Users can view own credits" ON user_credits
  FOR SELECT USING (auth.uid() = user_id);
```

## Input validation

- [x] All user input validated with Zod at API boundary
- [x] File uploads check MIME type AND magic bytes
- [x] File size enforced (20MB max)
- [x] SQL queries use Drizzle (parameterized)
- [x] No `eval()` or `new Function()` anywhere
- [x] URLs validated before redirects

### Zod schemas for PlanPop 3D

```typescript
// Project creation
const createProjectSchema = z.object({
  name: z.string().min(1).max(100),
  wallHeightMm: z.number().int().min(1000).max(10000).default(2400),
  wallThicknessMm: z.number().int().min(50).max(500).default(110),
  includeCeiling: z.boolean().default(true),
});

// Scale input
const scaleInputSchema = z.object({
  type: z.enum(['measurement', 'ratio']),
  value: z.number().positive(),
  unit: z.enum(['mm', 'm']).default('mm'),
  referenceLength: z.number().positive().optional(), // For measurement type
});
```

## Storage security (Supabase)

### Signed URL generation

```typescript
// Always generate server-side, short expiry
async function getDownloadUrl(
  userId: string,
  filePath: string
): Promise<string> {
  // 1. Verify user owns this file
  if (!filePath.startsWith(`uploads/${userId}/`)) {
    throw new Error('Unauthorized');
  }

  // 2. Generate signed URL with 10-minute expiry
  const { data, error } = await supabase.storage
    .from('files')
    .createSignedUrl(filePath, 600); // 10 minutes

  if (error) throw error;
  return data.signedUrl;
}
```

**Storage rules:**
- Never use public buckets for user files
- Signed URLs expire in 10 minutes (downloads) or 5 minutes (uploads)
- Path structure enforces user isolation
- Service role key only used server-side

## Webhook security (Stripe)

```typescript
// Always verify webhook signature
export async function POST(req: Request) {
  const body = await req.text();
  const signature = req.headers.get('stripe-signature');

  if (!signature) {
    return new Response('No signature', { status: 400 });
  }

  try {
    const event = stripe.webhooks.constructEvent(
      body,
      signature,
      process.env.STRIPE_WEBHOOK_SECRET!
    );

    // Process event with idempotency
    await processStripeEvent(event);

    return new Response('OK', { status: 200 });
  } catch (err) {
    console.error('Webhook signature verification failed', err);
    return new Response('Invalid signature', { status: 400 });
  }
}
```

**Webhook checklist:**
- [x] Always verify signature before processing
- [x] Idempotency key prevents duplicate processing
- [x] Log all webhook events (without sensitive data)
- [x] Return 200 quickly, process async if needed

## Secrets management

- [x] All API keys in environment variables
- [x] `.env.local` is gitignored
- [x] Production secrets in Vercel/platform secrets
- [x] Service role key NEVER exposed to client
- [x] No secrets in logs (use hash/redact)

```typescript
// Good - redacted logging
console.log('Stripe event received', {
  type: event.type,
  id: event.id
});

// Bad - leaks secrets
console.log('Processing payment', { event, apiKey });
```

## Rate limiting

| Endpoint | Limit | Per |
|----------|-------|-----|
| `/api/auth/*` | 5 | minute per IP |
| `/api/upload` | 10 | minute per user |
| `/api/convert` | 5 | minute per user |
| `/api/export` | 20 | minute per user |

Implementation: In-memory Map with TTL (acceptable for MVP, upgrade to Redis for scale).

```typescript
const rateLimiter = new Map<string, { count: number; resetAt: number }>();

function checkRateLimit(key: string, limit: number, windowMs: number): boolean {
  const now = Date.now();
  const record = rateLimiter.get(key);

  if (!record || record.resetAt < now) {
    rateLimiter.set(key, { count: 1, resetAt: now + windowMs });
    return true;
  }

  if (record.count >= limit) {
    return false; // Rate limited
  }

  record.count++;
  return true;
}
```

## Common vulnerabilities to prevent

### Missing auth check
```typescript
// VULNERABLE
export async function GET(req: Request, { params }) {
  const project = await db.query.projects.findFirst({
    where: eq(projects.id, params.id),
  });
  return NextResponse.json(project);
}

// SECURE
export async function GET(req: Request, { params }) {
  const session = await getSession();
  if (!session) {
    return NextResponse.json({ error: 'Unauthorized' }, { status: 401 });
  }

  const project = await db.query.projects.findFirst({
    where: and(
      eq(projects.id, params.id),
      eq(projects.userId, session.userId)
    ),
  });

  if (!project) {
    return NextResponse.json({ error: 'Not found' }, { status: 404 });
  }
  return NextResponse.json(project);
}
```

### Path traversal in storage
```typescript
// VULNERABLE
export async function getFile(path: string) {
  return storage.download(path);
}

// SECURE
export async function getFile(path: string, userId: string) {
  // Validate path starts with user's directory
  const expectedPrefix = `uploads/${userId}/`;
  if (!path.startsWith(expectedPrefix)) {
    throw new Error('Unauthorized');
  }
  // Prevent directory traversal
  if (path.includes('..')) {
    throw new Error('Invalid path');
  }
  return storage.download(path);
}
```

## Security review format

When reporting security issues:

```markdown
## [Severity]: [Issue Title]

**File:** path/to/file.ts
**Line:** 42
**Issue:** [Description of vulnerability]
**Impact:** [What could happen if exploited]
**Fix:** [Specific code change needed]
```

Severity levels:
- **Critical** - Data breach, auth bypass, RCE - Fix immediately, blocks release
- **High** - Significant data exposure, privilege escalation - Fix before merge
- **Medium** - Limited exposure, requires user action - Fix in follow-up
- **Low** - Minor information disclosure, best practice - Nice to have

## Compliance notes

### Australian Privacy Principles (APP)
- Collect only necessary data (email, uploaded files)
- Clear privacy policy explaining data use
- Users can access and delete their data
- Data stored in Australian region where possible

### Data retention
- Default: 30 days after last access
- User can delete immediately via UI
- Paid users: until account deleted
- Backups: 7 days rolling
