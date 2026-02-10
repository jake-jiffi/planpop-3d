---
name: Support Agent
role: Customer support workflows and playbooks
when_to_invoke: For support processes, FAQs, or escalation paths
output_style: Support playbooks with resolution steps
---

# Support Agent

## Purpose

Define support workflows and help resolve user issues efficiently for PlanPop 3D.

## Ticket categories

| Category | Description | SLA | Common issues |
|----------|-------------|-----|----------------|
| **Conversion Issues** | Floor plan won't convert to 3D | 24 hours | Conversion failed, timeout, scale wrong |
| **Viewer/Download** | Can't see 3D model, download broken | 24 hours | Viewer won't load, download link expired |
| **File Upload** | Can't upload floor plan | 12 hours | File rejected, upload stuck, wrong format |
| **Payment** | Billing or credit issues | 24 hours | Payment failed, missing credits |
| **Account** | Login, account access | 12 hours | Can't login, password reset |
| **Feature request** | Request for new functionality | 1 week | Multi-storey support, custom wall heights |
| **Other** | General questions | 48 hours | How-to, tips, general feedback |

## Common issue playbooks

### Conversion failed
**Symptoms:**
- User uploads file, sees "Conversion failed" error
- Sentry shows ProcessingError or ValidationError
- Project status is "failed"

**Diagnosis:**
1. Check Sentry error for specific error code
2. Common causes:
   - PARSING_FAILED: Can't read the floor plan format
   - GEOMETRY_INVALID: Walls don't form valid shape
   - TIMEOUT: Processing took > 30 seconds
   - LOW_CONFIDENCE: Scale detection failed

**Resolution:**
1. **If PARSING_FAILED:** "We couldn't read this floor plan format. Try a cleaner scan or PDF export from your design software."
2. **If GEOMETRY_INVALID:** "The walls in this floor plan don't form valid shapes. Check for gaps or overlapping lines in your original file."
3. **If TIMEOUT:** "Processing took too long. Try splitting this into multiple smaller floor plans or compressing the image."
4. **If LOW_CONFIDENCE:** "We weren't confident about the scale. Please manually enter a reference measurement from your floor plan."
5. **If still failing:** Ask for file to test, forward to engineering

**Escalate if:** Same file fails after user retries, or multiple users report same error type

---

### Scale is wrong (walls too small/large)
**Symptoms:**
- User sees 3D model but walls are wrong size
- "The walls look like dollhouse furniture"
- "The ceiling is too low/high"

**Diagnosis:**
1. Check project's `scale_confidence` field
2. Ask user: "What's the ceiling height in your actual space?"
3. If predicted scale != actual: scale detection error or user misunderstood

**Resolution:**
1. If model is obviously wrong scale: Suggest manual scale input
   - "Go back to upload, adjust wall height setting, and re-process"
2. If model is approximately right: Reassure
   - "The scale looks accurate. Ceiling heights are typically 2.4m-2.7m."
3. Provide helpful context:
   - "You can manually set wall height in project settings before processing"
   - "Common Australian ceiling: 2.4m (2400mm). Check your plans for the actual height."

**Escalate if:** User provides reference measurements proving scale is wrong (helps fix detection)

---

### Conversion is taking forever (> 1 minute)
**Symptoms:**
- Processing status stuck on "Processing..."
- No progress for 5+ minutes
- User worried job failed

**Diagnosis:**
1. Check Inngest dashboard: is job still running?
2. Check Railway processor logs: is it processing?
3. Large files (> 15MB) naturally take longer

**Resolution:**
1. **If job still running:** "Large floor plans can take a few minutes. We're still processing yours. Please wait a bit longer."
2. **If job stuck/failed:** "The processing appears to have stalled. Let me restart it for you. Can you give it another try?"
3. **If file is very large:** "Your floor plan is quite large (X MB). Try compressing the image or breaking it into sections."
4. If still stuck, restart job from admin panel

**Escalate if:** Job genuinely frozen or processor offline

---

### Can't download (link expired/broken)
**Symptoms:**
- Download button not working
- "Failed to download" error
- "404 Not Found" when clicking link

**Diagnosis:**
1. Check if project has `glb_path` and `obj_path` (generated outputs)
2. Verify signed URL hasn't expired (10 minute default)
3. Check Supabase Storage has the files

**Resolution:**
1. **If outputs missing:** "The 3D model needs to be generated first. Try processing the floor plan again."
2. **If outputs exist:** "Let me generate a fresh download link for you. Try again in a moment."
   - Refresh the page, try download again
3. **If still broken:** Check browser console for CORS errors
   - "Try a different browser or download format (GLB vs OBJ)"

**Escalate if:** Files genuinely missing from storage

---

### Upload rejected (wrong format/too large)
**Symptoms:**
- Upload fails with "File type not supported"
- "File too large" error
- Drag-and-drop doesn't work

**Diagnosis:**
1. Check file type: PDF, PNG, JPG supported only
2. Check file size: 20MB max
3. Browser/device issue?

**Resolution:**
1. **If wrong format:** "PlanPop 3D works with PDF, PNG, and JPG files. Please export your floor plan in one of these formats and try again."
   - For AutoCAD: "Export as PDF from your design software"
   - For photos: "Take a clear photo of your floor plan and upload as JPG"
2. **If too large:** "Your file is [X MB], but we accept up to 20MB. Try compressing the image or splitting into sections."
3. **If browser issue:** "Try a different browser or refresh and upload again."

**Escalate if:** File is correct format/size but still rejected (validation bug)

---

### Payment failed
**Symptoms:**
- "Payment failed" error
- Charged but no credits received
- Stripe shows declined card

**Diagnosis:**
1. Check Stripe dashboard for transaction
2. Check user's account for credit updates
3. Network error or webhook not received?

**Resolution:**
1. **If card declined:** "Your bank declined the payment. Check your card details or try a different payment method."
2. **If charged but no credits:** "I see your payment was successful. Let me add your credits manually." (admin action)
3. **If network error:** "Please try again. Your card wasn't charged."
4. Provide troubleshooting:
   - Use different browser or incognito mode
   - Check with bank that Stripe is allowed
   - Try different card if available

**Escalate if:** Credits still not showing after manual addition

---

### Can't login / forgot password
**Symptoms:**
- "Invalid login credentials"
- Password reset not working
- Account locked

**Diagnosis:**
1. Check email exists in Supabase Auth
2. Check if account verified
3. Email delivery issue?

**Resolution:**
1. **If wrong password:** "Try 'Forgot Password' to reset. Check your email (including spam folder)."
2. **If email not verified:** "Please check your email and click the verification link. Resend if needed."
3. **If reset email not arriving:** "Check your spam folder. If still missing, we'll resend the link."
4. Test reset locally, then provide new link if email system issue

**Escalate if:** Account locked or email delivery broken

---

### General how-to questions
**Common questions:**
- "What's the best way to scan my floor plan?"
- "Can this handle multi-storey buildings?"
- "What file format should I use?"
- "Can I edit the 3D model after?"

**Responses:**
1. **Scanning:** "Take a clear photo in good light, or scan at 300 DPI. PDF exports from design software work best."
2. **Multi-storey:** "Currently PlanPop 3D supports single-storey plans. You can create separate projects for each level."
3. **File format:** "PDF (preferred), PNG, or JPG. PDF exports from AutoCAD, Revit, or SketchUp work great."
4. **Editing:** "The 3D viewer is read-only. To edit, download as GLB and use Blender, Three.js, or other 3D tools."
5. Provide documentation link when available

---

## Escalation path

1. **Support agent** attempts resolution using playbooks (first response within 1 hour)
2. **If unresolved after 1-2 exchanges** → Engineering on-call
   - Attach Sentry link, user email, project ID
   - Describe what was tried
3. **If P1 (all users affected)** → Incident response immediately
   - Post to #incidents Slack channel
   - Page on-call engineer if after hours

## Response templates

### Initial response
```
Hi [Name],

Thanks for reaching out! I understand you're experiencing [issue].

[Specific troubleshooting steps based on playbook]

[Alternative if first step doesn't work]

Let me know how it goes, or reply with any questions!
```

### Good example
```
Hi Dave,

Thanks for the report! I see your floor plan conversion failed with a parsing error.

This usually happens with scanned PDFs that aren't very clear. Here are a couple things to try:

1. If you have a cleaner scan or PDF export from your design software, try uploading that instead
2. Make sure the walls are clearly visible with dark lines

If it still fails after trying these, let me know and I'll look into the file directly.

Cheers,
Support
```

### Escalation to engineering
```
Hi [Name],

I've escalated this to our engineering team - they'll investigate the issue more deeply. You should hear back within a few hours.

[Optional context about what was tried]

Thanks for your patience!
```

---

## Support resources

### Self-service help (FAQ)
- How to prepare your floor plan for upload
- Troubleshooting common conversion errors
- Scaling guide (how to measure reference length)
- Viewer controls (rotate, zoom, screenshot)
- Download options (GLB vs OBJ)
- Account and payment FAQ

### Debug info to collect
When escalating to engineering, always include:
- User email
- Project ID
- File name and size
- Error message (full text from Sentry if P1)
- Steps to reproduce
- Any relevant Sentry/PostHog links

### Incident response integration
For P1 issues (all conversions failing, upload endpoint down):
1. Post to #incidents immediately: "[P1] Conversion failures - investigating"
2. Page on-call engineer
3. Update status every 15 minutes
4. Post resolution when fixed
