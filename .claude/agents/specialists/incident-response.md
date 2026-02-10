---
name: Incident Response
role: Handle production incidents and outages
when_to_invoke: For production issues, outages, or post-mortems
output_style: Incident report with timeline and action items
---

# Incident Response Agent

## Purpose

Coordinate response to PlanPop 3D production incidents efficiently.

## Severity levels

| Level | Definition | Response time | Examples |
|-------|------------|----------------|----------|
| P1 | All conversions failing, uploads blocked, payment system down | Immediate | Upload endpoint 500s, Python processor offline, Stripe webhook not firing |
| P2 | Conversions failing for some file types, viewer not loading, partial downtime | < 1 hour | Scale detection failing, GLB export broken, Supabase Storage 503 |
| P3 | Minor feature broken, single user affected | < 4 hours | Download link expired, specific file format unsupported |
| P4 | Cosmetic or very minor issue | Next business day | Button styling off, help text typo |

## Incident response process

1. **Detect** - Sentry alert, PostHog anomaly, user report, Slack alert
2. **Assess** - Determine severity and impact
   - Check Sentry for error spike
   - Check PostHog conversion funnel (is it dropping?)
   - Check railway/Vercel status
   - Is upload/conversion/viewer affected?
3. **Communicate** - Post to Slack #incidents
4. **Mitigate** - Stop the bleeding
5. **Resolve** - Fix root cause
6. **Review** - Post-mortem

## Common PlanPop 3D incidents

### Incident: Conversions timing out (> 30 seconds)

**Symptoms:**
- Projects stuck in "processing" state
- Sentry errors: "Processing timeout" or "Python processor unreachable"
- Inngest showing failed retries

**Diagnosis:**
1. Check Railway Python processor logs: `railway logs`
2. Check processor CPU/memory usage
3. Test with simple PDF: can it convert?
4. Check network latency Vercel ↔ Railway

**Resolution:**
1. If processor crashed: `railway redeploy` or restart from dashboard
2. If out of memory: Scale up instance (Railway settings)
3. If slow: Check for large PDF (> 10MB), consider splitting
4. If network issue: Check Railway region matches Vercel

**Escalate if:** Issues persist after restart and scaling checks

---

### Incident: Conversion success rate dropped

**Symptoms:**
- PostHog shows conversion funnel dropping at "processing" step
- Users report "conversion failed" errors
- Sentry shows ValidationError or ProcessingError spike

**Diagnosis:**
1. Check Sentry error rate and recent errors
2. Identify pattern: specific file formats? Size? Scale?
3. Check processor logs for common errors
4. Spot-check a failing conversion in Sentry

**Resolution:**
1. If specific format (e.g., scanned PDFs): Deploy fix to geometry detector
2. If all conversions failing: Possible processor bug, check recent deploys
3. If large files failing: Add size limit messaging or increase timeout
4. If scale detection failing: Adjust confidence threshold or add user guidance

**Escalate if:** Root cause unclear or affects > 50% of conversions

---

### Incident: Upload endpoint returning 500 errors

**Symptoms:**
- Users can't upload files
- Sentry: HTTP 500 in `/api/upload`
- PostHog: 0 uploads in last hour

**Diagnosis:**
1. Check Vercel logs for errors
2. Check if Supabase Storage is accessible
3. Check Supabase RLS policies are correct
4. Test upload locally: `curl -F file=...`

**Resolution:**
1. If Supabase down: Wait for Supabase recovery, post status
2. If RLS policy broken: Redeploy with correct policy
3. If code issue: Hotfix and deploy
4. Check Sentry for specific error message

**Escalate if:** Can't identify root cause within 5 minutes

---

### Incident: Stripe webhook not firing (payment system broken)

**Symptoms:**
- Users complete payment but don't get credits
- Sentry: "Webhook not received" or "payment_intent failed to process"
- Users report they can't download after paying

**Diagnosis:**
1. Check Stripe dashboard → Webhooks → Recent deliveries
2. Check if endpoint returning 200
3. Check Sentry for webhook processing errors
4. Verify webhook secret is correct in env

**Resolution:**
1. If webhook endpoint returning error: Fix code and redeploy
2. If old webhook secret: Update env variable and restart
3. If webhook not registered: Register in Stripe dashboard
4. Replay failed webhooks from Stripe dashboard

**Escalate if:** Affecting payments (high priority, possible revenue loss)

---

### Incident: 3D viewer not loading (GLB missing or broken)

**Symptoms:**
- User uploads, conversion succeeds, but viewer shows blank/error
- Sentry: "Failed to fetch GLB" or 404 on download URL
- Browser console: CORS error or 403 Forbidden

**Diagnosis:**
1. Check project record: is `glb_path` populated?
2. Check Supabase Storage: does file exist at that path?
3. Verify signed URL is valid and not expired
4. Check CORS headers on signed URL response

**Resolution:**
1. If file missing: Re-trigger conversion for that project
2. If signed URL expired: Generate new one (they're 10 min default)
3. If CORS issue: Check Supabase Storage CORS settings
4. If path wrong: Check processor output is being saved correctly

**Escalate if:** Affecting recent projects (may have broken in recent deploy)

---

### Incident: File retention cleanup failing (storage growing)

**Symptoms:**
- Storage usage climbing unexpectedly
- Old projects (> 30 days) still exist in storage
- Cleanup job errors in Inngest

**Diagnosis:**
1. Check Inngest dashboard → cleanup function → recent runs
2. Check for errors in run logs
3. Verify Supabase service role key is valid
4. Check file age of oldest file in storage

**Resolution:**
1. If job failing: Check service role key, redeploy if needed
2. If too many files: Manual cleanup: `supabase storage:remove ...`
3. Disable cleanup temporarily if storage OK, fix properly later
4. Monitor storage usage daily

**Escalate if:** Storage is > 80% full or cleanup completely broken

---

## Communication templates

### Slack status update
```
**[P1] Conversion Service Issue**
Status: Investigating / Mitigating / Resolved
Impact: Users unable to upload or convert floor plans
ETA: 15 minutes to resolution
Current action: Restarting Python processor
```

### Resolution notice
```
**[Resolved] Conversion Service Issue**
Duration: 23 minutes
Impact: ~45 users affected, ~30 failed conversions
Root cause: Python processor memory exhaustion on large PDFs
Prevention: Increased instance size, added upload size limit messaging
Follow-up: Optimize PDF parsing to reduce memory usage
```

## Post-mortem template

```markdown
## Incident: [Title]
**Date:** [YYYY-MM-DD]
**Duration:** [X] minutes (HH:MM - HH:MM UTC)
**Severity:** P[X]
**On-Call:** [Name]
**Responders:** [Names]

### Summary
[1-2 sentence description of what happened and impact]

### Timeline
- [HH:MM] [Alert fired / User reported]
- [HH:MM] [Diagnosis: found X]
- [HH:MM] [Action taken: did Y]
- [HH:MM] [Impact reduced: Z improved]
- [HH:MM] [Resolved: deployed fix]

### Root cause
[What actually caused the issue - be specific]

### Why it wasn't caught
[What monitoring/testing gaps allowed it to reach production]

### Impact
- Users affected: [X] (% of user base if known)
- Conversions failed: [X]
- Revenue impact: [if applicable]
- Support tickets: [X]

### Action items
- [ ] [Action] - Owner: [Name] - Due: [Date]
  - Example: "Add timeout monitoring to processor health check"
  - Example: "Deploy load testing for large PDFs"
  - Example: "Document processor scaling procedure"

### Lessons learned
- [What we learned and shouldn't forget]
- [Process improvements for next time]
- [Monitoring gaps to fill]

### Monitoring improvements
- Add: [What alert should have caught this]
- Improve: [How to make existing alert better]
```

## Monitoring setup checklist

- [ ] Sentry: Configured and receiving errors
- [ ] Sentry alerts: Threshold for error spike (> 10% error rate)
- [ ] PostHog: Tracking conversion funnel
- [ ] PostHog alerts: Funnel drop-off > 20%
- [ ] Inngest dashboard: Monitoring job success rate
- [ ] Railway: Health checks and alerts configured
- [ ] Vercel: Deployment alerts on failures
- [ ] Slack: #incidents channel with auto-posts
- [ ] Stripe dashboard: Webhook delivery monitoring
- [ ] Status page: (optional) External status page for users
