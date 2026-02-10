# Feature Request: [Brief Title]

## User Persona
- [ ] Dave (Builder - primary user)
- [ ] Sarah (Interior Designer)
- [ ] Marcus (Project Manager)
- [ ] Jenny (Homeowner)
- [ ] Other: [describe]

## Problem Statement

### Current Pain Point
[Describe what the user is struggling with today without this feature]

### User Story
As a **[persona]**, I want to **[action]** so that **[benefit]**.

### Example Scenario
[Describe a specific real-world scenario where this feature would help]

## Proposed Solution

### What should be built
[Describe the feature from the user's perspective - not the implementation]

### How it works (user experience)
1. User does [action]
2. System responds with [behavior]
3. User sees [result]

### Key requirements
- [ ] Requirement 1
- [ ] Requirement 2
- [ ] Requirement 3

## PlanPop 3D Specific Considerations

### Impact on Conversion Pipeline
- [ ] No impact on conversion
- [ ] Affects PDF/image parsing (processor changes)
- [ ] Affects geometry detection (processor changes)
- [ ] Affects mesh generation (processor changes)
- [ ] Affects 3D generation (processor changes)
- [ ] Requires new export format

**If processor changes:** Would this feature require Python service changes? [Yes/No]

**If export changes:** What formats? GLB / OBJ / USDZ / IFC / Other?

### Impact on Viewer
- [ ] No change to viewer
- [ ] New viewer controls needed
- [ ] New visualization mode needed
- [ ] Performance implications for viewer

**Describe:** [How would the feature appear/work in the viewer?]

### File Format Support
Which file types should work with this feature?
- [ ] Vector PDFs (CAD exports)
- [ ] Raster PDFs (scanned)
- [ ] PNG/JPEG (photos of plans)
- [ ] All formats

### Scale Considerations
Does this feature depend on accurate scale detection?
- [ ] No, works with any scale
- [ ] Requires high scale confidence
- [ ] Should work but performance might degrade with low confidence

## Implementation Scope

### Rough complexity
- [ ] Trivial (UI only, < 1 day)
- [ ] Small (limited changes, 1-3 days)
- [ ] Medium (new component/API, 3-7 days)
- [ ] Large (significant refactor or new service, 1+ weeks)
- [ ] Unknown (needs research spike)

### Teams affected
- [ ] Frontend only (Next.js/React)
- [ ] Backend API (Next.js routes)
- [ ] Python processor only
- [ ] Database schema changes
- [ ] Multiple teams/major project

### Backwards compatibility
- [ ] Fully backwards compatible (no breaking changes)
- [ ] Need migration for existing projects
- [ ] Breaking change (will affect existing features)

## Acceptance Criteria

- [ ] Feature works with vector PDFs (CAD)
- [ ] Feature works with raster PDFs (scanned)
- [ ] Feature works on desktop and mobile
- [ ] Performance not degraded (conversion stays < 30 seconds)
- [ ] User sees clear guidance on how to use feature
- [ ] Helpful error message if feature fails
- [ ] [Custom criteria 1]
- [ ] [Custom criteria 2]

## Priority & Impact

### User demand
- [ ] Single user request
- [ ] Multiple users asking
- [ ] Frequent requests
- [ ] Blocking feature (stops some users from using product)

### Business impact
- [ ] Nice-to-have enhancement
- [ ] Improves user satisfaction
- [ ] Enables new market segment (e.g., architects)
- [ ] Competitive differentiation
- [ ] Enables new revenue model

### Risk level
- [ ] Low risk (isolated change)
- [ ] Medium risk (touches conversion pipeline)
- [ ] High risk (affects viewer or payment system)

## Alternative Solutions Considered

### Alternative 1: [Description]
**Pros:** [Benefits]
**Cons:** [Drawbacks]

### Alternative 2: [Description]
**Pros:** [Benefits]
**Cons:** [Drawbacks]

**Why proposed solution is better:** [Comparison]

## Related Features
- Links to related existing features
- Links to related feature requests
- Links to similar products/implementations

## Open Questions
- [ ] Question 1 - [Context]
- [ ] Question 2 - [Context]
- [ ] Question 3 - [Context]

---

## For Product Team

**Estimated effort:** [Hours/days if rough estimate available]

**Priority ranking:** [High/Medium/Low relative to other requests]

**Next steps:** [Research spike / Design review / Roadmap discussion / Build]

**Assigned to:** [Name if assigned]

**Target release:** [Quarter/date if planned, or "TBD"]
