import { NextRequest, NextResponse } from 'next/server';
import { readFile } from 'fs/promises';

import { getProject, DEMO_USER_ID } from '@/lib/services/local-storage';

/**
 * GET /api/project/[id]/semantic-image
 *
 * Returns the Gemini-generated semantic floor plan image as a PNG.
 */
export async function GET(
  _req: NextRequest,
  { params }: { params: Promise<{ id: string }> }
): Promise<NextResponse> {
  try {
    const { id: projectId } = await params;

    const project = await getProject(DEMO_USER_ID, projectId);

    if (!project.semanticImagePath) {
      return NextResponse.json(
        { error: 'Semantic image not available for this project' },
        { status: 404 }
      );
    }

    const imageBuffer = await readFile(project.semanticImagePath);

    return new NextResponse(imageBuffer, {
      status: 200,
      headers: {
        'Content-Type': 'image/png',
        'Cache-Control': 'public, max-age=31536000, immutable',
      },
    });
  } catch (error) {
    const message = error instanceof Error ? error.message : 'Unknown error';
    console.error('Failed to serve semantic image:', message);

    return NextResponse.json(
      { error: 'Failed to load semantic image' },
      { status: 500 }
    );
  }
}
