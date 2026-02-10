# Code Examples

Reference implementations for PlanPop 3D specific patterns.

## Contents

| Example | Purpose |
|---------|---------|
| `example-upload-api.md` | File upload API route with validation and storage |
| `example-conversion-job.md` | Inngest background job for floor plan conversion |
| `example-viewer-component.md` | React 3D viewer component with Three.js integration |
| `api-route-pattern.ts` | Standard API route template with auth, validation |
| `service-function-pattern.ts` | Service layer function template |
| `react-server-component.tsx` | Server component template with data fetching |
| `react-client-component.tsx` | Client component template with state |
| `test-pattern.test.ts` | Unit test template with mocking |

## PlanPop 3D specific examples

Start with these when implementing conversion pipeline features:

1. **`example-upload-api.md`** - Handle user floor plan uploads
2. **`example-conversion-job.md`** - Process uploads asynchronously
3. **`example-viewer-component.md`** - Display 3D models to users

## General patterns

Use these for standard application features:

- API routes: `api-route-pattern.ts`
- Business logic: `service-function-pattern.ts`
- Server rendering: `react-server-component.tsx`
- Interactivity: `react-client-component.tsx`
- Testing: `test-pattern.test.ts`

## Usage

1. Find the pattern matching your task
2. Copy the example file
3. Adapt field names, types, and logic to your feature
4. Keep auth, validation, and error handling patterns from examples
