# PROJECT INIT PROMPT - PlanPop 3D

> **Purpose**: This is the autonomous build prompt for PlanPop 3D. Run this prompt and walk away. Claude will build the complete system without asking questions.
>
> **CRITICAL**: This prompt is designed for fully autonomous execution. Claude will NOT ask questions. If something is unclear, Claude will choose a sensible default and record it in ASSUMPTIONS.md.

---

## NON-NEGOTIABLE EXECUTION RULES

```
1. Do NOT ask the user questions. EVER.
2. If something is unclear, choose a sensible default and record it in ASSUMPTIONS.md.
3. Produce a working end-to-end system playable locally in ONE command.
4. Prefer reliability and clarity over cleverness.
5. TypeScript everywhere (unless explicitly specified otherwise).
6. Every major decision must be reflected in docs (README, RUNBOOK, SECURITY, ASSUMPTIONS).
7. Tool minimisation: Do NOT add extra infrastructure beyond the specified stack.
8. If you encounter an error, fix it and continue. Do NOT stop to ask for help.
9. Run tests and verification after each meaningful change. Fix failures before moving on.
10. You have FULL permission to make any edits, changes, terminal calls, or decisions needed.
```

---

## PRODUCT SPECIFICATION

### 1. Product Identity

**Name**: PlanPop 3D

**One-line Promise**: Upload a 2D floor plan and get a clean, accurate 3D white-card model you can walk through and download.

**Primary User**: Home builders, renovators, interior designers, and small building companies who only have 2D plans.

**Buyer vs User**:
- Buyer: Builder, designer, or small business owner
- User: Draftsperson, designer, project manager, or homeowner doing planning

**Purchase Moment**: When they need a 3D model TODAY to present, quote, visualise, or upload into another 3D/visualisation tool.

**Job to be Done**: Turn a 2D plan into a usable 3D space fast, without learning 3D modelling.

**Emotional Hook**: Relief and confidence. "I can finally see it, and I can send it on."

---

### 2. MVP Scope

#### MUST HAVE (First Playable)

1. **Upload System**
   - Drag-and-drop PDF or image floor plan
   - Support: PDF (vector or scanned), PNG, JPG, WEBP
   - Max file size: 20MB
   - Auto-detect file type and route to appropriate parser

2. **Floor Plan Parsing Pipeline**
   - Vector PDF path: Extract actual vector paths using PyMuPDF
   - Raster/scanned path: OpenCV edge detection + Hough line detection
   - Auto-detect if PDF is vector vs scanned (check vector element count)
   - Wall detection with parallel line pair analysis
   - Wall thickness inference from line distances

3. **Scale Capture**
   - Option A: User enters one known measurement ("This wall is X mm/metres")
   - Option B: User enters plan scale ("1:100" + paper size if needed)
   - Option C: Auto-detect scale bar via OCR if present (fallback to manual)
   - Scale confidence scoring: High/Medium/Low

4. **3D Model Generation**
   - Extrude detected walls to specified height
   - Generate floor and ceiling meshes
   - Default wall height: 2.4m (configurable: 2.4m, 2.7m, 3.0m)
   - Default wall thickness: 110mm (configurable: 90mm, 110mm, 140mm)
   - Include ceiling toggle: on/off

5. **Browser 3D Viewer**
   - Three.js with React Three Fiber
   - Orbit mode: rotate, zoom, pan (OrbitControls)
   - Walk mode: first-person WASD + mouse look (PointerLockControls)
   - Basic collision detection with walls
   - Human-for-scale reference figure (1.8m)
   - Mobile touch support

6. **Export Downloads**
   - GLB (primary - single file glTF binary)
   - OBJ + MTL (secondary - widely compatible)
   - readme.txt with scale info, assumptions, model limits

7. **Basic Edit Tools**
   - Rotate: 90° increments
   - Flip: horizontal/vertical
   - Set floor height
   - Set wall height (preset buttons)

8. **Project Page**
   - Preview viewer
   - Download links
   - Re-run conversion with updated scale
   - Model summary (detected area, wall height, scale confidence)

#### NICE TO HAVE (Post-MVP - Do NOT implement now)

- Door and window detection with correct openings
- Room detection and auto-labelling
- Multi-storey support
- PDF vector extraction with higher accuracy
- Export to FBX, DAE, USDZ
- Collaborator links and comments
- Material zones
- History and versioning

#### EXPLICITLY OUT OF SCOPE

- Photorealistic rendering, textures, lighting, furniture staging
- Engineering-grade BIM outputs or IFC workflows
- Guaranteed accuracy for every plan style
- Automated elevation reconstruction
- Any regulated advice (structural, safety, building code)

---

### 3. Inputs and Outputs

#### Inputs the User Provides

| Input | Format | Required |
|-------|--------|----------|
| Floor plan file | PDF, PNG, JPG, WEBP | Yes |
| Scale reference | "This wall is X mm" OR "1:100" | Yes (if not auto-detected) |
| Wall height preset | 2.4m, 2.7m, 3.0m | No (default: 2.4m) |
| Wall thickness preset | 90mm, 110mm, 140mm | No (default: 110mm) |
| Include ceiling | on/off | No (default: on) |

#### Outputs Delivered

| Output | Format | Description |
|--------|--------|-------------|
| 3D Preview | Web viewer | Interactive Three.js viewer |
| Model file | .glb | Primary export (glTF binary) |
| Model file | .obj + .mtl | Secondary export |
| Info file | readme.txt | Scale, assumptions, limits |
| Summary | JSON/UI | Area estimate, wall height, confidence |

---

### 4. User Journeys

#### First-Time Flow

1. Landing page shows upload demo, before/after, clear limits
2. User uploads plan
3. System runs quick "first pass":
   - Detects plan type (vector PDF vs scanned)
   - Generates rough 3D preview fast
4. User confirms scale (or accepts detected scale)
5. User sees improved preview
6. User pays to export (or uses credits)
7. User downloads files and gets project link

#### Failure Flow

**If upload fails**:
- Clear error: file too large, unsupported format, corrupted PDF
- Suggested fix: "Try exporting as PNG" or "Upload page 1 only"

**If conversion fails**:
- User sees: "We couldn't read this plan style"
- Offer: Re-run with "scanned mode", Manual scale input, "Send to support"

**If output looks wrong**:
- Guided checklist: rotate, flip, adjust scale, choose wall thickness
- Re-run conversion button

---

### 5. Monetisation

**Model**: Credit packs + pay-per-export fallback

- Free preview (no download)
- Pay to download files
- Credit packs: 10, 25, 100 conversions at discount
- Optional monthly subscription with included conversions

**Refund Policy**: "Preview-first guarantee" - If preview is clearly wrong and user still paid, refund within 7 days. Default remedy: conversion credit back.

---

### 6. Success Metrics

| Metric | Target |
|--------|--------|
| Activation | % of uploads reaching usable 3D preview (user spends 30+ sec in viewer) |
| Conversion | % of activated users who pay to export |
| Time-to-value | Median time from upload to first 3D preview: < 2 minutes |
| Refund rate | Early: < 5%, Mature: < 2% |
| Credit pack attach | 15%+ |
| 30-day repeat | 20%+ for small business accounts |

---

## TECHNICAL SPECIFICATION

### Core Stack (MUST USE)

```yaml
App + Runtime:
  - Next.js 14+ (TypeScript, App Router)
  - Zod for input validation
  - React Three Fiber + Three.js for 3D

Auth + DB + Storage:
  - Auth: Supabase Auth (email/password)
  - Database: Supabase Postgres
  - ORM: Drizzle with Drizzle Kit
  - Storage: Supabase Storage with signed URLs

Background Jobs:
  - Inngest for job queue, retries, idempotency

Payments:
  - Stripe Checkout + webhooks

Email:
  - Resend

Observability:
  - Sentry (minimal config, stubs OK if keys missing)
  - PostHog (minimal events, stubs OK if keys missing)
  - Slack alerts via Incoming Webhook (failures only)

Floor Plan Processing (Python microservice):
  - PyMuPDF (fitz) for vector PDF extraction
  - OpenCV for image processing
  - NumPy for geometry operations
  - trimesh for 3D mesh generation
  - FastAPI for API endpoints
```

### Technology Research Summary

The following technologies have been researched and validated for this build:

#### PDF Parsing (Vector PDFs)

**Primary: PyMuPDF (fitz)**
- Use `page.get_drawings()` to extract vector paths
- Returns line segments, rectangles, Bezier curves with coordinates
- 42ms processing vs 2.5s for alternatives
- Handles Bezier curves natively

```python
import pymupdf
doc = pymupdf.open('floorplan.pdf')
page = doc[0]
drawings = page.get_drawings()
for path in drawings:
    for item in path['items']:
        if item[0] == "l":  # Line
            start, end = item[1], item[2]
```

**Detection Algorithm** (Vector vs Scanned):
```python
def detect_pdf_type(pdf_path):
    doc = pymupdf.open(pdf_path)
    page = doc[0]
    drawings = page.get_drawings()
    images = page.get_images()
    vector_ratio = len(drawings) / (len(drawings) + len(images) + 1)
    return 'vector' if vector_ratio > 0.9 else 'raster'
```

#### Image Processing (Scanned/Raster)

**Pipeline**:
1. Preprocessing: Grayscale → CLAHE contrast → Gaussian blur
2. Edge detection: Canny (lower=50, upper=150)
3. Morphological cleanup: Close gaps, remove noise
4. Line detection: Probabilistic Hough Transform
5. Wall pair detection: Identify parallel lines with typical thickness

```python
# Hough parameters for floor plans
lines = cv2.HoughLinesP(
    edges,
    rho=1,
    theta=np.pi/180,
    threshold=50,
    minLineLength=30,
    maxLineGap=10
)
```

**Wall Detection**:
- Walls = parallel line pairs with distance 90-140mm at scale
- Group lines by angle (±2°), then by perpendicular distance
- Calculate wall thickness from line separation

#### 3D Mesh Generation

**Primary: trimesh (Python)**
```python
import trimesh

# Extrude 2D wall polygon to 3D
mesh = trimesh.creation.extrude_polygon(
    polygon=wall_polygon,  # shapely Polygon
    height=wall_height
)

# Export as GLB
mesh.export('model.glb')
```

**Wall Extrusion Algorithm**:
1. Build wall graph from detected line pairs
2. Create closed polygons for each wall segment
3. Extrude to wall height
4. Generate floor mesh (room perimeter at y=0)
5. Generate ceiling mesh (room perimeter at y=height)
6. Merge all meshes, fix normals
7. Export to GLB and OBJ

#### Browser 3D Viewer

**Stack: React Three Fiber + Three.js**

```tsx
import { Canvas } from '@react-three/fiber'
import { OrbitControls, PointerLockControls } from '@react-three/drei'

function Viewer({ modelUrl }) {
  return (
    <Canvas>
      <ambientLight intensity={0.6} />
      <directionalLight position={[10, 20, 10]} intensity={0.8} />
      <Model url={modelUrl} />
      <OrbitControls enableDamping dampingFactor={0.05} />
    </Canvas>
  )
}
```

**Controls**:
- Orbit mode: OrbitControls with damping
- Walk mode: PointerLockControls + WASD movement + collision raycasting
- Mobile: Touch support built into OrbitControls

**First-Person Walk Mode**:
```typescript
// Collision detection with raycasting
const raycaster = new THREE.Raycaster()
const moveDirection = new THREE.Vector3()
// Cast ray in movement direction, stop if wall intersection within 0.5m
```

#### Export Formats

**GLB (Primary)**:
- Single binary file with geometry + materials
- Use Three.js GLTFExporter or trimesh.export()
- Validate with Khronos glTF Validator

**OBJ + MTL (Secondary)**:
- Geometry-only export via trimesh
- Generate minimal MTL for white-card material:
```mtl
newmtl default_white
Ka 1.0 1.0 1.0
Kd 1.0 1.0 1.0
Ks 0.5 0.5 0.5
Ns 32
```

#### Scale Detection

**Confidence Scoring**:
```python
confidence = {
    'scale_bar_ocr': 0.40,      # OCR detected scale notation
    'dimension_consistency': 0.25,  # Multiple dimensions agree
    'paper_size_alignment': 0.15,   # Paper size matches scale
    'sanity_checks': 0.20       # Door/room sizes reasonable
}
```

**Sanity Checks**:
- Doors: 750mm - 1200mm wide
- Rooms: 2m - 30m dimensions
- Wall thickness: 90mm - 300mm

---

## ARCHITECTURE

### System Overview

```
┌─────────────────────────────────────────────────────────────┐
│                     NEXT.JS APP                              │
│  ┌─────────────┐  ┌─────────────┐  ┌─────────────────────┐  │
│  │  Landing    │  │  Upload     │  │  Project Dashboard  │  │
│  │  Page       │  │  Flow       │  │  (viewer, exports)  │  │
│  └─────────────┘  └─────────────┘  └─────────────────────┘  │
└─────────────────────────────────────────────────────────────┘
                           │
                           ▼
┌─────────────────────────────────────────────────────────────┐
│                    API ROUTES                                │
│  /api/upload  /api/convert  /api/export  /api/webhook       │
└─────────────────────────────────────────────────────────────┘
                           │
           ┌───────────────┼───────────────┐
           ▼               ▼               ▼
┌─────────────────┐ ┌─────────────┐ ┌─────────────────┐
│  SUPABASE       │ │  INNGEST    │ │  PYTHON         │
│  - Auth         │ │  - Job      │ │  MICROSERVICE   │
│  - Postgres     │ │    Queue    │ │  - PDF parsing  │
│  - Storage      │ │  - Retries  │ │  - CV pipeline  │
│                 │ │             │ │  - 3D gen       │
└─────────────────┘ └─────────────┘ └─────────────────┘
```

### Database Schema

```sql
-- Users (managed by Supabase Auth)

-- Projects
CREATE TABLE projects (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  user_id UUID REFERENCES auth.users(id),
  name TEXT NOT NULL,
  status TEXT DEFAULT 'pending', -- pending, processing, completed, failed

  -- Input settings
  input_file_path TEXT,
  input_file_type TEXT, -- pdf_vector, pdf_scanned, image
  scale_value NUMERIC,
  scale_unit TEXT DEFAULT 'mm',
  scale_confidence TEXT, -- high, medium, low
  wall_height_mm INTEGER DEFAULT 2400,
  wall_thickness_mm INTEGER DEFAULT 110,
  include_ceiling BOOLEAN DEFAULT true,

  -- Output
  detected_area_sqm NUMERIC,
  model_glb_path TEXT,
  model_obj_path TEXT,
  model_mtl_path TEXT,
  readme_path TEXT,

  -- Metadata
  error_message TEXT,
  processing_started_at TIMESTAMPTZ,
  processing_completed_at TIMESTAMPTZ,
  created_at TIMESTAMPTZ DEFAULT now(),
  updated_at TIMESTAMPTZ DEFAULT now()
);

-- Orders (payments)
CREATE TABLE orders (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  user_id UUID REFERENCES auth.users(id),
  project_id UUID REFERENCES projects(id),
  stripe_checkout_id TEXT,
  stripe_payment_intent_id TEXT,
  amount_cents INTEGER,
  currency TEXT DEFAULT 'aud',
  status TEXT DEFAULT 'pending', -- pending, completed, refunded
  idempotency_key TEXT UNIQUE,
  created_at TIMESTAMPTZ DEFAULT now()
);

-- Credits
CREATE TABLE user_credits (
  user_id UUID PRIMARY KEY REFERENCES auth.users(id),
  balance INTEGER DEFAULT 0,
  updated_at TIMESTAMPTZ DEFAULT now()
);

-- Credit transactions
CREATE TABLE credit_transactions (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  user_id UUID REFERENCES auth.users(id),
  amount INTEGER, -- positive for add, negative for use
  reason TEXT,
  order_id UUID REFERENCES orders(id),
  project_id UUID REFERENCES projects(id),
  created_at TIMESTAMPTZ DEFAULT now()
);
```

### Job Queue (Inngest)

```typescript
// functions/convert-floorplan.ts
export const convertFloorplan = inngest.createFunction(
  {
    id: 'convert-floorplan',
    retries: 3,
    onFailure: async ({ error, event }) => {
      // Update project status to failed
      // Send Slack alert
    }
  },
  { event: 'floorplan/convert.requested' },
  async ({ event, step }) => {
    const { projectId } = event.data

    // Step 1: Download input file
    const inputPath = await step.run('download-input', async () => {
      // Download from Supabase Storage
    })

    // Step 2: Detect file type and parse
    const parseResult = await step.run('parse-floorplan', async () => {
      // Call Python microservice
    })

    // Step 3: Generate 3D model
    const modelResult = await step.run('generate-3d', async () => {
      // Call Python microservice
    })

    // Step 4: Upload outputs
    await step.run('upload-outputs', async () => {
      // Upload GLB, OBJ, MTL to Supabase Storage
    })

    // Step 5: Update project status
    await step.run('update-project', async () => {
      // Mark as completed
    })
  }
)
```

---

## FILE STRUCTURE

```
planpop-3d/
├── .claude/
│   ├── CLAUDE.md
│   ├── rules/
│   │   ├── project-overview.md
│   │   ├── code-style.md
│   │   ├── testing.md
│   │   ├── security.md
│   │   ├── stack.md
│   │   ├── autonomy.md
│   │   └── beads.md
│   └── agents/
│       ├── architect.md
│       ├── implementer.md
│       ├── reviewer.md
│       ├── security.md
│       ├── qa.md
│       └── docs.md
├── .cursor/
│   └── rules/
│       └── project.mdc
├── .beads/
│   └── config.toml
├── apps/
│   └── web/                    # Next.js app
│       ├── app/
│       │   ├── layout.tsx
│       │   ├── page.tsx        # Landing page
│       │   ├── upload/
│       │   │   └── page.tsx
│       │   ├── project/
│       │   │   └── [id]/
│       │   │       └── page.tsx
│       │   ├── dashboard/
│       │   │   └── page.tsx
│       │   └── api/
│       │       ├── upload/
│       │       │   └── route.ts
│       │       ├── convert/
│       │       │   └── route.ts
│       │       ├── export/
│       │       │   └── route.ts
│       │       └── webhook/
│       │           └── stripe/
│       │               └── route.ts
│       ├── components/
│       │   ├── viewer/
│       │   │   ├── Scene.tsx
│       │   │   ├── Controls.tsx
│       │   │   └── Model.tsx
│       │   ├── upload/
│       │   │   └── Dropzone.tsx
│       │   └── ui/
│       │       └── ...
│       ├── lib/
│       │   ├── supabase/
│       │   │   ├── client.ts
│       │   │   └── server.ts
│       │   ├── stripe/
│       │   │   └── client.ts
│       │   └── inngest/
│       │       └── client.ts
│       └── package.json
├── services/
│   └── processor/              # Python microservice
│       ├── app/
│       │   ├── main.py         # FastAPI app
│       │   ├── routers/
│       │   │   ├── parse.py
│       │   │   └── generate.py
│       │   ├── services/
│       │   │   ├── pdf_parser.py
│       │   │   ├── image_parser.py
│       │   │   ├── wall_detector.py
│       │   │   ├── scale_detector.py
│       │   │   └── mesh_generator.py
│       │   └── models/
│       │       └── schemas.py
│       ├── requirements.txt
│       └── Dockerfile
├── packages/
│   └── shared/
│       ├── types/
│       │   └── index.ts
│       └── constants/
│           └── index.ts
├── inngest/
│   └── functions/
│       └── convert-floorplan.ts
├── drizzle/
│   ├── schema.ts
│   └── migrations/
├── scripts/
│   ├── provision.ts
│   └── verify.ts
├── docs/
│   ├── README.md
│   ├── RUNBOOK.md
│   ├── SECURITY.md
│   └── ASSUMPTIONS.md
├── .env.example
├── package.json
├── turbo.json
└── docker-compose.yml
```

---

## IMPLEMENTATION PHASES

### Phase 1: Foundation (Do First)

1. **Project Setup**
   - Initialize monorepo with Turborepo
   - Set up Next.js app with TypeScript
   - Configure ESLint, Prettier
   - Set up Drizzle + migrations
   - Create .claude/ methodology files

2. **Infrastructure**
   - Supabase project setup (via CLI/API)
   - Database schema migration
   - Storage buckets configuration
   - Inngest setup

3. **Python Microservice**
   - FastAPI skeleton
   - PDF parsing endpoint
   - Image parsing endpoint
   - 3D generation endpoint
   - Docker containerization

### Phase 2: Core Features

4. **Upload Flow**
   - Dropzone component
   - File validation
   - Upload to Supabase Storage
   - Create project record

5. **Conversion Pipeline**
   - Inngest job definition
   - PDF type detection
   - Vector extraction (PyMuPDF)
   - Image processing (OpenCV)
   - Wall detection algorithm

6. **3D Generation**
   - Wall graph construction
   - Mesh extrusion (trimesh)
   - Floor/ceiling generation
   - GLB + OBJ export

7. **Viewer**
   - React Three Fiber setup
   - Model loading (GLTFLoader)
   - Orbit controls
   - Walk mode (basic)
   - Mobile support

### Phase 3: Complete MVP

8. **Project Dashboard**
   - Project list
   - Project detail page
   - Viewer embed
   - Download buttons
   - Re-run conversion

9. **Payments**
   - Stripe Checkout integration
   - Webhook handling
   - Credit system
   - Download unlock flow

10. **Landing Page**
    - Hero section
    - How it works
    - Pricing
    - Example output

### Phase 4: Polish

11. **Error Handling**
    - Comprehensive error states
    - User-friendly messages
    - Retry mechanisms

12. **Testing**
    - Unit tests for critical paths
    - E2E smoke test
    - Verification scripts

13. **Documentation**
    - README with setup instructions
    - RUNBOOK for operations
    - SECURITY documentation

---

## REQUIRED SCRIPTS

### npm run provision

```typescript
// scripts/provision.ts
// - Apply DB migrations (drizzle-kit push)
// - Create/validate storage buckets
// - Configure auth settings via API
// - Verify Stripe webhook setup
// - Configure Inngest
```

### npm run verify

```typescript
// scripts/verify.ts
// - Typecheck (tsc --noEmit)
// - Lint (eslint)
// - Unit tests (vitest)
// - E2E smoke test
// - Validate env vars exist
// - Check Supabase connection
// - Check Stripe webhook endpoint
// - Check Python service health
```

### npm run dev

```bash
# Start everything needed for local development
# - Supabase local (supabase start)
# - Next.js dev server
# - Python microservice
# - Inngest dev server
# - Stripe webhook forwarding
```

---

## ENVIRONMENT VARIABLES

```env
# .env.example

# Supabase
NEXT_PUBLIC_SUPABASE_URL=
NEXT_PUBLIC_SUPABASE_ANON_KEY=
SUPABASE_SERVICE_ROLE_KEY=

# Stripe
STRIPE_SECRET_KEY=
STRIPE_WEBHOOK_SECRET=
NEXT_PUBLIC_STRIPE_PUBLISHABLE_KEY=

# Inngest
INNGEST_EVENT_KEY=
INNGEST_SIGNING_KEY=

# Resend
RESEND_API_KEY=

# Python service
PROCESSOR_URL=http://localhost:8000

# Observability (optional)
SENTRY_DSN=
NEXT_PUBLIC_POSTHOG_KEY=
SLACK_WEBHOOK_URL=
```

---

## DEFAULTS AND ASSUMPTIONS

When implementing, use these defaults. Record any deviations in ASSUMPTIONS.md:

| Setting | Default | Rationale |
|---------|---------|-----------|
| Wall height | 2400mm | Australian residential standard |
| Wall thickness | 110mm | Standard brick veneer |
| Ceiling | Included | Most users want enclosed space |
| Scale unit | Metric (mm) | Australian market first |
| File retention | 30 days | Balance storage cost/user convenience |
| Max file size | 20MB | Covers most floor plans |
| Export format | GLB primary | Modern, single-file, widely supported |
| Viewer default | Orbit mode | Safer for new users |

---

## PLAY TEST CHECKLIST

After build is complete, verify this flow works:

1. [ ] Load landing page
2. [ ] Click "Upload a plan"
3. [ ] Drag and drop a PNG floor plan
4. [ ] System detects it's an image, processes it
5. [ ] Preview appears in 3D viewer
6. [ ] Enter a scale reference (e.g., "This wall is 5000mm")
7. [ ] Click "Regenerate with scale"
8. [ ] Improved model appears
9. [ ] Switch to walk mode, move around with WASD
10. [ ] Switch back to orbit mode
11. [ ] Click "Download GLB"
12. [ ] File downloads successfully
13. [ ] Open GLB in another viewer (e.g., Windows 3D Viewer) - it works

---

## PRODUCTION READINESS CHECKLIST

Before considering MVP complete:

- [ ] All environment variables documented
- [ ] Error boundaries in React components
- [ ] API rate limiting on expensive endpoints
- [ ] Signed URLs for all storage access
- [ ] Webhook signature verification
- [ ] Job idempotency enforced
- [ ] Basic monitoring (Sentry) configured
- [ ] Backup strategy documented
- [ ] HTTPS enforced
- [ ] CORS properly configured
- [ ] Security headers set
- [ ] README has complete setup instructions
- [ ] RUNBOOK has common failure fixes

---

## EXECUTION NOTES

When executing this prompt:

1. **Work Systematically**: Complete each phase fully before moving to the next
2. **Don't Ask Questions**: If something is unclear, make a reasonable choice and document it
3. **Fix Errors Immediately**: If tests fail, fix them before moving on
4. **Document Everything**: Update ASSUMPTIONS.md with every decision
5. **Test Continuously**: Run verification after each major change
6. **Stay Focused**: Build exactly what's specified, no more

---

## OUTPUT REQUIREMENTS

After completing the build, provide:

1. **Summary of Changes**: List all files created/modified
2. **Configuration Status**: What's ready vs. needs manual setup
3. **Play Test Results**: Results of running through the checklist
4. **Open Issues**: Any unresolved items (as beads)
5. **Next Steps**: What to do to go to production

---

*This prompt builds PlanPop 3D - a 2D floor plan to 3D model converter. Execute autonomously and deliver a working system.*
