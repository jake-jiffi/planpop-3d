# PlanPop 3D

Upload a 2D floor plan, get a clean 3D white-card model you can walk through and download.

## Quick Start

### Prerequisites

- Node.js 20+
- Python 3.12+
- pnpm 10+

### Setup

```bash
# 1. Install dependencies
pnpm install

# 2. Set up local storage directories
pnpm provision

# 3. Install Python dependencies
cd services/processor && pip install -r requirements.txt && cd ../..

# 4. Start all services
pnpm dev:all
```

This starts:
- **Next.js** on http://localhost:3000
- **Python processor** on http://localhost:8000

### One-command dev mode

```bash
pnpm dev:all
```

## How It Works

1. **Upload** - User drops a PDF or image floor plan
2. **Parse** - Python service detects walls using vector extraction (PyMuPDF) or computer vision (OpenCV)
3. **Generate** - Detected walls are extruded into 3D meshes using trimesh
4. **View** - Interactive 3D viewer with orbit and walk-through modes (Three.js)
5. **Download** - Export as GLB or OBJ format

## Architecture

```
┌──────────────────────────────┐
│     Next.js Frontend         │
│  - Landing page              │
│  - Upload flow               │
│  - 3D Viewer (R3F)          │
│  - Project dashboard         │
├──────────────────────────────┤
│     Next.js API Routes       │
│  /api/upload                 │
│  /api/convert                │
│  /api/export                 │
│  /api/project/[id]           │
├──────────────────────────────┤
│     Python Processor         │
│  - PDF parsing (PyMuPDF)     │
│  - Image processing (OpenCV) │
│  - 3D generation (trimesh)   │
└──────────────────────────────┘
```

### Local Development Storage

In development mode (without Supabase), files are stored locally:

```
.local-storage/
├── uploads/
│   └── demo-user/
│       └── {projectId}/
│           ├── metadata.json
│           ├── input.{pdf,png,jpg}
│           ├── model.glb
│           ├── model.obj
│           └── model.mtl
└── models/
```

## Tech Stack

| Layer | Technology |
|-------|-----------|
| Frontend | Next.js 14, React Three Fiber, TypeScript |
| 3D Viewer | Three.js via @react-three/fiber + @react-three/drei |
| Styling | Tailwind CSS 4.0 |
| Backend API | Next.js API Routes |
| Floor Plan Parsing | Python, PyMuPDF, OpenCV |
| 3D Generation | Python, trimesh, NumPy |
| Database (prod) | Supabase Postgres + Drizzle ORM |
| Storage (prod) | Supabase Storage (signed URLs) |
| Auth (prod) | Supabase Auth |
| Payments (prod) | Stripe Checkout |
| Jobs (prod) | Inngest |
| Email (prod) | Resend |

## Project Structure

```
planpop-3d/
├── apps/web/              # Next.js application
│   ├── app/               # App Router pages & API routes
│   ├── components/        # React components (viewer, upload, ui)
│   └── lib/               # Services, utilities, validation
├── services/processor/    # Python floor plan processor
│   ├── app/               # FastAPI application
│   │   ├── routers/       # API endpoints
│   │   ├── services/      # Business logic
│   │   └── models/        # Pydantic schemas
│   └── tests/             # Python tests
├── packages/shared/       # Shared types and constants
├── drizzle/               # Database schema & migrations
├── inngest/               # Background job functions
├── scripts/               # Provision & verify scripts
└── docs/                  # Documentation
```

## Available Scripts

| Command | Description |
|---------|-------------|
| `pnpm dev:all` | Start all services (Next.js + Python processor) |
| `pnpm dev:web` | Start Next.js only |
| `pnpm dev:processor` | Start Python processor only |
| `pnpm build` | Production build |
| `pnpm test` | Run tests |
| `pnpm provision` | Set up local development environment |
| `pnpm verify` | Run system health checks |

## Configuration

### Environment Variables

Copy `.env.example` to `.env.local` and fill in values:

```bash
cp .env.example .env.local
```

For local development, only `PROCESSOR_URL` is needed (defaults to http://localhost:8000).

Production requires Supabase, Stripe, and other service credentials.

### Default Settings

| Setting | Default | Range |
|---------|---------|-------|
| Wall height | 2400mm | 2400, 2700, 3000mm |
| Wall thickness | 110mm | 90, 110, 140mm |
| Ceiling | Included | On/Off |
| Max file size | 20MB | - |
| Scale unit | Metric (mm) | mm, m |

## Supported File Formats

### Input
- **PDF (vector)** - Best quality. CAD-exported PDFs with vector paths.
- **PDF (scanned)** - Scanned plans processed via computer vision.
- **PNG / JPG / WEBP** - Image floor plans.

### Output
- **GLB** - Binary glTF, single file. Primary format.
- **OBJ + MTL** - Wavefront OBJ with material. Wide compatibility.

## Limitations

- White-card models only (no textures, materials, or furniture)
- Single storey per conversion
- Walls only (no doors or windows in MVP)
- Best results with clean, high-contrast plans
- Scale must be provided or confirmed by user
