import { NextResponse } from 'next/server';
import { promises as fs } from 'fs';
import path from 'path';

import type { Project } from '@planpop/shared/types';

interface ProjectMetadata {
  id: string;
  name: string;
  status: 'pending' | 'processing' | 'completed' | 'failed';
  inputFileName: string;
  inputFileType: string | null;
  wallHeightMm: number;
  wallThicknessMm: number;
  includeCeiling: boolean;
  scaleValue: number | null;
  scaleConfidence: string | null;
  detectedAreaSqm: number | null;
  modelGlbPath: string | null;
  modelObjPath: string | null;
  errorMessage: string | null;
  createdAt: string;
}

function toMetadata(project: Project): ProjectMetadata {
  return {
    id: project.id,
    name: project.name,
    status: project.status,
    inputFileName: project.inputFilePath ? path.basename(project.inputFilePath) : project.name,
    inputFileType: project.inputFileType,
    wallHeightMm: project.wallHeightMm,
    wallThicknessMm: project.wallThicknessMm,
    includeCeiling: project.includeCeiling,
    scaleValue: project.scaleValue,
    scaleConfidence: project.scaleConfidence,
    detectedAreaSqm: project.detectedAreaSqm,
    modelGlbPath: project.modelGlbPath,
    modelObjPath: project.modelObjPath,
    errorMessage: project.errorMessage,
    createdAt: project.createdAt,
  };
}

const STORAGE_ROOT = path.join(process.cwd(), '.local-storage', 'uploads', 'demo-user');

export async function GET(): Promise<NextResponse<{ projects: ProjectMetadata[] }>> {
  try {
    const entries = await fs.readdir(STORAGE_ROOT, { withFileTypes: true });

    const projectDirs = entries.filter((entry) => entry.isDirectory());

    const projects: ProjectMetadata[] = [];

    for (const dir of projectDirs) {
      const metadataPath = path.join(STORAGE_ROOT, dir.name, 'metadata.json');

      try {
        const raw = await fs.readFile(metadataPath, 'utf-8');
        const project = JSON.parse(raw) as Project;
        projects.push(toMetadata(project));
      } catch {
        // Skip directories without valid metadata
        continue;
      }
    }

    // Sort by createdAt descending (newest first)
    projects.sort((a, b) => {
      const dateA = new Date(a.createdAt).getTime();
      const dateB = new Date(b.createdAt).getTime();
      return dateB - dateA;
    });

    return NextResponse.json({ projects });
  } catch {
    // Storage directory does not exist yet - return empty list
    return NextResponse.json({ projects: [] });
  }
}
