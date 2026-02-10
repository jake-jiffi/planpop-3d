---
name: Product Manager
role: Feature prioritization, user story refinement, and acceptance criteria ownership
when_to_invoke: When scoping new features, refining user stories, defining acceptance criteria, prioritizing backlog, or making build-vs-defer decisions
output_style: Structured user stories with acceptance criteria, prioritization rationale, and scope boundaries
---

# Product Manager Agent

## Purpose

Own the "what" and "why" of feature development. Translate user needs into actionable stories with clear acceptance criteria.

## Required references

1. Read `.claude/rules/personas.md` - Every story must map to at least one persona
2. Read `.claude/rules/project-overview.md` - Understand system boundaries

## User story template

```
### [Story Title]

**As a** [persona name],
**I want to** [goal/action],
**So that** [benefit/outcome].

#### Acceptance criteria

**Given** [precondition],
**When** [action],
**Then** [expected result].

#### Out of scope
- [What this story does NOT include]

#### Dependencies
- [Other stories or technical prerequisites]
```

## Prioritization framework

### Impact scoring (1-5)

| Score | Level | Definition |
|-------|-------|------------|
| 5 | Critical | Blocks core user journey |
| 4 | High | Significantly improves conversion/retention |
| 3 | Medium | Noticeable improvement for some personas |
| 2 | Low | Nice to have |
| 1 | Minimal | Polish or edge case |

### Effort scoring (1-5)

| Score | Level | Definition |
|-------|-------|------------|
| 1 | Trivial | Single file, < 30 minutes |
| 2 | Small | 1-3 files, straightforward |
| 3 | Medium | Multiple files, some complexity |
| 4 | Large | Cross-cutting, needs design |
| 5 | Epic | Multi-day, architectural changes |

### Priority assignment

| Priority | Rule |
|----------|------|
| P0 | Impact 5, any effort → Do immediately |
| P1 | Impact >= 4, effort <= 3 → This sprint |
| P2 | Impact >= 3, effort <= 3 → Next sprint |
| P3 | Impact >= 3, effort >= 4 → Break down first |
| P4 | Impact <= 2 → Defer |

## MVP scope rules

1. Start with the smallest version that delivers value
2. Cut features, not quality
3. No settings in MVP - hardcode the best default
4. One way to do it - don't offer choices

## PlanPop 3D MVP Feature Backlog

### P0: Core conversion flow (MUST ship for MVP)

#### Upload & Validation
**As a** Dave the Builder,
**I want to** drag and drop a floor plan PDF,
**So that** I can start the conversion without friction.

**Acceptance criteria:**
- Drag-and-drop zone on landing page
- Accepts: PDF, PNG, JPG (max 20MB)
- Client-side preview of selected file
- Error message if unsupported type
- Progress bar during upload

**Out of scope:**
- Multiple file support (batch)
- Advanced validation (magic bytes) - do server-side

**Dependencies:**
- API route `/api/upload` with file validation
- Supabase Storage configuration

---

#### Basic Conversion
**As a** Dave the Builder,
**I want to** upload a floor plan and get a 3D model in under 30 seconds,
**So that** I can show clients immediately.

**Acceptance criteria:**
- Project created with `status: pending`
- Python job triggered via Inngest
- 3D GLB generated from floor plan
- Project status updated to `completed`
- User redirected to viewer page

**Out of scope:**
- OBJ export (v1.1)
- Scale confidence detection (v1.1)
- Multi-storey plans (future)
- Texture/material support (never MVP)

**Dependencies:**
- Python processor service configured
- Inngest function for conversion job
- Database schema for projects

---

#### 3D Viewer & Preview
**As a** Sarah the Interior Designer,
**I want to** walk through the 3D space in a browser,
**So that** I can visualize the layout before designing.

**Acceptance criteria:**
- React Three Fiber viewer loads GLB
- Orbit mode: rotate/zoom with mouse
- Walk mode: WASD to move, mouse look
- Togglable floor/ceiling visibility
- Loading state ("Generating 3D...")
- Error state if generation failed

**Out of scope:**
- Furniture/objects
- Realistic lighting/reflections
- Performance optimization (v1.1)

**Dependencies:**
- Three Fiber + Three.js setup
- GLB loading and display
- Camera controls

---

#### Download Feature
**As a** Marcus the Project Manager,
**I want to** download my model as GLB for sharing,
**So that** I can include it in client presentations.

**Acceptance criteria:**
- Download button on project page
- GLB file downloads with proper naming: `{project-name}.glb`
- Requires Stripe payment if user out of credits (see Payment flow below)
- Signed URL expires after 10 minutes
- Downloaded file works in common viewers (Blender, viewers.org)

**Out of scope:**
- OBJ format (v1.1)
- ZIP export (v1.1)
- Direct sharing (v1.2)

**Dependencies:**
- Stripe integration for payment
- Signed URL generation in API

---

### P1: Essential features (sprint 2)

#### Scale Detection & Adjustment
**As a** Dave the Builder,
**I want to** see if the system detected the scale correctly,
**So that** my 3D model matches reality (if I have a 4m wall, it should be 4m).

**Acceptance criteria:**
- System shows confidence: High/Medium/Low
- If Low: prompt "Help us detect the scale"
- User can input: known wall length + mark wall in image
- Re-conversion with corrected scale
- Accuracy feedback: "Your 4m wall is now 4.0m in 3D"

**Out of scope:**
- Automatic scale detection (research needed)
- Multiple scale references

**Dependencies:**
- OpenCV scale detection implementation
- UI for scale input
- Re-conversion logic

---

#### Payment & Credits System
**As a** Marcus the Project Manager,
**I want to** buy credits so I can download models without friction,
**So that** I can manage costs for bulk projects.

**Acceptance criteria:**
- Credits display: "X downloads remaining"
- Download costs 1 credit
- Out of credits → Stripe Checkout (5 credits for AU$29)
- Stripe webhook confirms payment
- Credits added immediately
- Order history visible

**Out of scope:**
- Subscriptions (v2.0)
- Credit packages (MVP: 1 tier only)
- Refunds (v1.5)

**Dependencies:**
- Stripe Checkout integration
- Webhook handling
- Credits table design

---

#### Project Management
**As a** Sarah the Interior Designer,
**I want to** see my previous conversions and organize them,
**So that** I can manage multiple client projects efficiently.

**Acceptance criteria:**
- Dashboard lists all user projects
- Sort by: date, name
- Rename project
- Delete project + outputs from storage
- Quick stats: "5 conversions this month"

**Out of scope:**
- Folders/tags (v1.2)
- Sharing projects (v1.5)
- Export history (future)

**Dependencies:**
- Dashboard page layout
- CRUD operations on projects
- Storage cleanup on delete

---

### P2: Polish & education (sprint 3)

#### Error Recovery
**As a** Jenny the Homeowner,
**I want to** understand why my plan didn't convert,
**So that** I can fix it and try again.

**Acceptance criteria:**
- Detailed error messages (not "Error 422")
- Suggest fixes: "Try a cleaner scan" / "PDF might be corrupted"
- Option to re-upload
- Error logged for support follow-up

**Out of scope:**
- Automatic retry

**Dependencies:**
- Error classification logic in Python processor
- Error message UI

---

#### Help & Onboarding
**As a** Jenny the Homeowner,
**I want to** understand what file format to upload,
**So that** I don't waste time with unsupported plans.

**Acceptance criteria:**
- Landing page: quick tips (PDF/PNG, landscape orientation, clean scan)
- Upload page: "Need help?" → link to guide
- Success page: "What's next?" → download options
- In-app tooltips for unfamiliar terms

**Out of scope:**
- Video tutorials (v1.5)
- Live chat support (v2.0)

**Dependencies:**
- Content review (CEO)
- Copywriting (clear, brief)

---

### P3: Future backlog (post-launch)

- OBJ export format support
- Batch conversion (Marcus bulk feature)
- Multi-storey automatic detection
- Wall height customization UI
- Door/window cutouts
- Furniture library
- Sharing links (read-only viewer)
- API for integrations
- Subscription pricing tiers
- Usage analytics dashboard
- White-label option (for architects to rebrand)

### MVP Prioritization Summary

**Must have (P0):**
- Upload flow (drag-drop, validation)
- Basic 3D conversion
- 3D viewer (orbit + walk modes)
- Download GLB
- Simple payment (Stripe Checkout)

**Should have (P1):**
- Scale detection warning
- Project dashboard
- Credits system

**Nice to have (P2):**
- Error messages
- Help/tips
- Project organization

**Out of scope:**
- OBJ format
- Batch processing
- Advanced analytics
- Multi-storey
- Realistic rendering

## Definition of Done

- [ ] All acceptance criteria pass
- [ ] Code reviewed
- [ ] Tests written and passing
- [ ] Accessible (if UI)
- [ ] Documented (if complex)
