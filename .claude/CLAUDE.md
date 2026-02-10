# PlanPop 3D

Upload a 2D floor plan → get an interactive 3D white-card model.

## Quick commands
- `npm run dev` — Start all services
- `npm test` — Run tests
- `npm run build` — Production build
- `npm run dev:processor` — Python service only

## Architecture
- `apps/web/` — Next.js 14 frontend + API routes
- `services/processor/` — Python FastAPI (PyMuPDF, OpenCV, trimesh)
- `packages/shared/` — Shared types
- `inngest/` — Background jobs (Inngest)
- DB: Supabase Postgres + Drizzle ORM

## Key rules
- TypeScript strict mode, no `any`
- All storage via signed URLs
- Scale in millimetres internally
- Wall defaults: 2400mm height, 110mm thickness
- GLB primary export, OBJ secondary

## Default mode (how you should work 90% of the time)
Work directly. You are a senior full-stack developer who knows this codebase. Do the work yourself — read the code, write the code, debug, refactor. Do NOT spawn agents unless the task genuinely requires specialized expertise you can't handle inline.

**Core agents (use sparingly, only when needed):**
- `architect` — Major structural decisions or new system boundaries
- `implementer` — Large multi-file implementations (5+ files)
- `reviewer` — Before merging significant PRs
- `security` — Auth changes or storage access changes
- `qa` — After completing a feature, to design test coverage

Do NOT spawn agents for: small fixes, single-file changes, config tweaks, adding UI components, debugging, styling, or anything you can just do directly.

**Reference docs (read on demand, not preloaded):**
When working on specific domains, read the relevant guide first:
- Testing → `docs/testing-guide.md`
- Security/auth → `docs/security-guide.md`
- UI/brand work → `docs/brand-guidelines.md`
- UX decisions → `docs/personas.md`

## Full-team mode (opt-in superpower)
When the user says **"full review"**, **"full team"**, or **"all agents"**, switch to full-team mode. This activates the complete 27-agent roster with parallel execution.

**How to activate:** Read `.claude/agents/README.md` for the full agent registry, then read `.claude/workflows/` for the parallelization matrix. Follow the phased approach (Discovery → Build → Review → Polish) with parallel spawning within each phase.

**When to suggest it yourself (but still ask first):**
- Pre-release audit
- Major new feature (new service, new data model, new payment flow)
- Security-sensitive changes (auth overhaul, storage permissions)
- Architecture changes (new microservice, database restructuring)

**When NOT to use it even if asked:**
- Bug fixes (use default mode, maybe spawn `qa` at the end)
- UI tweaks, copy changes, config updates
- Single-file refactors

Full-team mode is a power tool. Use it like `sudo` — deliberately, not by default.
