# PlanPop 3D Runbook

## Common Issues

### Python processor not starting

**Symptom**: `npm run dev:processor` fails or returns connection errors.

**Fix**:
```bash
# Ensure Python 3.12+ is installed
python3 --version

# Install dependencies
cd services/processor
pip install -r requirements.txt

# Start manually
python3 -m uvicorn app.main:app --reload --port 8000
```

If OpenCV fails to install:
```bash
pip install opencv-python-headless
```

### Upload fails with "Network error"

**Symptom**: File upload shows network error.

**Check**:
1. Is the Next.js dev server running? (`pnpm dev:web`)
2. Is the `.local-storage/uploads/demo-user/` directory writable?
3. Check browser console for CORS or fetch errors.

### Conversion returns empty/broken model

**Symptom**: 3D viewer shows nothing or broken geometry.

**Check**:
1. Is the Python processor running? Check http://localhost:8000/health
2. Check processor logs for parsing errors
3. Try a different floor plan file (some plan styles work better)
4. Check that the scale value is reasonable

### 3D viewer shows blank canvas

**Symptom**: Canvas renders but no model visible.

**Check**:
1. Open browser DevTools, check for WebGL errors
2. Verify the GLB file exists in `.local-storage/uploads/demo-user/{projectId}/model.glb`
3. Try downloading the GLB and opening in another viewer
4. Check if the model is extremely small or large (scale issue)

### "Module not found" errors after install

**Fix**:
```bash
# Clean and reinstall
rm -rf node_modules apps/web/node_modules packages/shared/node_modules
pnpm install
```

## Health Checks

```bash
# Full system verification
pnpm verify

# Check Python processor
curl http://localhost:8000/health

# Check Next.js
curl http://localhost:3000

# Check local storage
ls -la .local-storage/uploads/
```

## Log Locations

- **Next.js**: Terminal output from `pnpm dev:web`
- **Python processor**: Terminal output from `pnpm dev:processor`
- **Browser**: DevTools console (F12)

## Restarting Services

```bash
# Kill all and restart
# Ctrl+C the dev:all process, then:
pnpm dev:all
```

## File Storage (Local Dev)

Projects are stored at:
```
.local-storage/uploads/demo-user/{projectId}/
├── metadata.json    # Project settings and status
├── input.*          # Original uploaded file
├── model.glb        # Generated GLB model
├── model.obj        # Generated OBJ model
└── model.mtl        # OBJ material file
```

To reset all data:
```bash
rm -rf .local-storage/uploads/demo-user/*
```

## Production Deployment

### Pre-deploy checklist

1. All environment variables set (see `.env.example`)
2. Database migrations applied (`pnpm db:migrate`)
3. Supabase storage buckets created
4. Stripe webhook configured
5. Python processor deployed and reachable
6. `pnpm build` succeeds
7. `pnpm verify` passes

### Environment Variables (Production)

Required:
- `NEXT_PUBLIC_SUPABASE_URL`
- `NEXT_PUBLIC_SUPABASE_ANON_KEY`
- `SUPABASE_SERVICE_ROLE_KEY`
- `STRIPE_SECRET_KEY`
- `STRIPE_WEBHOOK_SECRET`
- `NEXT_PUBLIC_STRIPE_PUBLISHABLE_KEY`
- `PROCESSOR_URL`

Optional:
- `INNGEST_EVENT_KEY`
- `INNGEST_SIGNING_KEY`
- `RESEND_API_KEY`
- `SENTRY_DSN`
- `NEXT_PUBLIC_POSTHOG_KEY`
- `SLACK_WEBHOOK_URL`
