# Performance Degradation - PlanPop 3D

**Severity:** P3 - System functional but slow, impacts user experience

When PlanPop 3D experiences slow conversions, sluggish viewer, or delayed file downloads.

## Quick diagnosis (< 2 minutes)

```bash
# 1. Check conversion speed
# Should complete in <30 seconds
# Sentry → Performance → floor-plan.convert
# Look at p50, p95, p99 latency

# 2. Check viewer performance
# Sentry → Performance → ViewerComponent
# Look for high time to interactive

# 3. Check storage download speed
# Time downloads manually
time curl -o /tmp/test.glb "https://<SUPABASE_URL>/storage/v1/b/files/o/..."

# 4. Check system load
railway metrics --service api
railway metrics --service processor

# 5. Check network latency
ping <PROCESSOR_URL>
```

## Scenario 1: Slow floor plan conversions

Conversions taking >60 seconds instead of typical 20-30 seconds.

### Diagnosis

```bash
# Check processor logs for slow stages
railway logs --service processor | grep -E "time|duration|took"

# Example output:
# [2025-02-04 14:32:10] Parsing PDF: 2.3s
# [2025-02-04 14:32:15] Geometry detection: 8.1s
# [2025-02-04 14:32:45] Mesh generation: 30.2s  <- This is slow
# [2025-02-04 14:32:48] Exporting GLB: 3.1s

# Check CPU/memory during conversion
railway logs --service processor | grep -E "cpu|memory|rss"

# Check for stuck/failed conversions
SELECT COUNT(*) FROM projects
WHERE status = 'processing'
AND updated_at < NOW() - INTERVAL '2 minutes';
```

### Root causes

1. **Processor CPU throttled**: Instance running at 100% CPU
2. **Complex floor plan**: Many walls/rooms = longer geometry processing
3. **PDF parsing slow**: Large or complex PDFs take longer to parse
4. **Mesh generation inefficient**: Algorithm not optimized for plan size
5. **Python dependencies slow**: trimesh or OpenCV updates slower

### Fix slow conversions

**Option 1: Check processor resources**

```bash
# Check current CPU/memory usage
railway metrics --service processor

# If CPU >80% consistently, scale up
railway scale --service processor --memory 2Gi --cpu 2000m

# If memory >80%, increase RAM
railway variables set PROCESSOR_MEMORY=2Gi
railway redeploy --service processor
```

**Option 2: Optimize geometry detection**

```python
# services/processor/processing/geometry_detector.py
# If geometry detection is slow (>10s), reduce precision

# Before (precise but slow)
edges = cv2.Canny(image, 50, 150)
contours, _ = cv2.findContours(edges, cv2.RETR_TREE, cv2.CHAIN_APPROX_NONE)

# After (faster, reasonable precision)
edges = cv2.Canny(image, 100, 200)  # Threshold higher = fewer edges detected
contours, _ = cv2.findContours(edges, cv2.RETR_TREE, cv2.CHAIN_APPROX_SIMPLE)
```

**Option 3: Optimize mesh generation**

```python
# services/processor/processing/mesh_generator.py
# If mesh generation is slow (>20s), simplify mesh

import trimesh

# Before (high-poly mesh)
mesh = trimesh.creation.extrude_polygon(wall_polygon, height=height)

# After (simplified)
# Only simplify if confidence is high
if confidence > 0.8:
    mesh.simplify_quadratic(target_reduction=0.5)  # Reduce 50% of polygons
```

**Option 4: Implement timeout per file size**

```python
# Auto-fail gracefully if conversion takes too long
import time

TIMEOUT_SECONDS = 120
start = time.time()

# Detect file size
file_size = os.path.getsize(floor_plan_path)
walls = detect_geometry(floor_plan_data)

if time.time() - start > TIMEOUT_SECONDS:
    # File too complex, mark as needs manual review
    return {
        "status": "needs_scale",
        "message": "Floor plan too complex for automatic processing. Please mark scale manually.",
        "confidence": 0.0
    }
```

**Option 5: Cache results for same floor plans**

```typescript
// apps/web/lib/services/conversion-service.ts
// If users upload same file multiple times, cache result

const CONVERSION_CACHE = new Map<string, ConversionResult>();

function getCacheKey(filePath: string): string {
  // Use file hash as cache key
  return crypto.createHash('sha256').update(filePath).digest('hex');
}

async function convertFloorPlan(projectId: string, filePath: string) {
  const cacheKey = getCacheKey(filePath);

  if (CONVERSION_CACHE.has(cacheKey)) {
    console.log('Using cached conversion');
    return CONVERSION_CACHE.get(cacheKey)!;
  }

  // Run conversion
  const result = await inngest.send({...});

  // Cache result
  CONVERSION_CACHE.set(cacheKey, result);

  // Clear cache after 1 hour
  setTimeout(() => CONVERSION_CACHE.delete(cacheKey), 3600000);

  return result;
}
```

### Verification

```bash
# Monitor conversion times
# Sentry → Performance → floor-plan-conversion

# Should see:
# - p50: 15-20 seconds
# - p95: 25-35 seconds
# - p99: 40-60 seconds

# If all metrics increase by >50%, conversion is degraded
```

---

## Scenario 2: 3D Viewer is sluggish / lagging

Viewer takes long time to load ("Generating 3D..." spinne lingers). Rotating/panning is janky/stuttering.

### Diagnosis

```bash
# Check viewer load time
# Sentry → Performance → modelViewer
# Look for "time to interactive"

# Check for large models
SELECT id,
  OCTET_LENGTH(output_glb_path) as glb_size,
  OCTET_LENGTH(output_obj_path) as obj_size
FROM projects
WHERE status = 'completed'
ORDER BY OCTET_LENGTH(output_glb_path) DESC
LIMIT 10;

# Check browser console performance
# Open DevTools → Performance tab → Record → Rotate model → Stop
# Look for scripting time >16ms (below 60fps)

# Check network waterfall
# DevTools → Network tab → Load project
# Model file should download in <5 seconds
```

### Root causes

1. **Large model file** (>100MB GLB): Takes long to download/parse
2. **Browser GPU overloaded**: Too many polygons or bad shader
3. **JavaScript parsing slow**: Large Three.js bundle
4. **Model has redundant geometry**: Too many vertices/faces

### Fix sluggish viewer

**Option 1: Reduce model complexity**

```typescript
// apps/web/components/3d-viewer/model-viewer.tsx
// Implement progressive loading

async function loadModel(glbUrl: string) {
  // Load low-detail version first
  const response = await fetch(glbUrl);
  const arrayBuffer = await response.arrayBuffer();

  // Decompress on web worker (don't block main thread)
  const worker = new Worker('model-loader.worker.ts');
  worker.postMessage({ arrayBuffer });

  return new Promise((resolve) => {
    worker.onmessage = (e) => {
      resolve(e.data.model);
    };
  });
}
```

**Option 2: Implement model simplification in processor**

```python
# services/processor/processing/mesh_generator.py
import trimesh

# Generate simplified version for viewer
mesh_highpoly = create_mesh(walls, height, thickness)
mesh_lowpoly = mesh_highpoly.simplify_quadratic(target_reduction=0.8)

# Export both versions
mesh_highpoly.export('model_hq.glb')  # For download
mesh_lowpoly.export('model_preview.glb')  # For viewer

# Return preview version to viewer
```

**Option 3: Optimize Three.js rendering**

```typescript
// Reduce draw calls, use efficient shaders
const canvas = renderer.getContext();

// Option 1: Reduce shadow complexity
directionalLight.shadow.mapSize.width = 512;  // From 2048
directionalLight.shadow.mapSize.height = 512;

// Option 2: Enable frustum culling
scene.children.forEach(child => {
  child.frustumCulled = true;
});

// Option 3: Reduce texture resolution
// Use JPG instead of PNG for floor texture
// 512x512 instead of 2048x2048

// Option 4: Limit FPS for low-end devices
renderer.setAnimationLoop((time) => {
  if (Date.now() - lastFrameTime < 16) return; // 60fps cap
  lastFrameTime = Date.now();
  renderer.render(scene, camera);
});
```

**Option 4: Lazy load viewer**

```typescript
// Don't load Three.js until user clicks to view
<button onClick={() => setShowViewer(true)}>
  View in 3D
</button>

{showViewer && (
  <Suspense fallback={<LoadingSpinner />}>
    <ModelViewer modelUrl={modelUrl} />
  </Suspense>
)}
```

**Option 5: Check network bandwidth**

```bash
# If downloads slow (e.g., from slow countries)
# Implement CDN or regional caching

# Vercel automatically uses CDN for downloads
# But Supabase Storage may not

# Solution: Use Vercel Edge Functions to proxy
// apps/web/app/api/model/route.ts
export async function GET(req: NextRequest) {
  const modelUrl = req.nextUrl.searchParams.get('url');
  const response = await fetch(modelUrl);

  // Vercel caches response automatically
  return new Response(response.body, {
    headers: {
      'Cache-Control': 'public, max-age=86400',
    },
  });
}
```

### Verification

```bash
# Measure viewer performance
# DevTools → Lighthouse → Run audit
# Should score >90 on Performance

# Measure frame rate while interacting
# DevTools → Performance → Record while rotating
# Should maintain 60fps (60 green bars per second)
```

---

## Scenario 3: Storage downloads are slow

Users waiting long time to download GLB/OBJ files from Supabase Storage.

### Diagnosis

```bash
# Check download speed
time curl -o /tmp/model.glb "https://<SUPABASE_URL>/storage/v1/b/files/o/..."

# Check Supabase Storage metrics
# Supabase Dashboard → Storage → Bandwidth
# Look for bottlenecks

# Check file size distribution
SELECT
  OCTET_LENGTH(output_glb_path) / (1024*1024) as size_mb,
  COUNT(*) as count
FROM projects
WHERE status = 'completed'
GROUP BY OCTET_LENGTH(output_glb_path) / (1024*1024)
ORDER BY size_mb;
```

### Root causes

1. **File size too large**: Model >200MB taking minutes to download
2. **Supabase Storage slow**: Regional server far from user
3. **Network congestion**: User on slow connection
4. **Signature expiry**: Download URL expired before completion

### Fix slow downloads

**Option 1: Implement resumable downloads**

```typescript
// Allow user to resume interrupted downloads
export async function GET(req: NextRequest) {
  const filePath = req.nextUrl.searchParams.get('path');
  const range = req.headers.get('range');

  const { data, error } = await supabase.storage
    .from('files')
    .download(filePath, { // Support Range header
      httpOptions: {
        headers: {
          'Range': range, // Browser will automatically set this
        }
      }
    });

  return new Response(data, {
    headers: {
      'Accept-Ranges': 'bytes',
      'Content-Type': 'model/gltf-binary',
      'Content-Disposition': `attachment; filename="model.glb"`,
    },
  });
}
```

**Option 2: Generate multiple file sizes**

```python
# services/processor/processing/mesh_generator.py
# Create multiple quality versions during generation

mesh = create_mesh(walls, height, thickness)

# Full quality (for download)
mesh.export('model_full.glb')  # 150MB

# Medium quality (for download)
mesh_med = mesh.simplify_quadratic(target_reduction=0.4)
mesh_med.export('model_medium.glb')  # 80MB

# Low quality (for preview)
mesh_low = mesh.simplify_quadratic(target_reduction=0.8)
mesh_low.export('model_preview.glb')  # 30MB

# Store all versions in database
UPDATE projects
SET output_glb_path = 'model_full.glb',
    output_glb_medium = 'model_medium.glb',
    output_glb_preview = 'model_preview.glb'
WHERE id = project_id;
```

**Option 3: Use regional CDN**

```typescript
// Replace Supabase direct URLs with CDN URLs
// Supabase → File → Get signed URL → Copy
// Then replace domain with CDN

// Before (direct from Supabase)
const url = `https://${supabaseUrl}/storage/v1/b/files/o/${filePath}?token=${token}`;

// After (via CDN)
const url = `https://cdn.planpop3d.com/models/${filePath}?token=${token}`;

// CDN origin: Supabase Storage
// Benefits: Cached near user, faster delivery
```

**Option 4: Compress files before download**

```typescript
// Compress GLB files on-the-fly
import { gzip } from 'zlib';

export async function GET(req: NextRequest) {
  const { data } = await supabase.storage
    .from('files')
    .download(filePath);

  // Compress
  const compressed = await new Promise((resolve, reject) => {
    gzip(data, (err, result) => {
      if (err) reject(err);
      else resolve(result);
    });
  });

  return new Response(compressed, {
    headers: {
      'Content-Encoding': 'gzip',
      'Content-Type': 'model/gltf-binary',
    },
  });
}
```

**Option 5: Extended signed URL expiry**

```typescript
// If downloads are timing out, issue longer-lived signed URLs
async function generateDownloadUrl(filePath: string): Promise<string> {
  // Increase expiry from 10 minutes to 1 hour for large files
  const expirySeconds = 3600; // 1 hour

  const { data, error } = await supabase.storage
    .from('files')
    .createSignedUrl(filePath, expirySeconds);

  return data.signedUrl;
}
```

### Verification

```bash
# Test download speeds
curl -w "Time: %{time_total}s, Speed: %{speed_download} bytes/sec\n" \
  -o /tmp/model.glb \
  "https://<DOWNLOAD_URL>"

# Should complete in <30 seconds for 100MB file
# = 3.3 MB/s minimum bandwidth
```

---

## Scenario 4: Database queries are slow

Fetching projects, checking conversions status, querying credits - all taking longer than normal.

### Diagnosis

```sql
-- Check slow queries
SELECT query, calls, total_time, mean_time, max_time
FROM pg_stat_statements
WHERE mean_time > 100  -- Queries taking >100ms
ORDER BY mean_time DESC
LIMIT 10;

-- Check missing indexes
SELECT schemaname, tablename, indexname
FROM pg_indexes
WHERE schemaname = 'public'
ORDER BY tablename;

-- Check table bloat
SELECT schemaname, tablename,
  pg_size_pretty(pg_total_relation_size(schemaname||'.'||tablename)) as size
FROM pg_tables
WHERE schemaname = 'public'
ORDER BY pg_total_relation_size(schemaname||'.'||tablename) DESC;
```

### Root causes

1. **Missing indexes**: Queries scanning full tables
2. **Table bloat**: Too many deleted rows, slowing scans
3. **Connection pool exhaustion**: Queue of queries waiting
4. **Lock contention**: Transactions blocking each other

### Fix slow queries

**Option 1: Add missing indexes**

```sql
-- Common slow queries in PlanPop 3D
-- Projects by user
CREATE INDEX idx_projects_user_id ON projects(user_id) WHERE status != 'deleted';

-- Orders by user
CREATE INDEX idx_orders_user_id ON orders(user_id) WHERE status = 'completed';

-- Credit transactions by user and date
CREATE INDEX idx_credit_transactions_user_date ON credit_transactions(user_id, created_at DESC);

-- Verify indexes after creating
SELECT * FROM pg_stat_user_indexes WHERE schemaname = 'public';
```

**Option 2: Optimize N+1 queries**

```typescript
// SLOW: N+1 query (1 project query + N conversion queries)
const projects = await db.select().from(projects).where(eq(projects.userId, userId));
const projectsWithConversions = await Promise.all(
  projects.map(p =>
    db.select().from(conversions).where(eq(conversions.projectId, p.id))
  )
);

// FAST: Single join query
const projectsWithConversions = await db
  .select()
  .from(projects)
  .leftJoin(conversions, eq(projects.id, conversions.projectId))
  .where(eq(projects.userId, userId));
```

**Option 3: Vacuum and analyze**

```sql
-- Reclaim space and update statistics
VACUUM ANALYZE;

-- Or for specific table
VACUUM ANALYZE projects;

-- Check table size before/after
SELECT pg_size_pretty(pg_total_relation_size('projects'));
```

**Option 4: Increase connection pool**

```bash
# If connection pool is exhausted (pending queries)
# Supabase → Settings → Database → PgBouncer
# Increase max_clients to 200+

# In app, reduce connection per instance
# lib/db/client.ts
export const db = drizzle(sql`
  ...connection_string... max_connections=10
`);
```

---

## Scenario 5: API endpoints are returning 5xx errors with "Timeout"

Not enough resources to handle current load.

### Diagnosis

```bash
# Check if redeployment is stuck
railway deployments

# Check API server logs
railway logs --service api | grep -i "timeout\|out of memory\|cpu"

# Check request queue
# Is API server processing requests slowly?
```

### Fix resource exhaustion

**Option 1: Scale up API server**

```bash
# Temporarily increase API instances
railway scale --service api --count 2 --cpu 2000m --memory 2Gi

# Check if load distributes
railway metrics --service api
```

**Option 2: Implement circuit breaker**

```typescript
// Stop accepting new requests if overloaded
const healthCheck = () => {
  const memUsage = process.memoryUsage().heapUsed / process.memoryUsage().heapTotal;
  if (memUsage > 0.9) {
    return { healthy: false, reason: 'High memory' };
  }
  return { healthy: true };
};

export async function middleware(req: Request) {
  const health = healthCheck();
  if (!health.healthy) {
    return new Response('Service overloaded', { status: 503 });
  }
  return NextResponse.next();
}
```

---

## Performance monitoring setup

### Key metrics to track

| Metric | Normal | Warning | Critical |
|--------|--------|---------|----------|
| Conversion time (p95) | 25s | 60s | 120s |
| Viewer load time (p95) | 2s | 5s | 10s |
| Download time (100MB) | 30s | 60s | 120s |
| API endpoint latency (p95) | 200ms | 1s | 3s |
| Database query time (p95) | 50ms | 200ms | 1s |

### Set up alerts

```bash
# Sentry Performance Alerts
- Alert if conversion p95 > 60s
- Alert if viewer load time > 5s
- Alert if API latency p95 > 1s

# Custom monitoring
- Create /api/health-detailed endpoint
- Monitor conversion queue depth
- Monitor storage bandwidth
```

---

## Post-incident

### Performance optimization checklist

- [ ] Root cause identified and documented
- [ ] Performance metrics back to baseline
- [ ] Monitoring alerts configured
- [ ] Code changes deployed
- [ ] Runbook updated

### Prevention

- **Weekly performance review**: Check Sentry Performance metrics
- **Load testing before release**: Simulate peak load scenarios
- **Cache strategy review**: Ensure efficient caching
- **Database review**: Regular index analysis

