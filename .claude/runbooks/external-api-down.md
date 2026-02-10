# External API Down - PlanPop 3D

**Severity:** P2 - Affects specific features but core functionality may still work

When third-party APIs (Stripe, Resend, Supabase Storage) are unavailable or rate-limited.

## Quick diagnosis (< 2 minutes)

```bash
# 1. Check Stripe status
curl -s https://status.stripe.com/api/v2/status.json | jq '.status.indicator'

# 2. Check Resend status
curl -s https://resend.statuspage.io/api/v2/status.json | jq '.status.indicator'

# 3. Test Stripe connectivity
curl -s https://api.stripe.com/v1/customers \
  -u "$STRIPE_SECRET_KEY:" | head -20

# 4. Check Supabase Storage
curl -I "https://<YOUR_SUPABASE_URL>/storage/v1/b"

# 5. Check Sentry (logging service)
curl -s https://status.sentry.io/ | grep -i status
```

## Scenario 1: Stripe is down or rate-limited

Users can't purchase credits. Download functionality requiring payment is blocked.

### Diagnosis

```bash
# Check Stripe status page
# https://status.stripe.com

# Check for Stripe errors in logs
railway logs --service api | grep -i "stripe\|payment"

# Check local Stripe connectivity
node -e "
const stripe = require('stripe')('$STRIPE_SECRET_KEY');
stripe.customers.list().catch(e => console.log('Error:', e.message));
"

# Check recent Stripe API calls
# https://dashboard.stripe.com/logs
```

### Symptoms

- Users see "Payment processing error" on checkout
- Download button is disabled
- Webhook events for payment completion not received

### Immediate actions

1. **Check Stripe status**:
   ```bash
   # If Stripe.com is down, wait for their recovery
   # Status page updates: https://status.stripe.com
   ```

2. **If it's a connectivity issue** (not Stripe itself):
   ```bash
   # Check Stripe API credentials
   railway variables | grep STRIPE
   # Should have STRIPE_SECRET_KEY and STRIPE_WEBHOOK_SECRET

   # Test with test key (if using live key, might be rate-limited by IP)
   curl -u "sk_test_123:" https://api.stripe.com/v1/customers
   ```

3. **Display graceful downtime message**:
   ```typescript
   // apps/web/app/(auth)/download/page.tsx
   if (!stripeAvailable) {
     return (
       <Alert>
         <AlertCircle className="h-4 w-4" />
         <AlertTitle>Payments temporarily unavailable</AlertTitle>
         <AlertDescription>
           Please try again in a few minutes. Contact support@planpop3d.com if issue persists.
         </AlertDescription>
       </Alert>
     );
   }
   ```

4. **Queue payment for retry**:
   ```sql
   -- If payment attempt failed but looks valid, queue for later retry
   UPDATE orders
   SET status = 'pending_retry',
       retry_at = NOW() + INTERVAL '30 minutes',
       error_message = 'Stripe unavailable - will retry automatically'
   WHERE status = 'processing'
   AND stripe_error LIKE '%temporarily%';

   -- Create background job to retry
   INSERT INTO job_queue (type, payload, scheduled_at)
   VALUES ('stripe_retry', '{"order_id": "..."}', NOW() + INTERVAL '30 minutes');
   ```

### Recovery steps

1. **Wait for Stripe to recover** (usually 5-30 minutes):
   - Monitor status page
   - Check error logs for success

2. **Retry failed payments**:
   ```bash
   # Once Stripe is back, retry webhook processing
   npm run scripts:retry-stripe-webhooks -- --since "30 minutes"
   ```

3. **Manually process payments** (if critical):
   ```bash
   # Create credits directly for user if they paid but webhook failed
   INSERT INTO user_credits (user_id, credits, updated_at)
   VALUES ('user-id', 10, NOW())
   ON CONFLICT (user_id) DO UPDATE SET credits = user_credits.credits + 10;

   # Log for audit
   INSERT INTO credit_transactions (user_id, amount, type, reason)
   VALUES ('user-id', 10, 'manual_grant', 'Stripe webhook failure manual recovery');

   # Notify user
   INSERT INTO email_queue (user_id, type, data)
   VALUES ('user-id', 'credits_granted', '{"amount": 10, "reason": "manual"}');
   ```

### Verification

```bash
# Check payment functionality restored
curl -X POST https://planpop3d.vercel.app/api/checkout \
  -H "Content-Type: application/json" \
  -H "Authorization: Bearer $TOKEN" \
  -d '{"creditsNeeded": 1}'
# Expected: { "sessionUrl": "https://checkout.stripe.com/..." }
```

---

## Scenario 2: Resend (email service) is down

Transactional emails not sending (conversion complete, payment confirmations, password resets).

### Diagnosis

```bash
# Check Resend status
curl -s https://resend.statuspage.io/api/v2/status.json | jq '.status.indicator'

# Check Resend API
curl -s https://api.resend.com/emails \
  -H "Authorization: Bearer $RESEND_API_KEY" | head -20

# Check failed emails in logs
railway logs --service api | grep -i "resend\|email"

# Check email queue
SELECT COUNT(*) as pending_emails FROM email_queue WHERE status = 'pending';
SELECT error_message, COUNT(*) FROM email_queue WHERE status = 'failed' GROUP BY error_message;
```

### Symptoms

- Users not receiving conversion complete emails
- Payment confirmation emails not sent
- Users can't reset password (if applicable)

### Immediate actions

1. **Check Resend status**:
   - https://resend.statuspage.io
   - If down, just wait for recovery

2. **If it's a credential issue**:
   ```bash
   # Verify API key is correct
   railway variables | grep RESEND_API_KEY

   # Test connectivity
   curl -X GET https://api.resend.com/emails \
     -H "Authorization: Bearer $RESEND_API_KEY" \
     -H "Content-Type: application/json"
   # Expected: 200 with email list
   ```

3. **Queue emails for retry**:
   ```sql
   -- Mark failed emails as pending (will retry automatically)
   UPDATE email_queue
   SET status = 'pending',
       retry_count = 0,
       next_retry = NOW() + INTERVAL '5 minutes'
   WHERE status = 'failed'
   AND error_message LIKE '%Resend%unavailable%'
   AND created_at > NOW() - INTERVAL '1 hour';
   ```

4. **Disable email requirement** (if critical):
   ```typescript
   // apps/web/lib/services/email.ts
   export async function sendEmail(props: EmailProps) {
     // If Resend is down, silently succeed (user won't know)
     // Flag email as "soft failed" for manual retry later
     if (RESEND_TEMPORARILY_DISABLED) {
       await logEmailForManualRetry(props);
       return { success: true }; // Return success to caller
     }
     return resend.emails.send(props);
   }
   ```

### Recovery steps

1. **Wait for Resend recovery** (usually <10 minutes)

2. **Retry failed emails**:
   ```bash
   # Background job will auto-retry pending emails
   # Check queue is draining
   SELECT status, COUNT(*) FROM email_queue GROUP BY status;
   ```

3. **Manually send critical emails**:
   ```bash
   # If users need immediate notification, use fallback (console log in dev)
   npm run scripts:send-queued-emails -- --force --recipient admin@planpop3d.com
   ```

### Verification

```bash
# Test email sending
curl -X POST https://planpop3d.vercel.app/api/test/send-email \
  -H "Content-Type: application/json" \
  -d '{"to": "test@example.com", "subject": "Test"}'
# Expected: { "success": true, "messageId": "..." }
```

---

## Scenario 3: Supabase Storage is down

Users can't upload floor plans or download converted 3D models.

### Diagnosis

```bash
# Check Supabase Storage status
curl -I "https://<YOUR_SUPABASE_URL>/storage/v1/b/files/o"
# Expected: 200, or 503 if down

# Check for storage-specific errors
railway logs --service api | grep -i "storage\|bucket"

# Check Supabase status page
curl -s https://status.supabase.com/ | grep -i status
```

### Symptoms

- Upload fails: "Storage unavailable"
- Download fails: "Could not retrieve file"
- 503 or timeout errors from storage.googleapis.com

### Immediate actions

1. **Check Supabase status**:
   - https://status.supabase.com
   - Supabase Storage uses Google Cloud Storage backend

2. **Display downtime message**:
   ```typescript
   // apps/web/app/(auth)/upload/page.tsx
   if (!storageAvailable) {
     return (
       <Alert variant="destructive">
         <AlertCircle />
         <AlertTitle>File upload temporarily unavailable</AlertTitle>
         <AlertDescription>
           Please try again shortly. Your files will be safe once service returns.
         </AlertDescription>
       </Alert>
     );
   }
   ```

3. **Disable upload and download**:
   ```typescript
   // Disable upload form
   <input type="file" disabled title="Storage is temporarily unavailable" />

   // Hide download buttons
   {storageAvailable && <DownloadButton />}
   ```

4. **Queue uploads for later**:
   ```sql
   -- Save upload attempts to retry when storage recovers
   INSERT INTO upload_queue (user_id, project_id, file_data, created_at)
   VALUES ('user-id', 'project-id', file_blob, NOW());
   ```

### Recovery steps

1. **Wait for Supabase/GCS to recover** (usually 5-30 minutes)

2. **Test storage access**:
   ```bash
   # Upload test file
   curl -X POST "https://<YOUR_SUPABASE_URL>/storage/v1/b/files/o/test.txt" \
     -H "Authorization: Bearer $SUPABASE_ANON_KEY" \
     -d "test content"
   ```

3. **Retry queued uploads**:
   ```bash
   npm run scripts:retry-queued-uploads
   ```

### Verification

```bash
# Verify storage working
curl -s https://<YOUR_SUPABASE_URL>/storage/v1/b/files/o \
  -H "Authorization: Bearer $SUPABASE_ANON_KEY" | jq .
# Expected: List of files (or empty list)
```

---

## Scenario 4: Multiple external APIs down

Stripe, Resend, and Supabase Storage all having issues.

### Assessment

1. **Identify which are actually down**:
   ```bash
   for service in stripe resend supabase; do
     echo "=== $service ==="
     # Call appropriate health check
   done
   ```

2. **Prioritize by impact**:
   - **Critical**: Supabase Storage (blocks uploads/downloads)
   - **High**: Stripe (blocks payments)
   - **Medium**: Resend (users miss emails but still can use app)

### Response strategy

1. **Supabase Storage down** (Critical):
   - Disable all file operations
   - Show banner: "File upload/download temporarily offline"
   - Offer: "We'll notify you when service returns"

2. **Stripe down** (High):
   - Hide download buttons requiring payment
   - Allow conversion of paid projects (queue credit deduction for later)
   - Show: "Payments temporarily unavailable - try again soon"

3. **Resend down** (Medium):
   - Log emails to file/database
   - Don't show error to user (they don't care about internal email)
   - Queue for retry when service recovers

### Status page update

```
🔴 Multiple services degraded (14:32 UTC)

- 🔴 Stripe: Investigating payment processing issues
- 🟡 Supabase Storage: Degraded upload/download performance
- 🟢 Email: Service healthy

Impact:
- File uploads: Temporarily disabled
- File downloads: Temporarily disabled
- Payments: Unable to purchase credits
- Conversions: Can proceed, payment will be charged later

ETA: 15:00 UTC
Status: https://status.planpop3d.com/incidents/123
```

---

## Handling rate limits

### Stripe rate limits

```bash
# If getting 429 Rate Limited errors
# Max 100 requests per second to Stripe

# Implement exponential backoff
async function callStripeWithRetry(fn, maxRetries = 3) {
  for (let i = 0; i < maxRetries; i++) {
    try {
      return await fn();
    } catch (error) {
      if (error.code === 'rate_limit_error' && i < maxRetries - 1) {
        const delay = 1000 * Math.pow(2, i); // 1s, 2s, 4s
        await new Promise(r => setTimeout(r, delay));
        continue;
      }
      throw error;
    }
  }
}
```

### Resend rate limits

```bash
# Max 100 emails per second

# Queue emails if hitting rate limit
if (response.status === 429) {
  // Add email back to queue with delay
  await emailQueue.schedule({
    ...emailProps,
    scheduledAt: new Date(Date.now() + 60000) // Retry in 1 minute
  });
}
```

### Supabase Storage rate limits

```bash
# Google Cloud Storage quotas:
# - 1,000 GET requests per second per bucket
# - Large file uploads may be throttled

# Implement request queuing
const uploadQueue = new PQueue({ concurrency: 5 });

await uploadQueue.add(() =>
  supabase.storage
    .from('files')
    .upload(path, file)
);
```

---

## Prevention & monitoring

### Circuit breaker pattern

```typescript
// lib/providers/external-api-client.ts
interface CircuitBreaker {
  isOpen: boolean;
  failureCount: number;
  lastFailureTime: Date;
  successThreshold: number;
  failureThreshold: number;
}

export async function callExternalApi<T>(
  name: string,
  fn: () => Promise<T>,
  breaker: CircuitBreaker
): Promise<T> {
  // If circuit open, fail fast
  if (breaker.isOpen) {
    const recoverTime = 60000; // 1 minute
    if (Date.now() - breaker.lastFailureTime.getTime() > recoverTime) {
      breaker.isOpen = false; // Try to recover
    } else {
      throw new Error(`${name} circuit breaker open`);
    }
  }

  try {
    const result = await fn();
    breaker.failureCount = 0;
    return result;
  } catch (error) {
    breaker.lastFailureTime = new Date();
    breaker.failureCount++;

    if (breaker.failureCount >= breaker.failureThreshold) {
      breaker.isOpen = true;
    }

    throw error;
  }
}
```

### Monitoring setup

Add alerts for external API issues:

```bash
# New Relic / Datadog / Sentry
- Alert if Stripe calls > 5% failure rate
- Alert if Resend email delivery < 95% success rate
- Alert if Supabase Storage unavailable (any 503s)
```

### Fallback strategies

| API | Fallback | Timeline |
|-----|----------|----------|
| Stripe | Queue payment, manual processing | Up to 1 day |
| Resend | Log email, retry later | Up to 24 hours |
| Supabase Storage | Queue file operation, retry | Up to 2 hours |

---

## Post-incident

### Checklist

- [ ] Root cause identified (service issue vs. our issue)
- [ ] Fallback was triggered properly
- [ ] All queued operations retried successfully
- [ ] Users notified if delays > 1 hour
- [ ] Monitoring alert was effective

### Update monitoring

- Add historical context to alert
- Adjust thresholds if too sensitive
- Add follow-up monitoring for queue backlog

