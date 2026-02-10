# Release Workflow

A release is shipping a version of PlanPop 3D that users can access. Major releases include new features, minor releases include bug fixes and improvements.

---

## Pre-release phase: Planning & preparation (1 day)

### 1. Determine release scope
- [ ] What features are included? (Link to merged PRs)
- [ ] What bugs are fixed?
- [ ] What's the release version? (Semantic versioning: major.minor.patch)
- [ ] Is it a major/minor/patch release?
- [ ] What's the release notes summary?

### 2. Create release checklist
- [ ] List all PRs merged since last release
- [ ] Note any breaking changes
- [ ] Note any environment variable changes needed
- [ ] Note any database migrations needed
- [ ] Note any deployment steps special

### 3. Prepare release branch
- [ ] Create `release/v1.2.3` branch from main
- [ ] Update version in `package.json` and `pyproject.toml`
- [ ] Create CHANGELOG entry summarizing release
- [ ] Commit with message: `chore: bump version to v1.2.3`

### 4. Notify team
- [ ] Post in team chat: "Release v1.2.3 starting today"
- [ ] No new merges to main after this point (optional, depending on workflow)
- [ ] Tag anyone who needs to be aware

---

## QA phase: Testing & validation (1-2 days)

### 1. Deploy to staging environment
- [ ] Pull latest release branch
- [ ] Update staging environment variables if needed
- [ ] Run database migrations on staging
- [ ] Restart Python processor (if changes)
- [ ] Deploy Next.js app to staging

### 2. Smoke test critical flows

#### Upload & conversion flow
- [ ] Upload vector PDF (CAD export) → Verify 3D generates
- [ ] Upload raster PDF (scanned) → Verify 3D generates
- [ ] Upload poor quality scan → Verify helpful error or fallback
- [ ] Upload oversized file (> 20MB) → Verify rejected with helpful message
- [ ] Upload unsupported format → Verify rejected

#### Viewer flow
- [ ] Load generated 3D model
- [ ] Orbit mode: rotate, zoom, pan
- [ ] Walk-through mode: navigate with keyboard, mouse look
- [ ] Check FPS (should be 60+)
- [ ] Test on mobile browser

#### Export flow
- [ ] Download GLB format → Verify file valid
- [ ] Download OBJ format → Verify file valid
- [ ] Download without credits → Verify payment prompt

#### Payment flow (staging mode only)
- [ ] Purchase credits with Stripe test card (4242 4242 4242 4242)
- [ ] Verify credits added to account
- [ ] Verify user can download after payment

#### User flows for each persona
- [ ] **Dave (builder):** Upload → view 3D → show to imaginary client → download
- [ ] **Sarah (designer):** Upload scanned plan → walk-through → check room layout
- [ ] **Marcus (PM):** Create project → upload → preview → no interaction (just viewing)
- [ ] **Jenny (homeowner):** Upload kitchen plan → see 3D → understand space

### 3. Performance testing

#### Conversion performance
- [ ] Small file (< 1MB): conversion in < 5 seconds
- [ ] Medium file (1-5MB): conversion in < 15 seconds
- [ ] Large file (5-20MB): conversion in < 25 seconds
- [ ] All within 30 second budget

#### Viewer performance
- [ ] Orbit mode: 60 FPS maintained
- [ ] Walk-through mode: 60 FPS maintained
- [ ] Large models (100k+ polygons): FPS acceptable
- [ ] Mobile browser (low-end device): FPS acceptable
- [ ] No memory leaks (DevTools heap snapshot before/after)

### 4. Security testing
- [ ] Login/logout works
- [ ] Can't access other users' projects
- [ ] File upload validation working
- [ ] API authentication checks present
- [ ] No secrets in logs or errors

### 5. Browser compatibility
- [ ] Chrome (latest)
- [ ] Firefox (latest)
- [ ] Safari (latest)
- [ ] Edge (latest)
- [ ] Mobile Safari (iOS)
- [ ] Chrome Mobile (Android)

### 6. Accessibility testing
- [ ] Keyboard navigation works
- [ ] All buttons/inputs have labels
- [ ] Focus indicators visible
- [ ] Screen reader can read page (Accessibility Insights or similar)

### 7. Sign off
- [ ] QA: "Staging environment tested and approved"
- [ ] Team: "No issues found, ready for production"
- [ ] Manager: "Business sign-off to release"

---

## Deployment phase: Go live! (1-2 hours)

### Pre-deployment checklist
- [ ] Staging tested and approved
- [ ] All tests passing in CI
- [ ] Database migrations tested
- [ ] Environment variables ready for production
- [ ] Rollback plan documented
- [ ] Team ready to monitor
- [ ] Slack channel #planpop-ops set up to post updates

### 1. Deploy to production

#### Option A: Blue-green deployment (safest)
- [ ] Spin up production-like environment with new code ("green")
- [ ] Run smoke tests on green
- [ ] Switch traffic from blue to green
- [ ] Keep blue running for quick rollback

#### Option B: Canary deployment (gradual)
- [ ] Deploy to 10% of users first
- [ ] Monitor error rate for 30 minutes
- [ ] If stable, increase to 50% of users
- [ ] Monitor for 30 minutes
- [ ] If stable, roll out to 100%

#### Option C: Direct deployment (fastest, riskier)
- [ ] Deploy directly to production
- [ ] Only use if changes are minimal/low-risk
- [ ] Have rollback ready

### 2. Deployment steps
- [ ] Update database (migrations)
- [ ] Restart Python processor
- [ ] Deploy Next.js app
- [ ] Verify health checks passing

### 3. Smoke test in production
- [ ] Upload vector PDF → 3D generates
- [ ] Upload raster PDF → 3D generates
- [ ] View 3D model
- [ ] Download GLB
- [ ] Check error logs (Sentry)

### 4. Monitor for issues
- [ ] Watch error rate (should be stable or lower)
- [ ] Watch conversion success rate (should be > 98%)
- [ ] Watch viewer loading time (should be < 30 seconds)
- [ ] Watch Stripe webhook failures (should be 0)
- [ ] Check server resources (CPU, memory, disk)

---

## Post-release phase: Monitor & verify (24 hours)

### 1. Health monitoring (continuous)
- [ ] Error rate stable or lower
- [ ] Conversion success rate > 98%
- [ ] No spike in failed payments
- [ ] Viewer performance stable
- [ ] Server resources normal

### 2. User feedback
- [ ] Monitor support tickets for new issues
- [ ] Check analytics for new behavior changes
- [ ] Follow up with pilot users if any

### 3. Publish release
- [ ] Tag commit: `git tag v1.2.3`
- [ ] Push tag: `git push origin v1.2.3`
- [ ] Create GitHub release with notes
- [ ] Post announcement in team chat
- [ ] Update status page if available

### 4. Create release notes
Release notes should include:

```markdown
# PlanPop 3D v1.2.3

## New Features
- [Feature 1] - Brief description
- [Feature 2] - Brief description

## Improvements
- [Improvement 1] - What's better
- [Improvement 2] - What's better

## Bug Fixes
- Fixed [bug 1] - Description of fix
- Fixed [bug 2] - Description of fix

## Performance
- Conversion time reduced by 15%
- Viewer FPS improved to 60 on most devices

## Known Issues
- [Known issue 1] - Will be fixed in next release
- [Known issue 2] - Workaround available

## Upgrade Notes
- No breaking changes
- No special setup needed
- All users get update automatically
```

### 5. Sign-off
- [ ] Release notes published
- [ ] Team notified of live release
- [ ] Monitoring in place for 24 hours

---

## Rollback procedures

If production is broken and needs to be reverted:

### 1. Assess the damage
- [ ] What's broken? (Conversion failing? Viewer not loading? Payment broken?)
- [ ] How many users affected? (All or subset?)
- [ ] Is there a workaround?
- [ ] Should we rollback immediately or try a quick fix?

### 2. Decide: Rollback or hotfix?
- **Rollback if:** Widespread failure, unknown cause, need time to investigate
- **Hotfix if:** Isolated issue, known fix, can deploy in < 30 minutes

### 3. Execute rollback
```bash
# If using git tags
git checkout v1.2.2  # Previous version
git push origin main --force-with-lease  # CAREFUL with this!

# If database migration broke
# - Revert migration
# - Restart services
# - Verify health checks passing

# Verify health:
# - Check error rate (should be stable)
# - Run smoke tests
# - Monitor for 30 minutes
```

### 4. Communicate
- [ ] Post in #planpop-ops: "Rolled back to v1.2.2 due to [reason]"
- [ ] Notify affected users if critical
- [ ] Estimate when fixed version will roll out

### 5. Investigate what went wrong
- [ ] What was missed in staging?
- [ ] How do we prevent this next time?
- [ ] Update testing procedures
- [ ] Document for post-mortem

---

## Release checklist by area

### Frontend changes
- [ ] All components render correctly
- [ ] All routes accessible
- [ ] Forms validate correctly
- [ ] Upload works
- [ ] Download works
- [ ] No console errors or warnings
- [ ] Responsive on mobile/tablet
- [ ] Accessibility checks passed

### Backend/API changes
- [ ] All endpoints respond correctly
- [ ] Authentication working
- [ ] Authorization correct (user isolation)
- [ ] Rate limiting working
- [ ] Error messages helpful

### Python processor changes
- [ ] Tests passing
- [ ] Performance acceptable (< 30 sec)
- [ ] Works with vector PDFs
- [ ] Works with raster PDFs
- [ ] Error handling graceful

### Database changes
- [ ] Migration tested
- [ ] Data integrity maintained
- [ ] Queries still efficient
- [ ] RLS policies correct
- [ ] No data loss

### Payment changes
- [ ] Stripe webhook working
- [ ] Credits properly added
- [ ] Stripe test mode verified
- [ ] No double-charging possible
- [ ] Error handling for failed charges

### Third-party integrations
- [ ] Supabase auth working
- [ ] Inngest jobs processing
- [ ] Sentry capturing errors
- [ ] PostHog analytics tracking
- [ ] Resend email sending (if applicable)

---

## Example: Releasing v1.3.0

**Scope:** Walk-through viewer mode + bug fixes

**Timeline:**
- Day 1 (prep): Update version, test in staging
- Day 2 (QA): Smoke tests, performance validation
- Day 3 (deploy): Early morning deployment, monitor 24 hours

**Risks:**
- Walk-through controls complex - ensure FPS maintained
- New camera system - test in all browsers

**Rollback plan:**
- If FPS drops below 60 → revert viewer code only
- If controls broken → revert walk-through feature only
- Full rollback takes < 30 minutes

**Sign-off:**
- QA: "Walk-through tested in orbit and walk modes, 60 FPS maintained"
- PM: "Feature complete and meets acceptance criteria"
- CTO: "Security review passed, ready to ship"
