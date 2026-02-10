# Assumptions & Decisions

Decisions made during autonomous build. Each entry records what was decided, why, and what to revisit.

## Architecture Decisions

### Local file storage for MVP
**Decision**: Use local filesystem (`.local-storage/`) instead of Supabase Storage for initial build.
**Reason**: Allows the app to run without external service credentials. Production will use Supabase Storage with signed URLs.
**Revisit**: When deploying to production, replace local-storage module with Supabase Storage client.

### Synchronous conversion in API route
**Decision**: The `/api/convert` route calls the Python processor synchronously rather than via Inngest job queue.
**Reason**: Simpler for MVP and local development. Inngest function is stubbed and ready for async migration.
**Revisit**: Move to Inngest for production to handle timeouts, retries, and long-running conversions.

### Demo user for local development
**Decision**: All local development uses hardcoded `demo-user` user ID.
**Reason**: No Supabase Auth in local mode. Simplifies file storage paths.
**Revisit**: Wire up Supabase Auth for production.

### Wall height default 2400mm
**Decision**: Default wall height is 2400mm (Australian residential standard).
**Reason**: Primary market is Australian builders and renovators.
**Revisit**: May need region-specific defaults if expanding internationally.

## Processing Decisions

### Wall detection via parallel line pairs
**Decision**: Detect walls by finding parallel line pairs with perpendicular distance in the 90-140mm range (at scale).
**Reason**: Most wall representations in floor plans are double lines. This approach handles both vector and raster inputs.
**Revisit**: May need more sophisticated detection for complex plans.

### Scale as mm-per-pixel
**Decision**: Internal scale representation is millimeters per pixel (or per PDF unit).
**Reason**: Consistent unit regardless of input format. All internal dimensions in mm.
**Revisit**: Improve auto-detection with OCR for scale bars.

### Mesh generation via box primitives
**Decision**: Each wall segment is a positioned box (length x thickness x height) rather than polygon extrusion.
**Reason**: Simpler geometry, reliable normals, works well with Three.js viewer.
**Revisit**: Polygon extrusion would handle corners better and reduce vertex count.

## Frontend Decisions

### CSS variables for theming
**Decision**: Use CSS custom properties (var(--primary), etc.) rather than Tailwind theme extension.
**Reason**: Works with Tailwind 4.0's @import approach, allows runtime theming if needed.
**Revisit**: No change needed.

### XHR for file upload
**Decision**: Use XMLHttpRequest instead of fetch() for file uploads.
**Reason**: XHR provides upload progress events. Fetch API doesn't support upload progress natively.
**Revisit**: Switch to fetch when Streams API progress is widely supported.

### Orbit mode as default viewer mode
**Decision**: 3D viewer starts in orbit mode, not walk mode.
**Reason**: Safer default for new users. Walk mode requires pointer lock which can be confusing.
**Revisit**: No change needed.

## Infrastructure Decisions

### pnpm + Turborepo monorepo
**Decision**: Monorepo with pnpm workspaces and Turborepo for task orchestration.
**Reason**: Clean separation of web app, shared packages, and Python service. Fast builds with caching.
**Revisit**: No change needed.

### Python microservice (FastAPI)
**Decision**: Separate Python service rather than Python-in-Node (pyodide) or serverless functions.
**Reason**: PyMuPDF, OpenCV, and trimesh are native Python libraries. FastAPI gives clean REST API.
**Revisit**: Consider containerised serverless (Cloud Run, Lambda container) for production scaling.
