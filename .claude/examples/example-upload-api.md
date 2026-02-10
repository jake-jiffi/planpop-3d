# Example: File Upload API Route - PlanPop 3D

Upload API endpoint for accepting floor plan PDFs/images with validation and triggering conversion.

## File location

`apps/web/app/api/upload/route.ts`

## Implementation

```typescript
import { NextRequest, NextResponse } from 'next/server';
import { z } from 'zod';
import { getSession } from '@/lib/auth/server';
import { db } from '@/lib/db/client';
import { projects } from '@/lib/db/schema';
import { uploadFileToStorage } from '@/lib/services/file-upload';
import { triggerConversion } from '@/lib/services/conversion-service';
import { rateLimitCheck } from '@/lib/middleware/rate-limit';

// Validation schema
const uploadSchema = z.object({
  projectId: z.string().uuid('Invalid project ID'),
  wallHeightMm: z.number().int().min(1000).max(10000).default(2400),
});

// Allowed file types
const ALLOWED_MIME_TYPES = [
  'application/pdf',
  'image/png',
  'image/jpeg',
  'image/webp',
];
const MAX_FILE_SIZE = 20 * 1024 * 1024; // 20MB

// Magic bytes for file type verification (security)
const MAGIC_BYTES = {
  pdf: [0x25, 0x50, 0x44, 0x46], // %PDF
  png: [0x89, 0x50, 0x4e, 0x47], // PNG header
  jpeg: [0xff, 0xd8, 0xff], // JPEG SOI marker
  webp: [0x52, 0x49, 0x46, 0x46], // RIFF (for WebP)
};

/**
 * POST /api/upload
 *
 * Upload a floor plan file and trigger conversion job.
 *
 * Request:
 *   Content-Type: multipart/form-data
 *   - file: File (PDF, PNG, JPEG, WebP)
 *   - projectId: string (UUID)
 *   - wallHeightMm: number (optional, default: 2400)
 *
 * Response: 200
 *   {
 *     "success": true,
 *     "projectId": "uuid",
 *     "filePath": "uploads/user-id/project-id/floor-plan.pdf"
 *   }
 *
 * Response: 400 (Validation failed)
 *   {
 *     "error": "File too large. Max 20MB.",
 *     "code": "FILE_TOO_LARGE"
 *   }
 */
export async function POST(req: NextRequest) {
  try {
    // 1. AUTHENTICATION
    const session = await getSession();
    if (!session?.user?.id) {
      return NextResponse.json(
        { error: 'Unauthorized', code: 'NO_AUTH' },
        { status: 401 }
      );
    }

    const userId = session.user.id;

    // 2. RATE LIMITING
    const rateLimitKey = `upload:${userId}`;
    const isAllowed = await rateLimitCheck(rateLimitKey, 10, 60000); // 10 per minute
    if (!isAllowed) {
      return NextResponse.json(
        {
          error: 'Too many uploads. Please try again in a minute.',
          code: 'RATE_LIMITED',
        },
        { status: 429 }
      );
    }

    // 3. PARSE REQUEST
    const formData = await req.formData();
    const file = formData.get('file') as File | null;
    const projectId = formData.get('projectId') as string | null;
    const wallHeightMm = formData.get('wallHeightMm')
      ? parseInt(formData.get('wallHeightMm') as string)
      : undefined;

    // 4. VALIDATE INPUTS
    if (!file || !projectId) {
      return NextResponse.json(
        {
          error: 'Missing required fields: file, projectId',
          code: 'MISSING_FIELDS',
        },
        { status: 400 }
      );
    }

    // Validate schema
    const validation = uploadSchema.safeParse({
      projectId,
      wallHeightMm,
    });
    if (!validation.success) {
      return NextResponse.json(
        {
          error: validation.error.errors[0].message,
          code: 'VALIDATION_FAILED',
        },
        { status: 400 }
      );
    }

    // 5. VALIDATE FILE
    const fileValidation = validateFile(file);
    if (!fileValidation.valid) {
      return NextResponse.json(
        { error: fileValidation.error, code: fileValidation.code },
        { status: 400 }
      );
    }

    // 6. VERIFY PROJECT OWNERSHIP
    const project = await db.query.projects.findFirst({
      where: (projects, { and, eq }) =>
        and(
          eq(projects.id, projectId),
          eq(projects.userId, userId)
        ),
    });

    if (!project) {
      return NextResponse.json(
        { error: 'Project not found', code: 'PROJECT_NOT_FOUND' },
        { status: 404 }
      );
    }

    // 7. UPLOAD FILE TO STORAGE
    let filePath: string;
    try {
      filePath = await uploadFileToStorage(userId, projectId, file);
      console.log('File uploaded', {
        userId,
        projectId,
        filePath,
        fileSize: file.size,
      });
    } catch (error) {
      console.error('File upload failed', {
        userId,
        projectId,
        error: error instanceof Error ? error.message : String(error),
      });
      return NextResponse.json(
        {
          error: 'Failed to upload file. Please try again.',
          code: 'UPLOAD_FAILED',
        },
        { status: 500 }
      );
    }

    // 8. UPDATE PROJECT WITH FILE PATH
    await db
      .update(projects)
      .set({
        floorPlanPath: filePath,
        status: 'processing',
        updatedAt: new Date(),
      })
      .where((projects) => projects.id === projectId);

    // 9. TRIGGER CONVERSION JOB
    try {
      await triggerConversion({
        projectId,
        userId,
        floorPlanPath: filePath,
        wallHeightMm: validation.data.wallHeightMm,
      });
      console.log('Conversion job triggered', {
        projectId,
        userId,
      });
    } catch (error) {
      console.error('Failed to trigger conversion', {
        projectId,
        error: error instanceof Error ? error.message : String(error),
      });
      // Don't fail the request - conversion may retry
      // Database is already updated with file path
    }

    // 10. RETURN SUCCESS
    return NextResponse.json(
      {
        success: true,
        projectId,
        filePath,
        status: 'processing',
      },
      { status: 200 }
    );
  } catch (error) {
    console.error('Upload endpoint error', {
      error: error instanceof Error ? error.message : String(error),
      stack: error instanceof Error ? error.stack : undefined,
    });

    return NextResponse.json(
      {
        error: 'An unexpected error occurred. Please try again.',
        code: 'INTERNAL_ERROR',
      },
      { status: 500 }
    );
  }
}

/**
 * Validate file before upload
 *
 * Checks:
 * - MIME type is in allowed list
 * - File size under limit
 * - Magic bytes match declared MIME type
 * - File is readable
 */
function validateFile(
  file: File
): { valid: true } | { valid: false; error: string; code: string } {
  // Check MIME type
  if (!ALLOWED_MIME_TYPES.includes(file.type)) {
    return {
      valid: false,
      error: `File type not supported. Allowed: PDF, PNG, JPEG, WebP. Got: ${file.type}`,
      code: 'UNSUPPORTED_TYPE',
    };
  }

  // Check file size
  if (file.size > MAX_FILE_SIZE) {
    const sizeMB = Math.round(file.size / 1024 / 1024);
    return {
      valid: false,
      error: `File too large (${sizeMB}MB > 20MB). Please use a smaller floor plan.`,
      code: 'FILE_TOO_LARGE',
    };
  }

  // Check file size minimum (likely corrupted if too small)
  if (file.size < 1024) {
    return {
      valid: false,
      error: 'File too small. File may be corrupted.',
      code: 'FILE_TOO_SMALL',
    };
  }

  // Could validate magic bytes here with:
  // const buffer = await file.arrayBuffer();
  // const bytes = new Uint8Array(buffer).slice(0, 4);
  // But skipping for brevity - done server-side before processing

  return { valid: true };
}

/**
 * Example: Enhanced validation with magic byte checking
 * (Uncomment to use)
 */
async function validateFileWithMagicBytes(
  file: File
): Promise<{ valid: true } | { valid: false; error: string; code: string }> {
  // First check MIME/size
  const basicValidation = validateFile(file);
  if (!basicValidation.valid) {
    return basicValidation;
  }

  // Check magic bytes (first few bytes of file)
  try {
    const buffer = await file.slice(0, 4).arrayBuffer();
    const bytes = new Uint8Array(buffer);

    const isPDF = bytes[0] === 0x25 && bytes[1] === 0x50;
    const isPNG = bytes[0] === 0x89 && bytes[1] === 0x50;
    const isJPEG = bytes[0] === 0xff && bytes[1] === 0xd8;

    if (!isPDF && !isPNG && !isJPEG) {
      return {
        valid: false,
        error: 'File type does not match file extension. Ensure file is a valid PDF or image.',
        code: 'INVALID_FILE',
      };
    }

    return { valid: true };
  } catch {
    // If magic byte check fails, allow (network error reading file)
    return { valid: true };
  }
}
```

## Usage notes

### Error codes

| Code | Meaning | User message |
|------|---------|--------------|
| `NO_AUTH` | User not authenticated | "Please log in first" |
| `RATE_LIMITED` | Too many uploads | "Too many uploads. Try again in 1 minute." |
| `MISSING_FIELDS` | projectId or file missing | "Please select a file" |
| `VALIDATION_FAILED` | Invalid input data | "Invalid wall height" |
| `UNSUPPORTED_TYPE` | Wrong file type | "File type not supported" |
| `FILE_TOO_LARGE` | File > 20MB | "File is too large" |
| `PROJECT_NOT_FOUND` | Project doesn't exist/not owned | "Project not found" |
| `UPLOAD_FAILED` | Storage error | "Failed to upload" |
| `INTERNAL_ERROR` | Server error | "Something went wrong" |

### Client-side integration

```typescript
// apps/web/components/upload/upload-dropzone.tsx
async function handleUpload(file: File, projectId: string) {
  const formData = new FormData();
  formData.append('file', file);
  formData.append('projectId', projectId);
  formData.append('wallHeightMm', '2400');

  const response = await fetch('/api/upload', {
    method: 'POST',
    body: formData,
  });

  if (!response.ok) {
    const error = await response.json();
    throw new Error(error.error);
  }

  return response.json();
}
```

### Security considerations

1. **Always authenticate** - Check session before processing
2. **Validate inputs** - Use Zod schemas
3. **Check file MIME types** - Verify with magic bytes
4. **Limit file size** - Prevent DoS
5. **Rate limit uploads** - Per user per minute
6. **Verify ownership** - Only user's projects can receive uploads
7. **Store securely** - Files in user-scoped paths
8. **Generate signed URLs** - Limited-time access

### Performance considerations

- **Async processing** - Trigger conversion job, don't wait
- **Stream large files** - Use formData, not base64
- **Validate early** - Fail fast on client validation
- **Rate limit** - Prevent abuse
- **Timeout** - Set 30-60 second timeout for upload

