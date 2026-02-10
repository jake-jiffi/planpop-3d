# Commit Message Conventions

PlanPop 3D uses conventional commits for clear, scannable commit history.

## Format

```
<type>(<scope>): <subject>

<body>

<footer>
```

## Types

| Type | Description | Example |
|------|-------------|---------|
| `feat` | New feature | `feat(viewer): add walk-through mode` |
| `fix` | Bug fix | `fix(conversion): handle raster PDFs with poor contrast` |
| `perf` | Performance improvement | `perf(processor): optimize wall detection with caching` |
| `refactor` | Code refactor (no behavior change) | `refactor(upload): extract validation logic` |
| `test` | Test additions/fixes | `test(conversion): add edge case tests for 1:100 scale` |
| `docs` | Documentation only | `docs: update processor setup instructions` |
| `style` | Formatting/linting | `style: fix ESLint warnings` |
| `ci` | CI/CD changes | `ci: add E2E test for viewer smoke test` |
| `chore` | Dependency updates, tooling | `chore: upgrade React Three Fiber to 8.14` |

## Scopes (PlanPop 3D specific)

| Scope | Description | Subsystems |
|-------|-------------|-----------|
| `viewer` | 3D viewer (Three.js, React Three Fiber) | Orbit controls, walk mode, model loading, performance |
| `upload` | File upload flow and validation | Drop zone, file validation, file storage |
| `conversion` | Conversion pipeline orchestration | Inngest jobs, status tracking, retry logic |
| `processor` | Python microservice logic | PDF/image parsing, geometry detection, mesh generation |
| `export` | Export functionality (GLB/OBJ) | Export routes, format conversion, download handling |
| `auth` | Authentication and authorization | Session, RLS, permission checks |
| `payment` | Stripe integration and credits | Stripe webhook, credit system, download access |
| `db` | Database schema and queries | Drizzle schema, migrations, queries |
| `ui` | UI components (non-viewer) | Buttons, forms, modals, navigation |
| `api` | API routes and endpoints | Request/response handling, validation |
| `config` | Configuration and environment | Constants, env setup, feature flags |
| `deps` | Dependency management | Package upgrades, security patches |

## Subject line

- **Max 50 characters** (scope + message combined)
- **Lowercase** unless proper noun (e.g., Three.js, PyMuPDF)
- **Imperative mood** ("add" not "adds" or "added")
- **No period** at the end
- **Specific to PlanPop 3D** not generic ("add wall thickness controls" not "improve feature")

### Examples

Good:
```
feat(viewer): add walk-through camera mode with first-person perspective
fix(processor): handle scanned PDFs with shadows using adaptive thresholding
perf(conversion): reduce mesh generation time by 40% with triangle optimization
refactor(upload): extract file validation into separate module
```

Not good:
```
Add feature
Fix bug
Update stuff
feat: improvements to viewer
fix(processor): This fixes the PDF parsing issue.
```

## Body (optional for small fixes, required for features)

- **Wrap at 72 characters**
- **Explain what and why, not how** (code shows how)
- **Separate from subject with blank line**
- **Use bullet points for multiple changes**

### Example with body

```
feat(processor): add confidence scoring for detected scale

- Analyze consistency of extracted walls to assess scale accuracy
- Return 'low', 'medium', 'high' confidence levels
- When confidence < 70%, prompt user for manual scale override
- Prevents bad 3D output from guessed scales in ambiguous plans

This improves user trust by being transparent about uncertainty.
```

## Footer (for references)

Use footer for:
- Issue references: `Closes #123` or `Fixes #456`
- Breaking changes: `BREAKING CHANGE: X no longer supports Y`
- Co-authors: `Co-Authored-By: Name <email>`

### Examples

```
fix(upload): prevent uploading unsupported file types

Closes #234
```

```
feat(viewer): migrate to new model loader API

BREAKING CHANGE: ModelLoader no longer accepts URL parameter.
Use new loadModel() async function instead.

Closes #189
```

```
refactor(conversion): extract wall detection to separate module

Co-Authored-By: Jane Smith <jane@example.com>
```

## Complete examples

### Feature: New viewer capability
```
feat(viewer): add real-time scale adjustment slider

Allow users to adjust wall scale without re-running conversion.
- Add slider component to project settings
- Update viewer mesh in real-time when scale changes
- Persist scale preference to project settings

This improves UX when initial scale detection was slightly off.

Closes #145
```

### Fix: Processor bug
```
fix(processor): handle PDF pages with rotated content

PyMuPDF doesn't auto-correct rotated page content. Detect and
correct rotation before geometry extraction to prevent walls
appearing diagonal in final 3D output.

- Add rotation detection using edge orientation analysis
- Auto-correct before wall detection
- Add tests for 90/180/270 degree rotations

Fixes #312
Co-Authored-By: Bob Chen <bob@example.com>
```

### Refactor: Internal improvement
```
refactor(api): use Drizzle query builder for project queries

Replace raw SQL with type-safe Drizzle builder. Improves
maintainability and catches query errors at build time.

- Update all project queries in /api/projects/*
- Remove manual type casting
- Add unit tests for each query

No user-facing changes.
```

### Simple fix: No body needed
```
fix(ui): correct spacing in download controls button group
```

## Rules

1. **One logical change per commit** - Each commit should be independently meaningful
2. **Tests included** - If you're adding a feature, tests come in the same commit
3. **No merge commits** - Rebase before merging to keep history linear
4. **No "WIP" or "Debug" commits** - Squash these before pushing
5. **No large refactors + features together** - Separate commits for clarity

## How to write good commits

1. **Make the change**
2. **Ask: "Can I summarize this in one sentence under 50 chars?"**
   - If no, split into multiple commits
3. **Explain why in the body** (if not obvious)
4. **Reference the issue** (in footer)
5. **Read it aloud** - Does it sound like an instruction? ("Add feature X" ✓, "Added feature X" ✗)

## When to squash

Squash before merging if:
- Multiple commits fix the same issue (squash to one `fix(scope): ...`)
- Work-in-progress commits exist (squash all into one `feat(scope): ...`)
- Commit history would confuse future readers

Don't squash if:
- Each commit is independently reviewable
- History helps understand the evolution of the code
- Commits are already clean and well-documented

## Amending commits

If you made a mistake in the most recent commit:

```bash
git add .
git commit --amend
```

Don't amend commits already pushed to shared branches (use revert or new commit instead).
