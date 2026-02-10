# PlanPop 3D — Streamline & Speed Optimization Prompt

> **Purpose:** Paste this into a fresh Claude Code session to restructure your `.claude/` config for speed, lower token costs, and smarter agent usage. This prompt was generated after a deep audit of every file in your repository.

---

## The Problem (What the Audit Found)

Your current `.claude/` setup is well-organized but massively over-engineered for a solo dev / small team building an MVP. Here's the damage:

### Token Cost Per Interaction

| What loads | Size | Est. Tokens | Loaded When? |
|---|---|---|---|
| `CLAUDE.md` | 5.7 KB | ~1,400 | **Every single request** |
| 8 rules files (`rules/*.md`) | 81 KB | ~20,000 | **Every single request** |
| `FOUNDATION-PROMPT.md` | 85 KB | ~21,000 | When referenced |
| `PROJECT-INIT-PROMPT.md` | 27 KB | ~6,700 | When referenced |
| `WORKFLOW_FOR_CLAUDE_CODE.md` | 10 KB | ~2,500 | When referenced |
| 27 agent files (`agents/*.md`) | 196 KB | ~49,000 | When spawned |
| 5 workflow files (`workflows/*.md`) | 53 KB | ~13,000 | When referenced |
| 5 runbook files (`runbooks/*.md`) | 74 KB | ~18,500 | When referenced |
| **TOTAL .claude/ overhead** | **~530 KB** | **~132,000** | |

**The critical problem:** The 8 rules files (81 KB, ~20K tokens) load on EVERY interaction as system context. That's 20,000 tokens burned before Claude reads a single line of your code. On top of that, `CLAUDE.md` tells Claude about all 27 agents and marks parallel execution as "MANDATORY", so Claude's first instinct on any non-trivial request is to consider spawning up to 12+ agents — each one loading another 3-15 KB of instructions.

### The "Decision Tax"

Your `parallelization.md` rule says:

> *"When working on any non-trivial task, ALWAYS spawn independent agents in parallel"*

And `CLAUDE.md` reinforces it:

> *"MANDATORY: Parallel execution. Always spawn independent agents simultaneously"*

This means for a simple feature like "add a loading spinner to the upload page", Claude is evaluating whether it needs: architect, product-manager, researcher, ux-reviewer, api-designer, implementer, designer, copywriter, migration, seo, reviewer, security, qa, accessibility, legal-compliance, optimizer, cost-optimizer, analytics — **18 possible agents** across 4 phases.

That's like hiring 18 consultants to review whether you should add a spinner.

### What's Redundant

1. **FOUNDATION-PROMPT.md (85 KB)** contains complete copies of every rules file. The rules files exist separately in `.claude/rules/`. Everything is duplicated.

2. **Many agents are irrelevant to your MVP phase:** `seo`, `legal-compliance`, `cost-optimizer`, `onboarding-specialist`, `support-agent`, `analytics`, `copywriter`, `incident-response` — you're building a prototype, not running a Fortune 500 operation.

3. **The 5 runbooks (74 KB)** are for production incident response. You don't have production yet.

4. **The testing rules file (25 KB)** is the single largest rule file, loaded every request, with complete test patterns for every layer. Most of this is reference material, not guidance needed on every turn.

---

## The Fix — Execute These Steps

### Step 1: Replace CLAUDE.md (the root file that loads every time)

Replace `.claude/CLAUDE.md` with this lean version. The critical design: **two modes** — fast default, and an opt-in full-team mode.

```markdown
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
```

### Step 2: Cut the rules files down to what matters on every turn

**Keep (but trim):**
- `project-overview.md` — Trim to ~3 KB. Remove code examples, keep architecture diagram only.
- `code-style.md` — Trim to ~5 KB. Keep naming conventions and folder structure. Remove full code examples (Claude already knows TypeScript patterns).
- `beads.md` — Keep as-is (2.4 KB, already lean).

**Move to reference docs (OUT of `.claude/rules/` so they don't auto-load):**
- `testing.md` (25 KB) → Move to `docs/testing-guide.md`. Claude can read it when writing tests.
- `security.md` (9.3 KB) → Move to `docs/security-guide.md`. Claude can read it when touching auth/storage.
- `brand-guidelines.md` (7.2 KB) → Move to `docs/brand-guidelines.md`. Claude can read it when doing UI work.
- `personas.md` (5.6 KB) → Move to `docs/personas.md`. Claude can read it when doing UX work.

**Delete or archive:**
- `parallelization.md` (4.8 KB) — The source of the "evaluate all agents" problem. Replace the behavior through the new CLAUDE.md above.

**Result:** Rules auto-loaded drops from **81 KB → ~10 KB**. That's ~17,500 tokens saved per request.

### Step 3: Reorganize agents into tiers (don't delete anything)

The agents stay. ALL 27 of them. But they're reorganized so Claude only *thinks about* 5 by default, and the rest are available on demand.

**Tier 1 — Core team (stays in `.claude/agents/`, referenced in CLAUDE.md):**
- `architect.md` — System design decisions
- `implementer.md` — Multi-file implementations
- `reviewer.md` — Code review
- `security-agent.md` — Security review
- `qa.md` — Test strategy

**Tier 2 — Extended team (stays in `.claude/agents/`, NOT referenced in CLAUDE.md):**
These agents are still loadable by name, but Claude won't consider them unless you explicitly ask or activate full-team mode.
- `product-manager.md`, `researcher.md`, `ux-reviewer.md`, `api-designer.md`
- `designer.md`, `copywriter.md`, `migration.md`
- `optimizer.md`, `devops.md`, `docs.md`

**Tier 3 — Specialist bench (move to `.claude/agents/specialists/`):**
These are rarely needed during MVP development. Moving them to a subfolder keeps them available but completely out of sight.
- `seo.md`, `accessibility.md`, `data-quality.md`, `legal-compliance.md`
- `cost-optimizer.md`, `analytics.md`, `incident-response.md`
- `support-agent.md`, `onboarding-specialist.md`
- `browser-tester.md`, `tester-all.md`

**Result:** Default mode sees 5 agents. Full-team mode can still access all 27. Nothing is lost, but the "decision tax" drops from 27 options to 5.

### Step 4: Restructure the file system

```bash
# Create the specialist subfolder (Tier 3 agents)
mkdir -p .claude/agents/specialists

# Move Tier 3 specialists into subfolder
mv .claude/agents/seo.md .claude/agents/specialists/
mv .claude/agents/accessibility.md .claude/agents/specialists/
mv .claude/agents/data-quality.md .claude/agents/specialists/
mv .claude/agents/legal-compliance.md .claude/agents/specialists/
mv .claude/agents/cost-optimizer.md .claude/agents/specialists/
mv .claude/agents/analytics.md .claude/agents/specialists/
mv .claude/agents/incident-response.md .claude/agents/specialists/
mv .claude/agents/support-agent.md .claude/agents/specialists/
mv .claude/agents/onboarding-specialist.md .claude/agents/specialists/
mv .claude/agents/browser-tester.md .claude/agents/specialists/
mv .claude/agents/tester-all.md .claude/agents/specialists/

# Workflows stay (used by full-team mode) — no change needed

# Runbooks stay but aren't referenced in CLAUDE.md — no change needed

# Move heavy rules to docs (reference, not auto-loaded)
mv .claude/rules/testing.md docs/testing-guide.md
mv .claude/rules/security.md docs/security-guide.md
mv .claude/rules/brand-guidelines.md docs/brand-guidelines.md
mv .claude/rules/personas.md docs/personas.md

# Replace the parallelization rule with a pointer
# (the full matrix now lives in workflows/ and is only read in full-team mode)
cat > .claude/rules/parallelization.md << 'RULE'
# Agent Usage Policy

**Default:** Work directly. Only spawn core agents (architect, implementer, reviewer, security, qa) when genuinely needed.

**Full-team mode:** When user says "full review", "full team", or "all agents", read `.claude/workflows/` for the full parallelization matrix and follow phased execution.

Do not spawn agents for small tasks, bug fixes, or single-file changes.
RULE
```

### Step 5: Trim the remaining rules files

**`project-overview.md`** — Cut to essentials. Remove any content that duplicates CLAUDE.md. Keep only the data flow diagram and system boundaries.

**`code-style.md`** — Keep: naming conventions table, import order, folder structure. Remove: full component examples, API route examples, Python processor examples (Claude knows these patterns already — it wrote most of them).

### Step 6: Clean up the root prompt files

- **`FOUNDATION-PROMPT.md`** — This was the bootstrap prompt that CREATED the `.claude/` structure. It has served its purpose. Move to `docs/foundation-prompt-archive.md`. It should never be loaded into context again.
- **`PROJECT-INIT-PROMPT.md`** — Same. The project is initialized. Archive to `docs/project-init-archive.md`.
- **`WORKFLOW_FOR_CLAUDE_CODE.md`** — Documents the old Extrude pipeline, not PlanPop 3D. Archive to `docs/extrude-pipeline-reference.md`.

### Step 7: Fix the exposed API key

Your `.claude/settings.local.json` contains your Gemini API key in plaintext:

```
"Bash(GEMINI_API_KEY=\"AIzaSy...\" uvicorn:*)"
```

**Immediately:**
1. Rotate this key in Google AI Studio
2. Move it to a `.env` file (already in `.gitignore`)
3. Update `settings.local.json` to reference the env var instead:
```
"Bash(source .env && uvicorn:*)"
```

---

## Before & After Summary

| Metric | Before | After | Savings |
|---|---|---|---|
| Auto-loaded context (rules + CLAUDE.md) | ~87 KB (~22K tokens) | ~14 KB (~3.5K tokens) | **~18K tokens/request** |
| Agents Claude evaluates by default | 27 | 5 | **82% less decision overhead** |
| Agents available in full-team mode | 27 | 27 | **Nothing lost** |
| Parallelization policy | "MANDATORY always" | "Opt-in via trigger phrase" | **You control when** |
| Workflow/runbook files | Auto-considered | Only read in full-team mode | **Zero default cost** |
| Root prompt files | 3 files, 122 KB in project root | Archived to docs/ | **Zero accidental loading** |

**Estimated savings in default mode:** ~18,000 tokens per interaction from system context alone, plus elimination of the 10,000-50,000+ token cost of unnecessary multi-agent spawning on routine tasks.

**Full-team mode when activated:** Same power as before. All 27 agents, phased parallelization, the works. You just say the word.

---

## The Philosophy Change

**Before:** "I have a team of 27 specialists. Every task gets routed through discovery, build, review, and polish phases with mandatory parallelization."

**After:** "I'm a senior dev who knows this codebase. I work directly and move fast. When I need backup — a security review, an architecture check, a full-team audit — I call it in. The team is always available. They just don't attend every standup."

### How it feels day-to-day

| You say... | Claude does... |
|---|---|
| "Add a loading spinner to the upload page" | Just does it. One file, done in 30 seconds. |
| "Fix the scale calculation bug" | Reads the code, debugs, fixes. Maybe spawns `qa` at the end. |
| "Refactor the conversion pipeline" | Works directly, might spawn `architect` for the design. |
| "**Full review** — I'm about to add Stripe webhooks" | Activates full-team mode. Spawns architect + security + implementer + reviewer + qa in phased parallel execution. |
| "**All agents** on this PR before I merge" | Full 27-agent audit: security, accessibility, SEO, legal, the works. |

The power is still there. You just have a volume knob instead of it being stuck on 11.
