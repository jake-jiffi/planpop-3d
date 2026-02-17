# PlanPop 3D

**Convert 2D floor plans into interactive 3D white-card models.**

Upload a PDF or image of an architectural floor plan. The system uses Google Gemini AI to understand the plan semantically, extracts walls/doors/windows by color detection, then generates a 3D model you can orbit and walk through in the browser. Export as GLB or OBJ.

> **Status:** Working proof of concept. The core pipeline (upload -> Gemini semantic analysis -> wall extraction -> 3D mesh -> browser viewer) is functional. See [Current State](#current-state) and [Known Limitations](#known-limitations) for details.

---

## Table of Contents

- [How It Works](#how-it-works)
- [Architecture](#architecture)
- [The Processing Pipeline (Detail)](#the-processing-pipeline-detail)
- [Tech Stack](#tech-stack)
- [Project Structure](#project-structure)
- [Getting Started](#getting-started)
- [Available Scripts](#available-scripts)
- [Configuration](#configuration)
- [Current State](#current-state)
- [Known Limitations](#known-limitations)
- [Key Decisions & Assumptions](#key-decisions--assumptions)
- [Extending the System](#extending-the-system)
- [Claude Code Setup](#claude-code-setup)
- [Documentation Index](#documentation-index)
- [License](#license)

---

## How It Works

```
User uploads floor plan (PDF/PNG/JPG)
         |
         v
  Python FastAPI service
         |
    +-----------+
    | Gemini AI |  <-- Generates a color-coded semantic image
    +-----------+     (walls=red, doors=blue, windows=cyan, etc.)
         |
         v
  Color-based extraction
    - Red pixels -> wall segments
    - Blue pixels -> doors
    - Cyan pixels -> windows
    - Also extracts scale from dimension labels
         |
         v
  3D mesh generation (trimesh)
    - Walls extruded to height (default 2400mm)
    - Floor + ceiling planes
    - Export as GLB (binary glTF) + OBJ/MTL
         |
         v
  Three.js viewer in browser
    - Orbit mode (default)
    - Walk-through mode
    - Layer visibility toggles
    - Floor plan overlay
    - Download GLB/OBJ
```

---

## Architecture

```
+----------------------------------------------------------+
|                    Next.js 14 (App Router)                |
|                                                          |
|  Frontend:                  API Routes:                  |
|  - Landing page             - POST /api/upload           |
|  - Upload dropzone          - POST /api/convert          |
|  - 3D Viewer (R3F)          - POST /api/export           |
|  - Project dashboard         - GET /api/project/[id]      |
|                              - POST /api/projects         |
+----------------------------------------------------------+
              |                           |
              v                           v
   +-------------------+      +------------------------+
   | Local File Storage |      | Python FastAPI Service |
   | (.local-storage/)  |      | (port 8000)            |
   | - uploads/         |      |                        |
   | - models/          |      | POST /parse            |
   | - metadata.json    |      | POST /generate         |
   |                    |      | POST /generate/contours|
   +-------------------+      | POST /semantic         |
                               | GET  /health           |
                               +------------------------+
                                         |
                                         v
                                 +---------------+
                                 | Google Gemini  |
                                 | (AI analysis)  |
                                 +---------------+
```

**Production architecture** (designed but not yet wired):
- Supabase for auth, Postgres DB, and file storage (signed URLs)
- Inngest for background job queue with retries
- Stripe for payments
- Resend for transactional email

---

## The Processing Pipeline (Detail)

This is the core of the system. Understanding this pipeline is essential for any developer picking this up.

### Stage 1: Input Handling

**File:** `services/processor/app/routers/parse.py`

Accepts PDF or image files (PNG, JPEG, WebP). Max 20MB.

- **Vector PDFs** (from CAD): Extracts line paths directly via PyMuPDF
- **Raster PDFs** (scanned): Converted to image, processed via OpenCV
- **Images**: Processed directly via the semantic pipeline

### Stage 2: Gemini Semantic Analysis (The Key Innovation)

**Files:**
- `services/processor/app/services/pipeline.py` - Orchestration
- `services/processor/app/services/gemini_preprocessor.py` - Gemini integration

This is where the magic happens. Instead of pure computer vision (which struggles with diverse floor plan styles), we use Google Gemini to:

1. **Generate a color-coded semantic image** - Gemini receives the original floor plan and returns a new image with architectural elements color-coded:

   | Element | Color | RGB |
   |---------|-------|-----|
   | Walls | Red | (255, 0, 0) |
   | Windows | Red | (255, 0, 0) — filled solid to create continuous envelope |
   | Doors | Blue | (0, 0, 255) |
   | Scale bar | Magenta | (255, 0, 255) |
   | Text | Green | (0, 255, 0) |
   | Stairs | Yellow | (255, 255, 0) |

2. **Analyze the floor plan** (separate JSON response) - Detects rooms, dimensions, scale from labeled measurements.

**Why this approach?** Gemini provides *semantic understanding* ("this is a wall") that pure CV can't match across diverse plan styles. The color-coded image then makes extraction trivial via color detection.

**Requirement:** Gemini AI processing is mandatory. The system will NOT generate 3D if Gemini fails — no fallback to pure CV. This is intentional (see `pipeline.py` lines 176-179).

### Stage 3: Wall Extraction from Color

**File:** `services/processor/app/services/gemini_preprocessor.py` (functions `extract_walls_from_semantic_image`, `extract_wall_contours_from_semantic_image`)

Extracts geometry by detecting colored pixels:
1. Create a binary mask for the target color (e.g., red for walls)
2. Find connected components (`scipy.ndimage.label`)
3. Extract contours (`cv2.findContours`)
4. Approximate contours with `cv2.approxPolyDP`
5. Filter by area/length
6. Convert pixel coordinates to wall segments

Two extraction modes:
- **Centerline-based:** Extracts wall segment lines (x1,y1 -> x2,y2 + thickness)
- **Contour-based:** Extracts full wall footprint polygons for direct extrusion (more accurate for complex shapes)

### Stage 4: Scale Detection

**File:** `services/processor/app/services/scale_detector.py`

Scale is detected in priority order:
1. **Gemini detection** (primary) — reads dimension labels like "3.5m x 4.2m" from the plan
2. **Traditional CV detection** (fallback) — analyzes line lengths and spacing patterns

The scale value is expressed as `mm per pixel`. A confidence level (HIGH/MEDIUM/LOW) is returned.

### Stage 5: 3D Mesh Generation

**File:** `services/processor/app/services/mesh_generator.py`

Takes wall segments + scale + configuration and generates 3D geometry:

1. Each wall segment becomes a box primitive (length x thickness x height)
2. Coordinates are scaled: `pixel_coords * scale_value / 1000 = metres`
3. Floor plane generated from convex hull of all wall corners
4. Optional ceiling plane at wall height
5. Each element is a separate named layer (wall_0, wall_1, floor, ceiling)

**Output:** Base64-encoded GLB + plaintext OBJ/MTL

**Alternative:** Contour-based generation (`generate_mesh_from_contours`) extrudes wall footprint polygons directly for more accurate geometry.

### Stage 6: Frontend Viewer

**Files:** `apps/web/components/viewer/`

React Three Fiber (Three.js) viewer with:
- **Orbit mode** — click-and-drag rotation around the model
- **Walk mode** — WASD/arrow key first-person navigation with pointer lock
- **Layer panel** — toggle individual walls, floor, ceiling
- **Floor plan overlay** — original 2D plan rendered as a textured plane at floor level
- **Download** — GLB and OBJ export buttons

---

## Tech Stack

| Layer | Technology | Purpose |
|-------|-----------|---------|
| Frontend | Next.js 14 (App Router) | SSR, API routes, React |
| 3D Viewer | React Three Fiber + drei | Three.js React integration |
| Styling | Tailwind CSS 4.0 | Utility-first CSS |
| UI Components | Custom (Button, Card, Input, etc.) | In `components/ui/` |
| Validation | Zod | Runtime type validation |
| Backend API | Next.js API Routes | REST endpoints |
| Floor Plan AI | Google Gemini (`google-genai`) | Semantic image generation + analysis |
| Image Processing | OpenCV (`opencv-python-headless`) | Contour detection, morphology |
| PDF Parsing | PyMuPDF | Vector path extraction from PDFs |
| 3D Generation | trimesh + NumPy + SciPy | Mesh creation and export |
| Geometry | Shapely | Polygon operations |
| Python Framework | FastAPI + Uvicorn | REST API for processor |
| Monorepo | pnpm workspaces + Turborepo | Build orchestration |
| TypeScript | Strict mode | Type safety |

### Production services (designed, not yet wired)

| Service | Purpose |
|---------|---------|
| Supabase | Auth + Postgres DB + File Storage |
| Drizzle ORM | Type-safe database queries |
| Inngest | Background job queue |
| Stripe | Payment processing |
| Resend | Transactional email |

---

## Project Structure

```
planpop-3d/
├── apps/web/                          # Next.js application
│   ├── app/
│   │   ├── page.tsx                   # Landing page
│   │   ├── upload/page.tsx            # Upload flow
│   │   ├── project/[id]/page.tsx      # Project viewer page
│   │   ├── dashboard/page.tsx         # Project list
│   │   └── api/
│   │       ├── upload/route.ts        # File upload endpoint
│   │       ├── convert/route.ts       # Trigger conversion (calls Python)
│   │       ├── export/route.ts        # Download endpoint
│   │       ├── project/[id]/route.ts  # Project CRUD
│   │       └── projects/route.ts      # List projects
│   ├── components/
│   │   ├── viewer/                    # 3D viewer components
│   │   │   ├── Scene.tsx              # Canvas + lights + controls
│   │   │   ├── Model.tsx              # GLB model loader
│   │   │   ├── Controls.tsx           # Orbit/walk mode controls
│   │   │   ├── FloorPlanOverlay.tsx   # 2D plan overlay on floor
│   │   │   ├── LayerPanel.tsx         # Layer visibility toggles
│   │   │   └── useLayerVisibility.ts  # Layer state hook
│   │   ├── upload/
│   │   │   ├── Dropzone.tsx           # File upload drag-and-drop
│   │   │   └── ProcessingOverlay.tsx  # Processing status display
│   │   ├── ui/                        # Reusable UI primitives
│   │   └── layout/
│   │       └── header.tsx
│   └── lib/
│       ├── services/
│       │   ├── processor.ts           # Python service API client
│       │   └── local-storage.ts       # Local file storage (MVP)
│       ├── validation/upload.ts       # Zod schemas for uploads
│       └── utils.ts                   # cn() and utilities
│
├── services/processor/                # Python floor plan processor
│   ├── app/
│   │   ├── main.py                    # FastAPI app entry point
│   │   ├── routers/
│   │   │   ├── health.py              # GET /health
│   │   │   ├── parse.py               # POST /parse (wall detection)
│   │   │   ├── generate.py            # POST /generate (3D mesh)
│   │   │   └── semantic.py            # POST /semantic (Gemini pipeline)
│   │   ├── services/
│   │   │   ├── pipeline.py            # Main orchestration pipeline
│   │   │   ├── gemini_preprocessor.py # Gemini AI integration
│   │   │   ├── mesh_generator.py      # 3D mesh generation (trimesh)
│   │   │   ├── wall_detector.py       # Wall detection from lines
│   │   │   ├── wall_extraction.py     # Wall extraction utilities
│   │   │   ├── semantic_wall_extractor.py  # Extract from semantic image
│   │   │   ├── scale_detector.py      # Scale detection
│   │   │   ├── pdf_parser.py          # PDF vector path extraction
│   │   │   ├── image_parser.py        # Image/raster processing
│   │   │   ├── skeleton_graph.py      # Skeleton-based wall detection
│   │   │   ├── semantic_colors.py     # Color palette definitions
│   │   │   └── ml_wall_segmenter.py   # ML wall segmentation
│   │   └── models/
│   │       ├── schemas.py             # Core Pydantic models
│   │       ├── semantic_schemas.py    # Semantic analysis models
│   │       └── extraction_schemas.py  # Extraction models
│   ├── tests/
│   └── requirements.txt
│
├── packages/shared/                   # Shared TypeScript types + constants
│   ├── types/index.ts
│   └── constants/index.ts
│
├── drizzle/                           # Database schema (Supabase/Postgres)
│   ├── schema.ts                      # Drizzle table definitions
│   └── drizzle.config.ts
│
├── inngest/functions/                 # Background jobs (stubbed)
│   └── convert-floorplan.ts
│
├── docs/                              # Documentation
├── .claude/                           # Claude Code AI agent config
├── .env.example                       # Environment variable template
├── docker-compose.yml                 # Docker setup for processor
├── package.json                       # Root monorepo config
├── turbo.json                         # Turborepo config
└── pnpm-workspace.yaml
```

---

## Getting Started

### Prerequisites

- **Node.js 20+**
- **Python 3.12+**
- **pnpm 10+** (`npm install -g pnpm`)
- **Google Gemini API key** (get one at [Google AI Studio](https://aistudio.google.com/apikey))

### Setup

```bash
# 1. Clone and install JS dependencies
git clone <repo-url>
cd planpop-3d
pnpm install

# 2. Set up local storage directories
pnpm provision

# 3. Set up Python environment
cd services/processor
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
cd ../..

# 4. Configure environment
cp .env.example .env.local
# Edit .env.local and add your GEMINI_API_KEY

# 5. Create processor .env file
echo "GEMINI_API_KEY=your_key_here" > services/processor/.env

# 6. Start all services
pnpm dev:all
```

This starts:
- **Next.js** on http://localhost:3000
- **Python processor** on http://localhost:8000

### Quick test

1. Open http://localhost:3000
2. Click "Upload Plan"
3. Drop a floor plan image or PDF
4. Wait for Gemini processing (15-60 seconds)
5. Explore the 3D model in the viewer

---

## Available Scripts

| Command | Description |
|---------|-------------|
| `pnpm dev:all` | Start Next.js + Python processor concurrently |
| `pnpm dev:web` | Start Next.js only |
| `pnpm dev:processor` | Start Python processor only (requires venv) |
| `pnpm build` | Production build |
| `pnpm test` | Run all tests |
| `pnpm provision` | Set up local development directories |
| `pnpm verify` | Run system health checks |
| `pnpm db:migrate` | Push Drizzle schema to database |
| `pnpm db:generate` | Generate Drizzle migrations |

---

## Configuration

### Environment Variables

Copy `.env.example` to `.env.local`:

```bash
# Required for local dev
PROCESSOR_URL=http://localhost:8000

# Required for the Python processor (in services/processor/.env)
GEMINI_API_KEY=your_google_ai_api_key

# Production only (not needed for local dev)
NEXT_PUBLIC_SUPABASE_URL=
NEXT_PUBLIC_SUPABASE_ANON_KEY=
SUPABASE_SERVICE_ROLE_KEY=
STRIPE_SECRET_KEY=
STRIPE_WEBHOOK_SECRET=
NEXT_PUBLIC_STRIPE_PUBLISHABLE_KEY=
INNGEST_EVENT_KEY=
INNGEST_SIGNING_KEY=
RESEND_API_KEY=
```

### Default Model Parameters

| Parameter | Default | Range | Notes |
|-----------|---------|-------|-------|
| Wall height | 2400mm | 1000-10000mm | Australian residential standard |
| Wall thickness | 110mm | 50-500mm | Standard interior wall |
| Include ceiling | false | true/false | Caps walls at height |
| Max file size | 20MB | - | Covers most floor plans |
| Scale unit | mm | mm, m | Internal unit is always mm |

---

## Current State

### What works
- Upload floor plans (PDF, PNG, JPG, WebP)
- Gemini AI semantic analysis generates color-coded image
- Wall extraction from color-coded image
- Scale detection from dimension labels on plans
- 3D mesh generation (GLB + OBJ export)
- Interactive 3D viewer with orbit and walk modes
- Layer visibility toggles
- Floor plan overlay in 3D view
- Local file storage for development
- Project create/list/view flow

### What's stubbed or incomplete
- **Auth** — Uses hardcoded `demo-user` ID. Supabase Auth designed but not wired.
- **Database** — Drizzle schema exists but uses local JSON files in dev.
- **Payments** — Stripe integration designed, webhook route exists, not connected.
- **Background jobs** — Inngest function stubbed, conversion runs synchronously.
- **Email** — Resend integration planned, not implemented.
- **Door/window extraction** — Detected by Gemini but not yet rendered in 3D.
- **Multi-storey** — Single floor only.

---

## Known Limitations

1. **White-card models only** — No textures, materials, or furniture. Just walls, floor, ceiling.
2. **Gemini dependency** — Processing requires a working Gemini API key and network access. No offline fallback.
3. **Plan quality matters** — Clean, high-contrast plans work best. Hand-drawn sketches may produce poor results.
4. **Scale accuracy varies** — Gemini reads dimension labels when present. Plans without labels default to 1:100.
5. **Wall geometry** — Box primitives per wall segment. Corners may have small gaps. Contour-based mode handles complex shapes better.
6. **Single floor only** — No multi-storey support.
7. **Processing time** — 15-60 seconds per plan (Gemini API latency dominates).
8. **No undo/edit** — Users can't manually adjust detected walls.

---

## Key Decisions & Assumptions

Full details in [docs/ASSUMPTIONS.md](docs/ASSUMPTIONS.md).

| Decision | Rationale |
|----------|-----------|
| Gemini AI for semantic analysis | Pure CV fails on diverse plan styles. Gemini understands context. |
| Color-coded intermediate image | Makes extraction trivial — detect red pixels for walls. |
| No CV fallback | User requirement: don't render 3D without AI analysis. |
| Local file storage for MVP | Runs without Supabase credentials in dev. |
| Synchronous conversion | Simpler than Inngest queue for local dev. |
| Wall height 2400mm default | Australian residential standard (primary market). |
| Box primitives for walls | Simple geometry, reliable normals, works with Three.js. |
| FastAPI microservice | PyMuPDF, OpenCV, trimesh are Python-native. |
| pnpm + Turborepo monorepo | Clean separation, fast cached builds. |

---

## Extending the System

### Adding new element types to 3D

1. Add color constant to `services/processor/app/services/semantic_colors.py`
2. Update Gemini prompt in `gemini_preprocessor.py` to color-code the new element
3. Add extraction function in `gemini_preprocessor.py` (`extract_elements_by_color`)
4. Add 3D generation in `mesh_generator.py`
5. Update the viewer `Model.tsx` to render the new geometry

### Wiring up production services

1. **Auth:** Replace `DEMO_USER_ID` in API routes with Supabase `getUser()`. Schema in `drizzle/schema.ts` is ready.
2. **Storage:** Replace `local-storage.ts` with Supabase Storage client. Sign URLs with 10-min expiry.
3. **Jobs:** Move conversion from synchronous API call to Inngest event (`inngest/functions/convert-floorplan.ts` is stubbed).
4. **Payments:** Complete Stripe checkout flow. Webhook route exists at `/api/webhook/stripe/route.ts`.

### Improving wall detection

- Adjust color tolerance in `extract_walls_from_semantic_image` (currently 20)
- Tune `min_area` in `extract_wall_contours_from_semantic_image` (currently 500)
- Add morphological operations for noisy plans
- Consider contour-based generation (`/generate/contours` endpoint) for complex shapes

---

## Claude Code Setup

This repo includes a comprehensive `.claude/` configuration for AI-assisted development:

- **`.claude/CLAUDE.md`** — Main instructions, architecture overview, working modes
- **`.claude/agents/`** — 27 specialized agent definitions (architect, security, QA, etc.)
- **`.claude/rules/`** — Code style, security, testing, brand guidelines
- **`.claude/workflows/`** — Multi-agent workflow definitions
- **`.claude/runbooks/`** — Incident response playbooks
- **`.claude/templates/`** — PR, commit, ADR templates
- **`.claude/examples/`** — Code pattern examples

**Two modes:**
- **Default:** Claude works directly as a senior dev. Fast, low overhead.
- **Full-team mode:** Say "full review" to activate all 27 agents for thorough audits.

See [docs/streamline-prompt-archive.md](docs/streamline-prompt-archive.md) for the rationale behind this setup.

---

## Documentation Index

| Document | Contents |
|----------|----------|
| [docs/ASSUMPTIONS.md](docs/ASSUMPTIONS.md) | Architecture decisions with rationale |
| [docs/extrude-pipeline-reference.md](docs/extrude-pipeline-reference.md) | Earlier Blender-based pipeline (reference) |
| [docs/SECURITY.md](docs/SECURITY.md) | Security architecture and guidelines |
| [docs/RUNBOOK.md](docs/RUNBOOK.md) | Operational runbook |
| [docs/testing-guide.md](docs/testing-guide.md) | Test strategy and patterns |
| [docs/security-guide.md](docs/security-guide.md) | Security implementation details |
| [docs/brand-guidelines.md](docs/brand-guidelines.md) | Visual identity and design tokens |
| [docs/personas.md](docs/personas.md) | User personas (Dave the Builder, etc.) |
| [docs/foundation-prompt-archive.md](docs/foundation-prompt-archive.md) | Original Claude Code bootstrap prompt |
| [docs/streamline-prompt-archive.md](docs/streamline-prompt-archive.md) | Config optimization prompt + rationale |
| [docs/project-init-archive.md](docs/project-init-archive.md) | Project initialization prompt |

---

## License

This project is provided as-is for reference and development purposes.
