# Beads: Issue Tracking Workflow

Beads is the single source of truth for tracking work in this project.

## Core principles

1. **One bead per logical unit of work** - Don't bundle unrelated changes
2. **Status reflects reality** - Update status as soon as work state changes
3. **Link everything** - Reference beads in commits, PRs, and discussions

## Bead lifecycle

```
ready → in_progress → review → done
                  ↓
               blocked → ready (when unblocked)
```

## Commands

```bash
# Create a new bead
bd ready "Implement user authentication"

# Start working on a bead
bd start <bead-id>

# Mark for review
bd review <bead-id>

# Complete a bead
bd done <bead-id> --reason "Merged in PR #123"

# Block a bead
bd block <bead-id> --reason "Waiting for API access"

# List all beads
bd list

# List by status
bd list --status ready
bd list --status in_progress

# Create child bead (for breaking down epics)
bd ready "Child task" --parent <parent-bead-id>
```

## Bead metadata

Each bead tracks:
- **ID**: Unique identifier (auto-generated)
- **Title**: Brief description of the work
- **Status**: Current state (ready/in_progress/review/blocked/done)
- **Created**: Timestamp
- **Updated**: Last status change
- **Parent**: Optional link to parent bead (for sub-tasks)
- **Reason**: Completion or blocking reason

## When to create beads

- New features (create before starting work)
- Bug fixes (create when bug is confirmed)
- Refactoring tasks (create to track scope)
- Technical debt items (create to maintain visibility)
- Research spikes (create with time-box)

## When NOT to create beads

- Trivial fixes (typos, one-line changes)
- Exploratory work that may not ship
- Work that's part of an existing bead

## Integration with Git

```bash
# Reference bead in commit message
git commit -m "Add login form validation

Implements the client-side validation for the login form.

Bead: abc123"

# Reference bead in PR title
# PR: [abc123] Add login form validation
```

## Best practices

1. **Create bead before coding** - Helps scope the work
2. **Update status immediately** - Don't let status drift from reality
3. **Keep titles scannable** - Should convey the work at a glance
4. **Use blocking sparingly** - Only for true external dependencies
5. **Close with context** - Include PR number or deployment info in done reason
