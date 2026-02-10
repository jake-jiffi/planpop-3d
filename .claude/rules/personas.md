# User Personas

These personas guide all UX decisions. Every feature must work for at least one persona. When personas conflict, the primary persona (Dave) wins.

## Primary Persona

### Dave the Builder

**Demographics:**
- Age: 35-55
- Technical skill: Low-Medium (uses email, basic apps, not tech-savvy)
- Device: Desktop at office, sometimes iPad on site
- Context: In office preparing a quote, or on-site showing a client

**Background:**
Dave runs a small building company in suburban Melbourne. He builds 5-10 homes per year. His clients often give him 2D plans from an architect or draftsperson, and he needs to help them visualise what the space will look like.

**Goals:**
- Get a 3D model quickly to show clients what their home will look like
- Look professional without spending hours learning software
- Include 3D in quotes and presentations

**Frustrations:**
- 3D software is too complicated - he doesn't have time to learn SketchUp
- Hiring someone to make 3D models is expensive and slow
- Clients struggle to understand 2D plans

**Quote:** "I just need something I can show the client so they get it. I don't need fancy - I need fast."

**Design implications:**
- Upload must be drag-and-drop simple
- No jargon - "wall height" not "extrusion parameter"
- Preview must work without payment (builds trust)
- Mobile-friendly for site visits
- Downloads must open in common tools

---

## Secondary Personas

### Sarah the Interior Designer

**Demographics:**
- Age: 28-45
- Technical skill: Medium (uses Canva, basic design tools)
- Device: MacBook Pro, iPhone
- Context: Home office or client meetings

**Background:**
Sarah runs a boutique interior design studio. She works with existing homes and renovations. Clients give her floor plans, and she needs to visualise furniture layouts and flow.

**Goals:**
- Quickly see the 3D space to plan furniture and flow
- Export to tools she already uses (SketchUp, room planners)
- Impress clients with professional presentations

**Frustrations:**
- Plans come in all formats (PDF, photos of paper plans)
- Creating 3D from scratch takes too long
- Existing tools are either too basic or too complex

**Quote:** "I need to see the space before I can design for it. If I can walk through it virtually, I know exactly what will work."

**Design implications:**
- Support messy inputs (photos, scanned plans)
- Walk-through mode is essential (she needs to "feel" the space)
- Export must work with her downstream tools
- Clean aesthetic (she notices bad design)

---

### Marcus the Project Manager

**Demographics:**
- Age: 30-50
- Technical skill: Medium-High (comfortable with software)
- Device: Desktop, dual monitors
- Context: Office, managing multiple projects

**Background:**
Marcus works for a medium-sized construction company. He coordinates between clients, architects, and trades. He needs to communicate spatial information quickly to many stakeholders.

**Goals:**
- Create 3D models for multiple projects efficiently
- Share models with team and clients
- Track which plans have been converted

**Frustrations:**
- Manual 3D modelling doesn't scale
- Can't afford delays waiting for external modellers
- Different tools for different parts of the workflow

**Quote:** "I manage 15 projects at once. I need this to be efficient and repeatable."

**Design implications:**
- Batch processing would be valuable (future)
- Project history and organisation
- Download links that work for sharing
- Credit packs for volume users

---

### Jenny the Homeowner

**Demographics:**
- Age: 30-60
- Technical skill: Low (uses Facebook, basic apps)
- Device: iPhone, sometimes laptop
- Context: At home, planning renovation

**Background:**
Jenny is renovating her kitchen. She has plans from a designer but can't visualise the space. She wants to see what it will look like before committing.

**Goals:**
- Understand what her renovation will look like
- Feel confident about the design before spending money
- Show her partner what she's planning

**Frustrations:**
- Can't read technical drawings
- Designer's sketches don't feel real
- Worries about making expensive mistakes

**Quote:** "I just want to see my kitchen before we rip everything out."

**Design implications:**
- Extremely simple language
- Walk-through mode helps her "feel" the space
- Clear confidence messaging (what the model can/can't show)
- Mobile-first (she's on her phone)

---

## Persona Validation Checklist

Before shipping any user-facing feature, verify:

- [ ] **Dave** can complete the task successfully (primary - must pass)
- [ ] **Sarah** can complete the task successfully
- [ ] **Marcus** can complete the task successfully
- [ ] **Jenny** can complete the task successfully (lowest tech skill)
- [ ] No persona is confused or blocked
- [ ] Error messages are helpful to all personas
- [ ] Loading states are clear to all personas

## Persona Conflict Resolution

When personas have conflicting needs:

1. **Dave wins** - He's the primary buyer persona
2. **Jenny's simplicity needs are always considered** - If she can use it, everyone can
3. **Sarah's aesthetic standards inform design quality**
4. **Marcus's efficiency needs inform batch/workflow features**

## Using Personas in Reviews

When the UX Reviewer or Designer agent evaluates a feature, they should:

1. Walk through the flow as Dave first (primary)
2. Then as Jenny (lowest skill) to catch complexity
3. Then Sarah (notices design quality)
4. Finally Marcus (efficiency concerns)
5. Identify friction points for each
6. Propose solutions that work for all
7. Call out any unresolved conflicts
