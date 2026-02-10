import { mkdir, writeFile, readFile, access } from 'fs/promises';
import { join } from 'path';
import { randomUUID } from 'crypto';

import type { Project, ProjectStatus } from '@planpop/shared/types';

const BASE_DIR = join(process.cwd(), '.local-storage');
const UPLOADS_DIR = join(BASE_DIR, 'uploads');
const MODELS_DIR = join(BASE_DIR, 'models');

/** Hardcoded demo user for local development without Supabase auth. */
export const DEMO_USER_ID = 'demo-user';

/**
 * Ensures a directory exists, creating it recursively if needed.
 */
async function ensureDir(dirPath: string): Promise<void> {
  await mkdir(dirPath, { recursive: true });
}

/**
 * Returns the directory path for a project's uploaded files.
 */
function uploadDir(userId: string, projectId: string): string {
  return join(UPLOADS_DIR, userId, projectId);
}

/**
 * Returns the directory path for a project's generated model files.
 */
function modelDir(userId: string, projectId: string): string {
  return join(MODELS_DIR, userId, projectId);
}

/**
 * Returns the file path for a project's metadata JSON.
 */
function metadataPath(userId: string, projectId: string): string {
  return join(uploadDir(userId, projectId), 'metadata.json');
}

/**
 * Checks whether a file exists at the given path.
 */
async function fileExists(filePath: string): Promise<boolean> {
  try {
    await access(filePath);
    return true;
  } catch {
    return false;
  }
}

/**
 * Stores an uploaded file to local storage and creates initial project metadata.
 *
 * @returns The created project metadata and the stored file path.
 */
export async function storeUploadedFile(
  userId: string,
  fileName: string,
  fileType: string,
  fileBuffer: Buffer
): Promise<{ project: Project; filePath: string }> {
  const projectId = randomUUID();
  const dir = uploadDir(userId, projectId);
  await ensureDir(dir);

  // Sanitise filename: keep only alphanumeric, dash, underscore, dot
  const safeName = fileName.replace(/[^a-zA-Z0-9._-]/g, '_');
  const filePath = join(dir, safeName);
  await writeFile(filePath, fileBuffer);

  const now = new Date().toISOString();

  const project: Project = {
    id: projectId,
    userId,
    name: safeName,
    status: 'pending',
    inputFilePath: filePath,
    inputFileType: null,
    scaleValue: null,
    scaleUnit: 'mm',
    scaleConfidence: null,
    wallHeightMm: 2400,
    wallThicknessMm: 110,
    includeCeiling: true,
    detectedAreaSqm: null,
    pageWidth: null,
    pageHeight: null,
    modelGlbPath: null,
    modelObjPath: null,
    modelMtlPath: null,
    semanticImagePath: null,
    readmePath: null,
    geminiUsed: null,
    elementsDetected: null,
    roomsDetected: null,
    errorMessage: null,
    processingStartedAt: null,
    processingCompletedAt: null,
    createdAt: now,
    updatedAt: now,
  };

  await writeFile(metadataPath(userId, projectId), JSON.stringify(project, null, 2));

  return { project, filePath };
}

/**
 * Reads project metadata from local storage.
 *
 * @throws Error if project not found.
 */
export async function getProject(userId: string, projectId: string): Promise<Project> {
  const path = metadataPath(userId, projectId);
  const exists = await fileExists(path);
  if (!exists) {
    throw new Error(`Project not found: ${projectId}`);
  }

  const raw = await readFile(path, 'utf-8');
  return JSON.parse(raw) as Project;
}

/**
 * Updates project metadata fields and persists to disk.
 */
export async function updateProject(
  userId: string,
  projectId: string,
  updates: Partial<Project>
): Promise<Project> {
  const current = await getProject(userId, projectId);
  const updated: Project = {
    ...current,
    ...updates,
    updatedAt: new Date().toISOString(),
  };

  await writeFile(metadataPath(userId, projectId), JSON.stringify(updated, null, 2));
  return updated;
}

/**
 * Stores generated model files (GLB, OBJ, MTL) to local storage.
 *
 * @returns An object with the file paths for each format.
 */
export async function storeModelFiles(
  userId: string,
  projectId: string,
  files: {
    glbData?: Buffer;
    objData?: Buffer;
    mtlData?: Buffer;
  }
): Promise<{ glbPath: string | null; objPath: string | null; mtlPath: string | null }> {
  const dir = modelDir(userId, projectId);
  await ensureDir(dir);

  let glbPath: string | null = null;
  let objPath: string | null = null;
  let mtlPath: string | null = null;

  if (files.glbData) {
    glbPath = join(dir, 'model.glb');
    await writeFile(glbPath, files.glbData);
  }

  if (files.objData) {
    objPath = join(dir, 'model.obj');
    await writeFile(objPath, files.objData);
  }

  if (files.mtlData) {
    mtlPath = join(dir, 'model.mtl');
    await writeFile(mtlPath, files.mtlData);
  }

  return { glbPath, objPath, mtlPath };
}

/**
 * Stores the Gemini-generated semantic image to local storage.
 *
 * @returns The file path of the stored image.
 */
export async function storeSemanticImage(
  userId: string,
  projectId: string,
  imageBase64: string
): Promise<string> {
  const dir = modelDir(userId, projectId);
  await ensureDir(dir);

  const imageBuffer = Buffer.from(imageBase64, 'base64');
  const imagePath = join(dir, 'semantic.png');
  await writeFile(imagePath, imageBuffer);

  return imagePath;
}

/**
 * Reads a model file from local storage.
 *
 * @throws Error if file not found.
 */
export async function readModelFile(filePath: string): Promise<Buffer> {
  const exists = await fileExists(filePath);
  if (!exists) {
    throw new Error(`Model file not found: ${filePath}`);
  }
  return readFile(filePath);
}

/**
 * Reads the uploaded floor plan file for a project.
 *
 * @throws Error if project or file not found.
 */
export async function readUploadedFile(userId: string, projectId: string): Promise<Buffer> {
  const project = await getProject(userId, projectId);
  if (!project.inputFilePath) {
    throw new Error(`No input file for project: ${projectId}`);
  }
  return readFile(project.inputFilePath);
}
