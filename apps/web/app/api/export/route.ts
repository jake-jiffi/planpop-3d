import { NextRequest, NextResponse } from 'next/server';

import { getProject, readModelFile, DEMO_USER_ID } from '@/lib/services/local-storage';

type ExportFormat = 'glb' | 'obj';

const CONTENT_TYPES: Record<ExportFormat, string> = {
  glb: 'model/gltf-binary',
  obj: 'text/plain',
};

const FILE_EXTENSIONS: Record<ExportFormat, string> = {
  glb: '.glb',
  obj: '.obj',
};

/**
 * GET /api/export?projectId=<uuid>&format=<glb|obj>
 *
 * Serves the generated model file as a download. Returns the file with
 * appropriate Content-Type and Content-Disposition headers.
 *
 * Query parameters:
 *   - projectId: UUID of the completed project
 *   - format: 'glb' or 'obj'
 */
export async function GET(req: NextRequest): Promise<NextResponse> {
  try {
    const { searchParams } = new URL(req.url);
    const projectId = searchParams.get('projectId');
    const format = searchParams.get('format') as ExportFormat | null;

    if (!projectId) {
      return NextResponse.json(
        { success: false, error: 'Missing required query parameter: projectId' },
        { status: 400 }
      );
    }

    if (!format || !['glb', 'obj'].includes(format)) {
      return NextResponse.json(
        { success: false, error: 'Missing or invalid format. Use "glb" or "obj".' },
        { status: 400 }
      );
    }

    // TODO: Replace DEMO_USER_ID with real user from Supabase Auth session
    let project;
    try {
      project = await getProject(DEMO_USER_ID, projectId);
    } catch {
      return NextResponse.json(
        { success: false, error: 'Project not found.' },
        { status: 404 }
      );
    }

    if (project.status !== 'completed') {
      return NextResponse.json(
        { success: false, error: `Project is not ready for download. Current status: ${project.status}` },
        { status: 400 }
      );
    }

    // Determine which file path to serve
    let filePath: string | null = null;
    if (format === 'glb') {
      filePath = project.modelGlbPath;
    } else if (format === 'obj') {
      filePath = project.modelObjPath;
    }

    if (!filePath) {
      return NextResponse.json(
        { success: false, error: `No ${format.toUpperCase()} file available for this project.` },
        { status: 404 }
      );
    }

    const fileBuffer = await readModelFile(filePath);

    const contentType = CONTENT_TYPES[format];
    const extension = FILE_EXTENSIONS[format];
    const downloadName = `${project.name.replace(/\.[^.]+$/, '')}${extension}`;

    return new NextResponse(new Uint8Array(fileBuffer), {
      status: 200,
      headers: {
        'Content-Type': contentType,
        'Content-Disposition': `attachment; filename="${downloadName}"`,
        'Content-Length': String(fileBuffer.length),
        'Cache-Control': 'private, max-age=3600',
      },
    });
  } catch (error) {
    console.error('Export failed', {
      error: error instanceof Error ? error.message : error,
    });

    return NextResponse.json(
      { success: false, error: 'Failed to export model file.' },
      { status: 500 }
    );
  }
}
