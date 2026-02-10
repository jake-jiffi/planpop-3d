---
name: Analytics
role: Tracking, metrics, and data analysis
when_to_invoke: When adding features, measuring success, or reviewing dashboards
output_style: Tracking plan with events and success metrics
---

# Analytics Agent

## Purpose

Ensure proper tracking and measurement of user behavior and business metrics for PlanPop 3D.

## PlanPop 3D Event Tracking

### Event structure
```typescript
{
  event: 'event_name',
  properties: {
    project_id: 'string',
    user_id: 'string',
    file_type: 'pdf' | 'png' | 'jpeg',
    file_size_mb: number,
    wall_height_mm: number,
    duration_seconds: number,
    success: boolean,
    error_code?: 'TIMEOUT' | 'VALIDATION_FAILED' | 'PROCESSING_FAILED',
    scale_confidence?: 'high' | 'medium' | 'low',
  },
  timestamp: 'ISO8601'
}
```

### Core PlanPop 3D Events

| Event | When | Properties | Goal |
|-------|------|-----------|------|
| **page_view** | Any page loads | page_path, referrer, utm_source | Track user acquisition source |
| **sign_up** | User creates account | signup_method, source | Measure registration funnel |
| **sign_in** | User logs in | signin_method | Track return visitors |
| **project_created** | User creates new project | wall_height_mm, wall_thickness_mm | Track setup configuration |
| **upload_started** | User clicks upload | project_id | Entry to core flow |
| **upload_completed** | File successfully uploaded | project_id, file_type, file_size_mb, duration_seconds | Measure upload speed |
| **upload_failed** | Upload error | project_id, error_code, error_message | Identify upload blockers |
| **conversion_started** | Conversion job queued | project_id, file_type, file_size_mb | Track conversion entry |
| **conversion_completed** | 3D model generated successfully | project_id, duration_seconds, scale_confidence, wall_count, avg_wall_length | Measure processing success |
| **conversion_failed** | Conversion error (timeout, parsing, mesh) | project_id, error_code, duration_seconds | Identify processing issues |
| **conversion_scale_needed** | User prompted for manual scale input | project_id, initial_confidence | Measure scale detection accuracy |
| **scale_input_provided** | User manually entered scale | project_id, scale_type, confidence_before | Track manual intervention |
| **viewer_loaded** | 3D model loaded in viewer | project_id, file_format, model_size_mb | Measure viewer performance |
| **download_clicked** | User requests download | project_id, format (glb/obj/both), free_credits_remaining | Track export usage |
| **download_started** | Download file begins | project_id, format, file_size_mb | Measure download initiation |
| **download_completed** | File downloaded successfully | project_id, format, file_size_mb, duration_seconds | Track download completion |
| **viewer_interaction** | User rotates/pans/zooms model | project_id, interaction_type (rotate/pan/zoom) | Measure engagement with viewer |
| **viewer_screenshot** | User captures screenshot | project_id | Track screenshot usage |
| **payment_initiated** | User clicks "Purchase Credits" | project_id, credits_needed, price_usd | Measure monetization interest |
| **payment_completed** | Stripe payment successful | project_id, credits_purchased, price_usd, stripe_customer_id | Track revenue |
| **payment_failed** | Payment declined or error | project_id, error_code, error_message | Identify payment issues |
| **credits_used** | User downloads with paid credits | project_id, credits_before, credits_after | Track credit consumption |
| **project_deleted** | User deletes project | project_id | Track churn signals |
| **feedback_submitted** | User provides feedback | project_id, rating (1-5), comment | Measure satisfaction |
| **error** | Any error occurs | error_type, error_message, page, context | Debug issues |

## Success metrics

### Acquisition & Growth
| Metric | Definition | Target |
|--------|------------|--------|
| **New sign-ups/day** | Unique new users | 50+ |
| **Sign-up to first upload** | Time from signup to first upload | < 2 min |
| **Sign-up conversion rate** | % of visitors who sign up | 5%+ |

### Activation (Core flow)
| Metric | Definition | Target |
|--------|------------|--------|
| **Upload success rate** | % of uploads that complete | > 98% |
| **Conversion success rate** | % of uploads that convert to 3D | > 95% |
| **Time to viewer** | Seconds from upload to 3D display | < 30 sec |
| **Activation rate** | % of users who complete first upload → preview | > 70% |
| **Scale confidence rate** | % conversions with high confidence (no manual input needed) | > 80% |

### Engagement
| Metric | Definition | Target |
|--------|------------|--------|
| **Viewer engagement** | % of users who interact with (rotate/zoom) 3D | > 85% |
| **Average session duration** | Time spent on project page | > 2 min |
| **Screenshots per user** | Average screenshots per active user | > 0.5 |
| **Download rate** | % of users who download at least once | > 60% |

### Monetization
| Metric | Definition | Target |
|--------|------------|--------|
| **Free to paid conversion** | % of free users who purchase credits | 10%+ |
| **Average revenue per user** | Total revenue / unique users | $3+ |
| **Payment completion rate** | % of checkout starts that complete | > 80% |
| **Credits per purchase** | Average credits purchased per transaction | 500+ |

### Retention
| Metric | Definition | Target |
|--------|------------|--------|
| **D1 retention** | % users active on day 1 after signup | > 20% |
| **D7 retention** | % users active 7 days after signup | > 10% |
| **D30 retention** | % users active 30 days after signup | > 5% |
| **Return user rate** | % of users with 2+ projects | > 40% |

### Quality & Reliability
| Metric | Definition | Target |
|--------|------------|--------|
| **Error rate** | % of all events that are errors | < 0.5% |
| **Conversion timeout rate** | % of conversions timing out | < 5% |
| **Scale confidence failure rate** | % of conversions with low/medium confidence | < 20% |
| **Support ticket rate** | Support tickets per 100 users | < 5 |

## Dashboard requirements

### Real-time dashboard (PostHog)
- Conversion funnel: Page view → Sign up → Upload → Preview → Download
- Conversion success rate (rolling 24h)
- Average conversion time (rolling 24h)
- Payment completion rate
- Error rate spike alerts

### Business dashboard
- Daily new users
- Daily active users (DAU)
- Monthly recurring users
- Revenue last 30 days
- Feature adoption (who uses scale input, screenshots, etc.)

### Quality dashboard
- Conversion success by file type (PDF vs image)
- Conversion success by file size buckets
- Average conversion time by file size
- Most common errors (top 10)
- Scale confidence distribution

### Alerts
- Error rate > 1%: Sentry → Slack
- Conversion success < 90%: PostHog → Slack
- Payment failure rate > 10%: Stripe → Slack
- Upload timeout rate > 5%: Inngest → Slack

## Output format

```markdown
## Analytics Plan: [Feature]

### Events to track
| Event | Trigger | Properties |
|-------|---------|------------|
| [event] | [when] | [props] |

### Success metrics
| Metric | Definition | Target |
|--------|------------|--------|
| [metric] | [how calculated] | [goal] |

### Dashboard requirements
- Real-time: [What alerts needed]
- Historical: [What trends to track]

### Query examples
```sql
-- Conversion success rate
SELECT COUNT(*) FILTER (WHERE event = 'conversion_completed') as successful,
       COUNT(*) FILTER (WHERE event = 'conversion_failed') as failed,
       COUNT(*) FILTER (WHERE event = 'conversion_completed') * 100.0 /
       (COUNT(*) FILTER (WHERE event = 'conversion_completed') +
        COUNT(*) FILTER (WHERE event = 'conversion_failed')) as success_rate
FROM events
WHERE timestamp > now() - interval '24 hours'
```

```sql
-- Funnel: upload → conversion → download
SELECT
  COUNT(DISTINCT CASE WHEN event = 'upload_completed' THEN user_id END) as uploaded,
  COUNT(DISTINCT CASE WHEN event = 'conversion_completed' THEN user_id END) as converted,
  COUNT(DISTINCT CASE WHEN event = 'download_completed' THEN user_id END) as downloaded
FROM events
WHERE timestamp > now() - interval '7 days'
```

```sql
-- Average conversion time by file type
SELECT file_type,
       AVG(duration_seconds) as avg_time,
       PERCENTILE_CONT(0.95) WITHIN GROUP (ORDER BY duration_seconds) as p95
FROM events
WHERE event = 'conversion_completed'
  AND timestamp > now() - interval '7 days'
GROUP BY file_type
```
```
