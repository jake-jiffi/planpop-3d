import { NextRequest, NextResponse } from 'next/server';

import { uploadSchema } from '@/lib/validation/upload';
import { storeUploadedFile, DEMO_USER_ID } from '@/lib/services/local-storage';
import { ALLOWED_FILE_TYPES, MAX_FILE_SIZE_BYTES } from '@planpop/shared/constants';

import type { Project } from '@planpop/shared/types';

interface UploadSuccessResponse {
  success: true;
  projectId: string;
  project: Project;
}

interface UploadErrorResponse {
  success: false;
  error: string;
}

type UploadResponse = UploadSuccessResponse | UploadErrorResponse;

/**
 * POST /api/upload
 *
 * Accepts a floor plan file via multipart FormData. Validates file type and
 * size, stores the file locally (MVP without Supabase), and returns the
 * created project metadata.
 *
 * FormData fields:
 *   - file: The floor plan file (PDF, PNG, JPEG, or WebP)
 */
export async function POST(req: NextRequest): Promise<NextResponse<UploadResponse>> {
  try {
    const formData = await req.formData();
    const file = formData.get('file');

    if (!file || !(file instanceof File)) {
      return NextResponse.json(
        { success: false, error: 'No file provided. Include a "file" field in the form data.' },
        { status: 400 }
      );
    }

    // Validate with Zod schema
    const validation = uploadSchema.safeParse({
      fileName: file.name,
      fileSize: file.size,
      fileType: file.type,
    });

    if (!validation.success) {
      const firstError = validation.error.errors[0]?.message ?? 'Invalid file';
      return NextResponse.json(
        { success: false, error: firstError },
        { status: 400 }
      );
    }

    // Double-check MIME type against allowed list (defense in depth)
    if (!ALLOWED_FILE_TYPES.includes(file.type as typeof ALLOWED_FILE_TYPES[number])) {
      return NextResponse.json(
        { success: false, error: `Unsupported file type: ${file.type}. Accepted: PDF, PNG, JPEG, WebP.` },
        { status: 400 }
      );
    }

    // Double-check size (defense in depth)
    if (file.size > MAX_FILE_SIZE_BYTES) {
      return NextResponse.json(
        { success: false, error: 'File must be under 20MB.' },
        { status: 400 }
      );
    }

    // Read file into buffer
    const arrayBuffer = await file.arrayBuffer();
    const fileBuffer = Buffer.from(arrayBuffer);

    // Verify magic bytes for PDF files
    if (file.type === 'application/pdf') {
      const header = fileBuffer.subarray(0, 5).toString('ascii');
      if (header !== '%PDF-') {
        return NextResponse.json(
          { success: false, error: 'Invalid PDF file. The file header does not match PDF format.' },
          { status: 400 }
        );
      }
    }

    // Verify magic bytes for PNG files
    if (file.type === 'image/png') {
      const pngMagic = [0x89, 0x50, 0x4e, 0x47];
      const headerBytes = Array.from(fileBuffer.subarray(0, 4));
      const isPng = pngMagic.every((byte, i) => headerBytes[i] === byte);
      if (!isPng) {
        return NextResponse.json(
          { success: false, error: 'Invalid PNG file. The file header does not match PNG format.' },
          { status: 400 }
        );
      }
    }

    // Verify magic bytes for JPEG files
    if (file.type === 'image/jpeg') {
      const jpegMagic = [0xff, 0xd8, 0xff];
      const headerBytes = Array.from(fileBuffer.subarray(0, 3));
      const isJpeg = jpegMagic.every((byte, i) => headerBytes[i] === byte);
      if (!isJpeg) {
        return NextResponse.json(
          { success: false, error: 'Invalid JPEG file. The file header does not match JPEG format.' },
          { status: 400 }
        );
      }
    }

    // Store file locally (MVP: no Supabase, uses demo user)
    // TODO: Replace DEMO_USER_ID with real user from Supabase Auth session
    const { project } = await storeUploadedFile(
      DEMO_USER_ID,
      file.name,
      file.type,
      fileBuffer
    );

    return NextResponse.json(
      { success: true, projectId: project.id, project },
      { status: 200 }
    );
  } catch (error) {
    console.error('Upload failed', {
      error: error instanceof Error ? error.message : error,
    });

    return NextResponse.json(
      { success: false, error: 'Upload failed. Please try again.' },
      { status: 500 }
    );
  }
}
