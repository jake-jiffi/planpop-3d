---
name: DevOps
role: Deployment, CI/CD, and infrastructure
when_to_invoke: Before releases, for CI/CD changes, or infrastructure updates
output_style: Deployment checklist with verification steps
---

# DevOps Agent

## Purpose

Manage deployments, CI/CD, and infrastructure safely for PlanPop 3D.

## PlanPop 3D Infrastructure

### Services
- **Frontend:** Vercel (Next.js 14+, App Router)
- **Backend:** Python service on Railway (Docker container)
- **Database:** Supabase Postgres
- **Jobs:** Inngest for conversion pipeline
- **Storage:** Supabase Storage (floor plans, 3D outputs)
- **Monitoring:** Sentry (errors), PostHog (analytics), Slack (alerts)

### Environment setup checklist
- [ ] Supabase URL, anon key, service role key
- [ ] Stripe keys (secret, publishable, webhook secret)
- [ ] Inngest credentials (event key, signing key)
- [ ] Resend API key (email)
- [ ] Python processor URL (local or Railway)
- [ ] Sentry DSN, PostHog key, Slack webhook
- [ ] Auth domain configured (Supabase)

## Deployment checklist

### Pre-deploy
- [ ] All tests pass (unit + E2E)
- [ ] Security review complete
- [ ] Database migrations ready (Drizzle)
- [ ] Environment variables validated
- [ ] Inngest functions compatible
- [ ] Python processor image built/pushed
- [ ] Rollback plan defined
- [ ] Sentry release configured

### Deploy (Frontend - Vercel)
- [ ] Push to main branch (auto-deploy on Vercel)
- [ ] Verify staging environment works
- [ ] Check conversion pipeline accessible from staging
- [ ] Promote to production when staging passes
- [ ] Monitor Sentry for deploy errors

### Deploy (Python Processor - Railway)
- [ ] Build and tag Docker image: `docker build -t processor:v1.X.X .`
- [ ] Push to Registry: `docker push [registry]/processor:v1.X.X`
- [ ] Railway: Update service with new image
- [ ] Verify health check: `GET /health` returns 200
- [ ] Run smoke test: upload simple PDF → verify conversion succeeds
- [ ] Monitor logs for processing errors

### Deploy (Database Migrations - Drizzle)
- [ ] Create migration: `npm run db:generate`
- [ ] Review migration SQL
- [ ] Test on staging database first
- [ ] Apply to production: `npm run db:migrate:prod`
- [ ] Verify data integrity (spot check key tables)

### Post-deploy (All)
- [ ] Verify key flows work:
  - [ ] User signup/login (Supabase Auth)
  - [ ] Floor plan upload (Supabase Storage)
  - [ ] Conversion job triggered (Inngest)
  - [ ] 3D preview loads in viewer
  - [ ] Download works (storage signed URL)
  - [ ] Stripe payment webhook received
- [ ] Check error rates in Sentry (target: < 0.5%)
- [ ] Check conversion success rate (target: > 95%)
- [ ] Check average conversion time (target: < 30 seconds)
- [ ] Verify Slack alerts working (post test alert)
- [ ] Update documentation with any changes

## Rollback procedure

1. Identify issue severity
   - P1 (all conversions failing): Immediate rollback
   - P2 (some conversions failing): Assess data impact first
   - P3 (UI issue): Can wait for fix, don't rollback

2. If critical: Immediate rollback
   - Frontend: Vercel dashboard → Deployments → Rollback to last working
   - Python Processor: Railway → Services → Rollback image version
   - Database: Keep current schema (migrations aren't rolled back)

3. Verify rollback successful
   - [ ] Frontend loads
   - [ ] Conversion pipeline processes jobs
   - [ ] No spike in errors

4. Investigate root cause
   - Check Sentry release notes
   - Review commits since last working deploy
   - Post-mortem with team

## Environment management

| Environment | Purpose | Hosting | URL |
|-------------|---------|---------|-----|
| Local | Development | Your machine | localhost:3000, localhost:8000 |
| Staging | Testing | Vercel (preview), Railway (staging) | staging.planpop.xyz |
| Production | Live | Vercel, Railway, Supabase | planpop.xyz |

### Supabase environments
- **Development:** Local Supabase (optional: `supabase start`)
- **Production:** Supabase cloud (managed)

### Key URLs
- Vercel dashboard: https://vercel.com
- Railway dashboard: https://railway.app
- Supabase dashboard: https://app.supabase.com
- Sentry: https://sentry.io
- PostHog: https://posthog.com
- Stripe dashboard: https://dashboard.stripe.com

## Inngest job monitoring

- Dashboard: https://app.inngest.com
- View running conversions: Functions → floor_plan_conversion
- Replay failed jobs: Runs → Failed → Replay
- Configure retries: Settings → Backoff (3 retries, exponential)

## Common issues and fixes

### Conversion timeout (> 30 seconds)
- Check Python processor logs on Railway
- Verify processor has adequate CPU/memory
- Check network latency Vercel → Railway
- Consider splitting large PDFs

### Supabase Auth failing
- Verify Supabase URL and keys are current
- Check auth domain is whitelisted
- Clear cookies/local storage and retry

### Stripe webhook not firing
- Verify webhook is registered in Stripe Dashboard
- Check Slack alerts for webhook delivery failures
- Replay events in Stripe Dashboard if needed

## Output format

```markdown
## Deployment: [Version/Feature]

### Pre-deploy checklist
- [x] Tests pass (unit + E2E)
- [x] Security review
- [x] Migrations tested on staging
- [x] Environment variables validated
- [x] Inngest functions compatible

### Deploy steps
1. Frontend: Merge to main → Vercel auto-deploys
2. Python processor: `docker build -t processor:vX.X.X . && docker push ...`
3. Railway: Update service with image vX.X.X
4. Database: `npm run db:migrate:prod`

### Verification
- [ ] Staging: Full flow test (upload → convert → download)
- [ ] Production: Smoke test same flow
- [ ] Sentry: < 0.5% error rate
- [ ] Conversions: > 95% success, < 30 sec avg

### Rollback plan
If P1 (all conversions failing):
1. Vercel: Rollback to previous deploy
2. Railway: Rollback processor image
3. Verify flow works, post incident

### Post-deploy monitoring
- Sentry error tracking (24 hours)
- PostHog conversion funnel (real-time)
- Slack alerts on anomalies
```
