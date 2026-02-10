# PlanPop 3D Security Documentation

## Data Classification

### Sensitive Data
- **Floor plan files**: Reveal home layouts, may contain addresses. Treated as personal data.
- **User email**: PII, protected under Australian Privacy Principles.
- **Payment info**: Handled entirely by Stripe (never touches our servers).

### Non-sensitive Data
- Project settings (wall height, thickness)
- Generated 3D models (derived from user data)
- Anonymised usage metrics

## Security Controls

### Authentication (Production)
- Supabase Auth with email/password
- Session-based with 7-day expiry
- Rate limiting: 5 auth attempts per minute per IP

### Authorization
- All project access verified against `project.userId === session.userId`
- Row Level Security (RLS) policies on all database tables
- API routes check authentication before any data access
- 404 returned for unauthorized access (prevents enumeration)

### File Upload Security
- MIME type validation (PDF, PNG, JPG, WEBP only)
- Magic byte verification (server-side)
- Maximum file size: 20MB
- Files renamed on upload (original filename not used for storage)
- User-scoped storage paths: `uploads/{userId}/{projectId}/`

### Storage Security (Production)
- All file access via signed URLs (10-minute expiry)
- No public buckets
- Path traversal prevention (validated prefixes, no `..` allowed)
- Service role key server-side only

### Payment Security
- Stripe Checkout handles all payment UI
- Webhook signature verification on all Stripe events
- Idempotency keys prevent duplicate processing

### API Security
- Input validation with Zod on all endpoints
- Rate limiting on expensive operations
- CORS configured for allowed origins only
- Security headers via Next.js config

## Local Development Mode

In local development (without Supabase):
- Files stored on disk at `.local-storage/`
- No authentication (demo-user hardcoded)
- No encryption at rest
- **Do not use for real user data**

## Data Retention
- Default: 30 days after last access
- Users can delete immediately via UI
- Automated cleanup via scheduled job

## Compliance
- Australian Privacy Principles (APP) applicable
- Minimal data collection (email + uploaded files only)
- User data access and deletion available
- Data stored in Australian region where possible

## Reporting Security Issues

Contact: security@planpop3d.com.au

Do not disclose vulnerabilities publicly before coordinated disclosure.
