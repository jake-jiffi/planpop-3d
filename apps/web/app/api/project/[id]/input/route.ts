import { NextRequest, NextResponse } from 'next/server';
import { promises as fs } from 'fs';
import path from 'path';

import type { Project } from '@planpop/shared/types';

const STORAGE_ROOT = path.join(process.cwd(), '.local-storage', 'uploads', 'demo-user');

/**
 * GET /api/project/[id]/input
 *
 * Serves the original uploaded floor plan file for a project.
 * Used to display the floor plan as a texture in the 3D viewer.
 */
export async function GET(
  _request: NextRequest,
  { params }: { params: Promise<{ id: string }> }
): Promise<NextResponse> {
  const { id } = await params;

  const metadataPath = path.join(STORAGE_ROOT, id, 'metadata.json');

  try {
    const raw = await fs.readFile(metadataPath, 'utf-8');
    const project = JSON.parse(raw) as Project;

    if (!project.inputFilePath) {
      return NextResponse.json(
        { error: 'No input file found' },
        { status: 404 }
      );
    }

    // Read the file
    const fileBuffer = await fs.readFile(project.inputFilePath);

    // Determine content type from file extension
    const ext = path.extname(project.inputFilePath).toLowerCase();
    const contentTypes: Record<string, string> = {
      '.png': 'image/png',
      '.jpg': 'image/jpeg',
      '.jpeg': 'image/jpeg',
      '.webp': 'image/webp',
      '.pdf': 'application/pdf',
    };
    const contentType = contentTypes[ext] || 'application/octet-stream';

    return new NextResponse(fileBuffer, {
      status: 200,
      headers: {
        'Content-Type': contentType,
        'Cache-Control': 'public, max-age=3600',
      },
    });
  } catch {
    return NextResponse.json(
      { error: 'Project not found' },
      { status: 404 }
    );
  }
}
