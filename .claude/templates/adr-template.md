# Architecture Decision Record (ADR)

**Title:** [Decision title - what choice are we making?]

**Date:** [YYYY-MM-DD]

**Status:** Proposed / Accepted / Superseded by [ADR #X] / Rejected

**Stakeholders:** [Names/roles of decision makers]

---

## Problem Statement

[What problem are we trying to solve? Why does it matter?]

[Include context: constraints, tradeoffs, non-goals]

---

## Considered Options

### Option 1: [Name]

**Description:** [What is this approach?]

**Pros:**
- [Advantage 1]
- [Advantage 2]

**Cons:**
- [Disadvantage 1]
- [Disadvantage 2]

**Cost/Complexity:** [Estimated effort, infrastructure needed]

**Risk:** [What could go wrong?]

---

### Option 2: [Name]

**Description:** [What is this approach?]

**Pros:**
- [Advantage 1]
- [Advantage 2]

**Cons:**
- [Disadvantage 1]
- [Disadvantage 2]

**Cost/Complexity:** [Estimated effort, infrastructure needed]

**Risk:** [What could go wrong?]

---

### Option 3: [Name]

**Description:** [What is this approach?]

**Pros:**
- [Advantage 1]
- [Advantage 2]

**Cons:**
- [Disadvantage 1]
- [Disadvantage 2]

**Cost/Complexity:** [Estimated effort, infrastructure needed]

**Risk:** [What could go wrong?]

---

## Decision

**We choose Option [#]: [Name]**

### Justification

[Explain why this option wins. Address the tradeoffs.]

### PlanPop 3D Specific Rationale

[How does this decision align with PlanPop 3D's constraints?]
- [Performance constraint impact]
- [Scaling consideration]
- [Cost implication]
- [User experience impact]
- [Maintenance burden]

---

## Consequences

### Benefits
- [Benefit 1]
- [Benefit 2]

### Risks & Mitigations

| Risk | Likelihood | Impact | Mitigation |
|------|-----------|--------|-----------|
| [Risk 1] | High/Med/Low | High/Med/Low | [How we'll manage it] |
| [Risk 2] | High/Med/Low | High/Med/Low | [How we'll manage it] |

### Implementation Plan

1. [Phase 1: Prep/setup]
2. [Phase 2: Build/integrate]
3. [Phase 3: Test/validate]
4. [Phase 4: Deploy/monitor]

---

## Rollback Plan

If this decision causes problems, we can:
1. [Rollback step 1]
2. [Rollback step 2]

**Rollback timeline:** [How quickly can we revert?]

---

## Review & Approval

| Role | Name | Approved | Date |
|------|------|----------|------|
| Tech Lead | [Name] | [ ] | [Date] |
| Product | [Name] | [ ] | [Date] |
| [Role] | [Name] | [ ] | [Date] |

---

## Related ADRs

- [ADR #X] - [Related decision]
- [ADR #Y] - [Related decision]

---

---

## EXAMPLE: PyMuPDF for PDF Parsing

**Title:** Use PyMuPDF for vector PDF line extraction

**Date:** 2024-02-15

**Status:** Accepted

**Stakeholders:** Tom (Tech Lead), Priya (Processor Owner)

---

## Problem Statement

PlanPop 3D needs to extract wall geometry from floor plan PDFs. Most plans come as:
1. **Vector PDFs** from CAD software (SketchUp, AutoCAD) - actual line paths
2. **Raster PDFs** from scanned/photographed plans - images embedded in PDF

Current approach (PyPDF2) only extracts text and can't get line geometry. We need a library that can:
- Read vector PDF paths (wall lines with exact coordinates)
- Distinguish between walls, dimensions, text
- Handle both vector and raster PDFs
- Be fast enough for real-time processing (< 30 seconds)
- Have good Python ecosystem (production-ready, maintained)

---

## Considered Options

### Option 1: PyMuPDF (fitz)

**Description:** Industry-standard PDF library with low-level page content access. Can extract paths, images, and text with coordinate precision.

**Pros:**
- Native C implementation (very fast - processes 100MB PDFs in seconds)
- Excellent coordinate accuracy for vector paths
- Both vector AND raster support
- Active maintenance, widely used in production
- Good Python bindings
- Can detect rotation, handle compressed PDFs

**Cons:**
- Slightly larger dependency size
- AGPL license (but we can use for backend processing - not shipping to user)
- Steeper learning curve for path extraction

**Cost/Complexity:** Medium - need to learn path extraction API
**Risk:** Low - widely proven in production PDF processing

---

### Option 2: pdfplumber

**Description:** Simpler PDF library built on PyPDF2/pdfminer. Good for tables/structured data.

**Pros:**
- Simpler API, good documentation
- Fast for text extraction
- MIT license (simpler licensing)

**Cons:**
- Designed for text/tables, not vector geometry
- Can't reliably extract line paths from CAD PDFs
- Slow on large files (100MB PDFs take 10+ seconds)
- Limited raster handling

**Cost/Complexity:** Low - simple to implement
**Risk:** High - likely won't work for vector PDFs (our main use case)

---

### Option 3: poppler (Python binding)

**Description:** Full PDF rendering engine, originally from Foxit. Offers deep PDF manipulation.

**Pros:**
- Renders PDFs accurately
- Can extract vector graphics
- Very mature (used in many Linux distros)

**Cons:**
- Requires C/C++ compilation (deployment complexity)
- Slower than PyMuPDF for our use case
- Harder to install/maintain in Docker
- Older, less actively maintained

**Cost/Complexity:** High - deployment complexity
**Risk:** Medium - platform-specific build issues possible

---

## Decision

**We choose Option 1: PyMuPDF (fitz)**

### Justification

PyMuPDF is the clear winner because:

1. **Vector PDF support** - Can extract line paths with pixel-perfect coordinates, essential for CAD-export floor plans
2. **Performance** - C implementation handles large files faster than pure Python alternatives
3. **Production-proven** - Used in enterprise document processing, actively maintained
4. **Both formats** - Handles vector AND raster PDFs (our scope includes both)

The AGPL license is not a concern since this is backend processing - we're not shipping the library to users.

### PlanPop 3D Specific Rationale

- **Conversion speed:** PyMuPDF can extract walls from a 20MB PDF in 2-3 seconds, leaving 27+ seconds for geometry detection and mesh generation (under our 30-second budget)
- **User experience:** Fast parsing means users see "Processing..." for seconds, not minutes
- **CAD support:** Professional builders use CAD exports - PyMuPDF handles these reliably
- **Fallback quality:** For scanned PDFs, can also use OpenCV on extracted images - PyMuPDF provides the image data
- **Cost:** No additional service costs, runs in existing Python processor
- **Accuracy:** Exact coordinate extraction means wall angles/intersections are precise

---

## Consequences

### Benefits
- Can reliably parse floor plans from CAD exports
- Fast enough for real-time conversion
- Single library handles both vector and raster inputs
- Future-proof for PDF format changes (active project)

### Risks & Mitigations

| Risk | Likelihood | Impact | Mitigation |
|------|-----------|--------|-----------|
| Corruption of scanned PDFs with unusual compression | Low | Medium | Fall back to image extraction if path extraction fails |
| AGPL compliance concern if licensing changes | Low | High | Review license annually, evaluate alternatives if needed |
| Performance degrades with 100+ MB files | Medium | Medium | Add file size validation, compress PDFs client-side if large |
| Version incompatibility on different OSes | Low | Medium | Pin version in requirements.txt, test in Docker |

### Implementation Plan

1. **Phase 1 (Week 1):** Spike - test PyMuPDF path extraction on sample PDFs (vector CAD, scanned)
2. **Phase 2 (Week 2):** Integrate into processor, extract wall lines into normalized format
3. **Phase 3 (Week 3):** Test with diverse floor plans, measure performance
4. **Phase 4 (Week 4):** Deploy and monitor in production

---

## Rollback Plan

If PyMuPDF causes issues:
1. Revert to basic OpenCV image processing for all PDFs (slower, less accurate)
2. Show user warning "Complex PDF - conversion may be less accurate"
3. Evaluate pdfplumber as temporary fallback for simpler plans

**Rollback timeline:** Can revert in < 1 hour if needed; should take 2-3 days to implement fallback.

---

## Review & Approval

| Role | Name | Approved | Date |
|------|------|----------|------|
| Tech Lead | Tom | [X] | 2024-02-15 |
| Processor Owner | Priya | [X] | 2024-02-15 |

---

## Related ADRs

- ADR #3 - Use OpenCV for raster PDF wall detection (complements this decision)
- ADR #5 - Mesh generation approach with trimesh
