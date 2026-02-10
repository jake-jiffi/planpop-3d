# Project Overview

## What is PlanPop 3D?

PlanPop 3D is a web application that converts 2D floor plans into interactive 3D white-card models. Users upload a PDF or image of a floor plan, the system detects walls and structure, and generates a 3D model they can walk through in their browser and download in standard formats (GLB, OBJ).

The core value proposition is **speed and simplicity** - turn a 2D plan into usable 3D without learning 3D modelling software.

## Architecture

### System boundaries

```
┌─────────────────────────────────────────────────────────────────────────┐
│                           PLANPOP 3D                                     │
├─────────────────────────────────────────────────────────────────────────┤
│  ┌─────────────────┐  ┌─────────────────┐  ┌─────────────────────────┐  │
│  │   Landing       │  │   Upload &      │  │   Project Dashboard     │  │
│  │   Page          │  │   Conversion    │  │   (Viewer, Downloads)   │  │
│  │                 │  │   Flow          │  │                         │  │
│  └─────────────────┘  └─────────────────┘  └─────────────────────────┘  │
│           │                   │                        │                 │
│           └───────────────────┴────────────────────────┘                 │
│                               │                                          │
│  ┌────────────────────────────┴────────────────────────────────────┐    │
│  │                        API ROUTES                                │    │
│  │  /api/upload  /api/convert  /api/export  /api/webhook/stripe    │    │
│  └─────────────────────────────────────────────────────────────────┘    │
│                               │                                          │
│           ┌───────────────────┼───────────────────┐                     │
│           ▼                   ▼                   ▼                     │
│  ┌─────────────────┐ ┌─────────────────┐ ┌─────────────────┐           │
│  │   SUPABASE      │ │    INNGEST      │ │    PYTHON       │           │
│  │   - Auth        │ │    - Job Queue  │ │    PROCESSOR    │           │
│  │   - Postgres    │ │    - Retries    │ │    - PDF Parse  │           │
│  │   - Storage     │ │    - Backoff    │ │    - CV/OpenCV  │           │
│  │                 │ │                 │ │    - 3D Gen     │           │
│  └─────────────────┘ └─────────────────┘ └─────────────────┘           │
└─────────────────────────────────────────────────────────────────────────┘
                                │
                ┌───────────────┼───────────────┐
                ▼               ▼               ▼
         [Stripe]        [Resend]        [Sentry/PostHog]
         Payments        Email           Observability
```

### Key components

| Component | Purpose | Location |
|-----------|---------|----------|
| Landing Page | Marketing, upload CTA | `apps/web/app/page.tsx` |
| Upload Flow | File upload, validation | `apps/web/app/upload/` |
| Project Dashboard | Viewer, settings, downloads | `apps/web/app/project/[id]/` |
| 3D Viewer | Three.js viewer component | `apps/web/components/viewer/` |
| API Routes | Backend endpoints | `apps/web/app/api/` |
| Python Processor | Floor plan parsing, 3D generation | `services/processor/` |
| Inngest Functions | Background job orchestration | `inngest/functions/` |
| Database Schema | Drizzle schema | `drizzle/schema.ts` |

### Data flow

**Main conversion flow:**

1. User uploads floor plan (PDF/PNG/JPG) → stored in Supabase Storage
2. API creates project record in Postgres with `status: pending`
3. Inngest job triggered for conversion
4. Python processor:
   - Downloads file from storage
   - Detects if vector PDF or raster (image/scanned)
   - Extracts wall geometry (PyMuPDF for vector, OpenCV for raster)
   - Generates 3D mesh (trimesh)
   - Exports GLB and OBJ
5. Outputs uploaded to Supabase Storage
6. Project record updated with output paths, `status: completed`
7. User sees 3D preview, can download files

**Payment flow:**

1. User clicks "Download" on project page
2. If no credits, redirect to Stripe Checkout
3. Stripe webhook confirms payment
4. Credits added to user account
5. User can download files via signed URLs

## Tech stack

| Layer | Technology | Why |
|-------|------------|-----|
| Framework | Next.js 14+ (App Router) | Server components, API routes, fast builds |
| Language | TypeScript (strict) | Type safety, better tooling |
| Database | Supabase Postgres | Managed, RLS, real-time if needed |
| ORM | Drizzle | Type-safe, lightweight, good migrations |
| Auth | Supabase Auth | Integrated with DB, simple |
| Storage | Supabase Storage | Integrated, signed URLs |
| Jobs | Inngest | Retries, idempotency, observability |
| Payments | Stripe Checkout | Standard, reliable |
| Email | Resend | Simple API, good deliverability |
| 3D Viewer | React Three Fiber + Three.js | React integration, performant |
| PDF Parsing | PyMuPDF (Python) | Best vector path extraction |
| Image Processing | OpenCV (Python) | Industry standard CV |
| 3D Generation | trimesh (Python) | Mesh manipulation, export |
| Styling | Tailwind CSS | Fast, consistent |
| Validation | Zod | Runtime + TypeScript inference |

## External services

| Service | Purpose | Environment vars |
|---------|---------|-----------------|
| Supabase | Auth, DB, Storage | `SUPABASE_URL`, `SUPABASE_ANON_KEY`, `SUPABASE_SERVICE_ROLE_KEY` |
| Stripe | Payments | `STRIPE_SECRET_KEY`, `STRIPE_WEBHOOK_SECRET`, `STRIPE_PUBLISHABLE_KEY` |
| Inngest | Job queue | `INNGEST_EVENT_KEY`, `INNGEST_SIGNING_KEY` |
| Resend | Email | `RESEND_API_KEY` |
| Sentry | Error tracking | `SENTRY_DSN` |
| PostHog | Analytics | `POSTHOG_KEY` |
| Slack | Alerts | `SLACK_WEBHOOK_URL` |

## Environment setup

Required environment variables:

```bash
# Supabase
NEXT_PUBLIC_SUPABASE_URL="https://xxx.supabase.co"
NEXT_PUBLIC_SUPABASE_ANON_KEY="eyJ..."
SUPABASE_SERVICE_ROLE_KEY="eyJ..."

# Stripe
STRIPE_SECRET_KEY="sk_test_..."
STRIPE_WEBHOOK_SECRET="whsec_..."
NEXT_PUBLIC_STRIPE_PUBLISHABLE_KEY="pk_test_..."

# Inngest
INNGEST_EVENT_KEY="..."
INNGEST_SIGNING_KEY="..."

# Resend
RESEND_API_KEY="re_..."

# Python processor
PROCESSOR_URL="http://localhost:8000"

# Observability (optional in dev)
SENTRY_DSN="https://..."
NEXT_PUBLIC_POSTHOG_KEY="phc_..."
SLACK_WEBHOOK_URL="https://hooks.slack.com/..."
```

## Key constraints

1. **Performance:** 3D preview must appear within 30 seconds of upload completion
2. **File size:** Max 20MB uploads (covers most floor plans)
3. **Scale accuracy:** Must prompt user for scale if confidence < 70%
4. **Security:** All storage access via signed URLs (10-minute expiry)
5. **Compliance:** Australian Privacy Principles apply (30-day file retention default)
6. **Cost:** Processing must stay under $0.50 per conversion at scale

## What this project does NOT do

- Photorealistic rendering (white-card only)
- Textures, materials, or furniture
- BIM or IFC export (not engineering-grade)
- Multi-storey automatic detection (manual only)
- Door/window cut-outs (MVP: solid walls)
- Structural or building code compliance
- Guaranteed accuracy for all plan styles

## Terminology glossary

| Term | Definition |
|------|------------|
| **Project** | A user's floor plan conversion with settings and outputs |
| **Conversion** | The process of parsing a floor plan and generating 3D |
| **White-card model** | Simple 3D with walls, floor, ceiling - no textures |
| **Vector PDF** | PDF with actual line paths (from CAD export) |
| **Raster PDF** | PDF that's essentially an image (scanned) |
| **Scale confidence** | System's certainty about detected scale (High/Medium/Low) |
| **Wall graph** | Internal representation of detected walls |
| **Extrusion** | Process of lifting 2D shapes into 3D |
| **GLB** | Binary glTF format (primary export) |
| **OBJ** | Wavefront OBJ format (secondary export) |
