'use client';

import { useEffect, useState, useCallback, useRef } from 'react';
import { useParams, useRouter } from 'next/navigation';
import { Download, RotateCw, Box, Ruler, Shield, Sparkles, Image as ImageIcon, Layers } from 'lucide-react';

import { Button } from '@/components/ui/button';
import { Card, CardHeader, CardTitle, CardContent } from '@/components/ui/card';
import { Badge } from '@/components/ui/badge';
import { Scene } from '@/components/viewer/Scene';
import { Header } from '@/components/layout/header';
import { cn } from '@/lib/utils';

import type { BadgeVariant } from '@/components/ui/badge';

interface ProjectMetadata {
  id: string;
  name: string;
  status: 'pending' | 'processing' | 'completed' | 'failed';
  inputFileName: string;
  inputFileType: string;
  wallHeightMm: number;
  wallThicknessMm: number;
  includeCeiling: boolean;
  scaleValue: number | null;
  scaleConfidence: string | null;
  detectedAreaSqm: number | null;
  pageWidth: number | null;
  pageHeight: number | null;
  modelGlbPath: string | null;
  modelObjPath: string | null;
  semanticImagePath: string | null;
  geminiUsed: boolean | null;
  elementsDetected: number | null;
  roomsDetected: number | null;
  errorMessage: string | null;
  createdAt: string;
}

const WALL_HEIGHT_PRESETS = [2400, 2700, 3000] as const;
const WALL_THICKNESS_PRESETS = [90, 110, 140] as const;

const STATUS_MAP: Record<ProjectMetadata['status'], { label: string; variant: BadgeVariant }> = {
  pending: { label: 'Queued', variant: 'default' },
  processing: { label: 'Building 3D', variant: 'processing' },
  completed: { label: 'Ready', variant: 'success' },
  failed: { label: 'Failed', variant: 'destructive' },
};

const CONFIDENCE_MAP: Record<string, BadgeVariant> = {
  High: 'success',
  Medium: 'warning',
  Low: 'destructive',
};

export default function ProjectDetailPage(): JSX.Element {
  const params = useParams<{ id: string }>();
  const router = useRouter();
  const projectId = params.id;

  const [project, setProject] = useState<ProjectMetadata | null>(null);
  const [loading, setLoading] = useState<boolean>(true);
  const [error, setError] = useState<string>('');

  // Adjust & Regenerate controls
  const [wallHeightMm, setWallHeightMm] = useState<number>(2700);
  const [wallThicknessMm, setWallThicknessMm] = useState<number>(110);
  const [includeCeiling, setIncludeCeiling] = useState<boolean>(false);
  const [isRegenerating, setIsRegenerating] = useState<boolean>(false);

  const pollingRef = useRef<ReturnType<typeof setInterval> | null>(null);

  const fetchProject = useCallback(async (): Promise<ProjectMetadata | null> => {
    try {
      const response = await fetch(`/api/project/${projectId}`);
      if (!response.ok) {
        if (response.status === 404) {
          setError('Project not found');
        } else {
          setError('Failed to load project');
        }
        return null;
      }
      const data = (await response.json()) as ProjectMetadata;
      return data;
    } catch {
      setError('Failed to load project');
      return null;
    }
  }, [projectId]);

  // Initial fetch
  useEffect(() => {
    async function load(): Promise<void> {
      setLoading(true);
      const data = await fetchProject();
      if (data) {
        setProject(data);
        setWallHeightMm(data.wallHeightMm);
        setWallThicknessMm(data.wallThicknessMm);
        setIncludeCeiling(data.includeCeiling);
      }
      setLoading(false);
    }
    void load();
  }, [fetchProject]);

  // Polling for processing status
  useEffect(() => {
    if (project?.status !== 'processing') {
      if (pollingRef.current) {
        clearInterval(pollingRef.current);
        pollingRef.current = null;
      }
      return;
    }

    pollingRef.current = setInterval(async () => {
      const data = await fetchProject();
      if (data) {
        setProject(data);
        if (data.status !== 'processing' && pollingRef.current) {
          clearInterval(pollingRef.current);
          pollingRef.current = null;
        }
      }
    }, 2000);

    return () => {
      if (pollingRef.current) {
        clearInterval(pollingRef.current);
        pollingRef.current = null;
      }
    };
  }, [project?.status, fetchProject]);

  async function handleRegenerate(): Promise<void> {
    setIsRegenerating(true);
    setError('');

    try {
      const response = await fetch('/api/convert', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          projectId,
          wallHeightMm,
          wallThicknessMm,
          includeCeiling,
        }),
      });

      if (!response.ok) {
        const body = (await response.json()) as { error?: string };
        throw new Error(body.error ?? 'Failed to regenerate model');
      }

      // Refetch project - it should now be processing
      const data = await fetchProject();
      if (data) {
        setProject(data);
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Something went wrong. Please try again.');
    } finally {
      setIsRegenerating(false);
    }
  }

  async function handleRetry(): Promise<void> {
    await handleRegenerate();
  }

  // Loading state
  if (loading) {
    return (
      <div className="min-h-screen bg-[var(--background)]">
        <Header variant="back" backHref="/dashboard" backLabel="My projects" />
        <div className="flex items-center justify-center py-32">
          <div className="text-center">
            <div className="mx-auto mb-4 h-10 w-10 animate-spin rounded-full border-4 border-[var(--muted)] border-t-[var(--primary)]" />
            <p className="text-sm text-[var(--muted-foreground)]">Loading your project...</p>
          </div>
        </div>
      </div>
    );
  }

  // Error state (no project loaded)
  if (error && !project) {
    return (
      <div className="min-h-screen bg-[var(--background)]">
        <Header variant="back" backHref="/dashboard" backLabel="My projects" />
        <div className="flex items-center justify-center py-32">
          <div className="text-center">
            <p className="mb-4 text-lg font-medium text-[var(--destructive)]">{error}</p>
            <Button variant="outline" onClick={() => router.push('/dashboard')}>
              Back to my projects
            </Button>
          </div>
        </div>
      </div>
    );
  }

  if (!project) {
    return (
      <div className="min-h-screen bg-[var(--background)]">
        <Header variant="back" backHref="/dashboard" backLabel="My projects" />
        <div className="flex items-center justify-center py-32">
          <p className="text-[var(--muted-foreground)]">We couldn't find this project. It may have been deleted.</p>
        </div>
      </div>
    );
  }

  const modelUrl = `/api/export?projectId=${projectId}&format=glb`;
  // Only show floor plan overlay for image inputs (PDFs can't be rendered as textures)
  const isImageInput = project.inputFileType === 'image';
  const floorPlanUrl = isImageInput ? `/api/project/${projectId}/input` : undefined;
  const statusInfo = STATUS_MAP[project.status];

  return (
    <div className="min-h-screen bg-[var(--background)]">
      {/* Header with back nav */}
      <Header variant="back" backHref="/dashboard" backLabel="My projects">
        <h1 className="text-lg font-semibold text-[var(--foreground)]">
          {project.name}
        </h1>
        <Badge variant={statusInfo.variant}>{statusInfo.label}</Badge>
      </Header>

      <main className="mx-auto max-w-7xl px-6 py-6">
        {/* Processing state */}
        {project.status === 'processing' && (
          <div className="mb-6 rounded-xl border border-[var(--warning-soft)] bg-[var(--warning-soft)] p-6 text-center">
            <div className="mx-auto mb-3 h-8 w-8 animate-spin rounded-full border-4 border-[var(--warning-soft)] border-t-[var(--warning)]" />
            <h2 className="text-lg font-semibold text-[var(--foreground)]">
              Building your 3D model
            </h2>
            <p className="mt-1 text-sm text-[var(--muted-foreground)]">
              This usually takes under two minutes. You can stay on this page -- it will update on its own.
            </p>
          </div>
        )}

        {/* Pending state */}
        {project.status === 'pending' && (
          <div className="mb-6 rounded-xl border border-[var(--border)] bg-[var(--muted)] p-6 text-center">
            <Box className="mx-auto mb-3 h-8 w-8 text-[var(--muted-foreground)]" />
            <h2 className="text-lg font-semibold text-[var(--foreground)]">
              In the queue
            </h2>
            <p className="mt-1 text-sm text-[var(--muted-foreground)]">
              Your floor plan is waiting to be processed. It should start shortly.
            </p>
          </div>
        )}

        {/* Failed state */}
        {project.status === 'failed' && (
          <div className="mb-6 rounded-xl border border-[var(--destructive-soft)] bg-[var(--destructive-soft)] p-6 text-center">
            <h2 className="text-lg font-semibold text-[var(--foreground)]">
              We couldn't convert this plan
            </h2>
            <p className="mt-1 text-sm text-[var(--muted-foreground)]">
              {project.errorMessage ?? 'Something went wrong while building the 3D model. You can try again or upload a cleaner version of the plan.'}
            </p>
            <Button
              variant="destructive"
              size="sm"
              className="mt-4"
              onClick={() => void handleRetry()}
            >
              <RotateCw className="mr-2 h-4 w-4" />
              Try again
            </Button>
          </div>
        )}

        {/* Completed state - 3D viewer + details */}
        {project.status === 'completed' && (
          <>
            {/* 3D Viewer */}
            <div
              className="mb-6 h-[60vh] min-h-[400px] overflow-hidden rounded-xl border border-[var(--border)]"
              data-testid="model-viewer"
            >
              <Scene
                modelUrl={modelUrl}
                floorPlanUrl={floorPlanUrl}
                pageWidth={project.pageWidth ?? undefined}
                pageHeight={project.pageHeight ?? undefined}
                scaleValue={project.scaleValue ?? undefined}
              />
            </div>

            {/* Summary + Downloads row */}
            <div className="animate-fade-in-up mb-6 grid grid-cols-1 gap-6 md:grid-cols-3">
              {/* Summary card */}
              <Card className="md:col-span-2">
                <CardHeader>
                  <CardTitle className="text-xl">Model details</CardTitle>
                </CardHeader>
                <CardContent>
                  <dl className="grid grid-cols-2 gap-x-6 gap-y-4">
                    <div>
                      <dt className="flex items-center gap-2 text-sm text-[var(--muted-foreground)]">
                        <Ruler className="h-4 w-4" />
                        Floor area
                      </dt>
                      <dd className="mt-1 text-sm font-medium text-[var(--foreground)]">
                        {project.detectedAreaSqm != null
                          ? `${project.detectedAreaSqm.toFixed(1)} m\u00B2`
                          : '--'}
                      </dd>
                    </div>
                    <div>
                      <dt className="flex items-center gap-2 text-sm text-[var(--muted-foreground)]">
                        <Box className="h-4 w-4" />
                        Ceiling height
                      </dt>
                      <dd className="mt-1 text-sm font-medium text-[var(--foreground)]">
                        {project.wallHeightMm} mm
                      </dd>
                    </div>
                    <div>
                      <dt className="flex items-center gap-2 text-sm text-[var(--muted-foreground)]">
                        <Shield className="h-4 w-4" />
                        Scale accuracy
                      </dt>
                      <dd className="mt-1">
                        {project.scaleConfidence ? (
                          <Badge variant={CONFIDENCE_MAP[project.scaleConfidence] ?? 'default'}>
                            {project.scaleConfidence}
                          </Badge>
                        ) : (
                          <span className="text-sm text-[var(--muted-foreground)]">--</span>
                        )}
                      </dd>
                    </div>
                    <div>
                      <dt className="text-sm text-[var(--muted-foreground)]">Status</dt>
                      <dd className="mt-1">
                        <Badge variant={statusInfo.variant}>{statusInfo.label}</Badge>
                      </dd>
                    </div>
                    <div>
                      <dt className="text-sm text-[var(--muted-foreground)]">Wall thickness</dt>
                      <dd className="mt-1 text-sm font-medium text-[var(--foreground)]">
                        {project.wallThicknessMm} mm
                      </dd>
                    </div>
                    <div>
                      <dt className="text-sm text-[var(--muted-foreground)]">Original file</dt>
                      <dd className="mt-1 text-sm font-medium text-[var(--foreground)] truncate">
                        {project.inputFileName}
                      </dd>
                    </div>
                  </dl>
                </CardContent>
              </Card>

              {/* Download card */}
              <Card>
                <CardHeader>
                  <CardTitle className="text-xl">Download your model</CardTitle>
                </CardHeader>
                <CardContent className="space-y-3">
                  <a
                    href={`/api/export?projectId=${projectId}&format=glb`}
                    download
                    className="block"
                  >
                    <Button variant="primary" className="w-full">
                      <Download className="mr-2 h-4 w-4" />
                      Download GLB
                    </Button>
                  </a>
                  <a
                    href={`/api/export?projectId=${projectId}&format=obj`}
                    download
                    className="block"
                  >
                    <Button variant="outline" className="w-full">
                      <Download className="mr-2 h-4 w-4" />
                      Download OBJ
                    </Button>
                  </a>
                  <p className="text-xs text-[var(--muted-foreground)]">
                    GLB works with most 3D viewers and apps. Use OBJ if your software needs it.
                  </p>
                </CardContent>
              </Card>
            </div>

            {/* Semantic Analysis card - shows Gemini's color-coded floor plan */}
            {project.semanticImagePath && (
              <Card className="animate-fade-in-up mb-6" style={{ animationDelay: '50ms' }}>
                <CardHeader>
                  <CardTitle className="text-xl flex items-center gap-2">
                    <Sparkles className="h-5 w-5 text-[var(--primary)]" />
                    AI Analysis
                    {project.geminiUsed && (
                      <Badge variant="success" className="ml-2">Gemini 3 Pro</Badge>
                    )}
                  </CardTitle>
                </CardHeader>
                <CardContent>
                  <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
                    {/* Stats */}
                    <div className="space-y-4">
                      <p className="text-sm text-[var(--muted-foreground)]">
                        Gemini 3 Pro analyzed your floor plan and identified the following elements:
                      </p>
                      <dl className="grid grid-cols-2 gap-4">
                        <div className="rounded-lg bg-[var(--muted)] p-3">
                          <dt className="flex items-center gap-2 text-xs text-[var(--muted-foreground)]">
                            <Layers className="h-3 w-3" />
                            Elements
                          </dt>
                          <dd className="mt-1 text-2xl font-bold text-[var(--foreground)]">
                            {project.elementsDetected ?? 0}
                          </dd>
                        </div>
                        <div className="rounded-lg bg-[var(--muted)] p-3">
                          <dt className="flex items-center gap-2 text-xs text-[var(--muted-foreground)]">
                            <Box className="h-3 w-3" />
                            Rooms
                          </dt>
                          <dd className="mt-1 text-2xl font-bold text-[var(--foreground)]">
                            {project.roomsDetected ?? 0}
                          </dd>
                        </div>
                      </dl>
                      <p className="text-xs text-[var(--muted-foreground)]">
                        The color-coded image shows what the AI detected. Red = walls, Blue = doors/windows, other colors = fixtures and furniture.
                      </p>
                    </div>
                    {/* Semantic image */}
                    <div className="relative">
                      <a
                        href={`/api/project/${projectId}/semantic-image`}
                        target="_blank"
                        rel="noopener noreferrer"
                        className="block rounded-lg overflow-hidden border border-[var(--border)] hover:border-[var(--primary)] transition-colors"
                      >
                        <img
                          src={`/api/project/${projectId}/semantic-image`}
                          alt="Semantic analysis of floor plan"
                          className="w-full h-auto"
                        />
                        <div className="absolute inset-0 flex items-center justify-center bg-black/0 hover:bg-black/20 transition-colors">
                          <span className="opacity-0 hover:opacity-100 text-white text-sm font-medium bg-black/50 px-3 py-1 rounded-full">
                            Click to view full size
                          </span>
                        </div>
                      </a>
                    </div>
                  </div>
                </CardContent>
              </Card>
            )}
          </>
        )}

        {/* Adjust & Regenerate section - shown for completed and failed */}
        {(project.status === 'completed' || project.status === 'failed') && (
          <Card className="animate-fade-in-up" style={{ animationDelay: '100ms' }}>
            <CardHeader>
              <CardTitle className="text-xl">Tweak and rebuild</CardTitle>
            </CardHeader>
            <CardContent>
              <div className="space-y-6">
                {/* Wall height */}
                <div>
                  <label className="mb-2 block text-sm font-medium text-[var(--foreground)]">
                    Ceiling height
                  </label>
                  <div className="flex flex-wrap gap-2">
                    {WALL_HEIGHT_PRESETS.map((height) => (
                      <Button
                        key={height}
                        variant={wallHeightMm === height ? 'primary' : 'outline'}
                        size="sm"
                        onClick={() => setWallHeightMm(height)}
                      >
                        {height} mm
                      </Button>
                    ))}
                  </div>
                </div>

                {/* Wall thickness */}
                <div>
                  <label className="mb-2 block text-sm font-medium text-[var(--foreground)]">
                    Wall thickness
                  </label>
                  <div className="flex flex-wrap gap-2">
                    {WALL_THICKNESS_PRESETS.map((thickness) => (
                      <Button
                        key={thickness}
                        variant={wallThicknessMm === thickness ? 'primary' : 'outline'}
                        size="sm"
                        onClick={() => setWallThicknessMm(thickness)}
                      >
                        {thickness} mm
                      </Button>
                    ))}
                  </div>
                </div>

                {/* Ceiling toggle */}
                <div>
                  <label className="flex items-center gap-3 cursor-pointer">
                    <div
                      role="switch"
                      aria-checked={includeCeiling}
                      tabIndex={0}
                      onClick={() => setIncludeCeiling((prev) => !prev)}
                      onKeyDown={(e) => {
                        if (e.key === ' ' || e.key === 'Enter') {
                          e.preventDefault();
                          setIncludeCeiling((prev) => !prev);
                        }
                      }}
                      className={cn(
                        'relative h-6 w-11 rounded-full transition-colors',
                        includeCeiling ? 'bg-[var(--primary)]' : 'bg-[var(--muted)]'
                      )}
                    >
                      <span
                        className={cn(
                          'absolute left-0.5 top-0.5 h-5 w-5 rounded-full bg-white transition-transform',
                          includeCeiling ? 'translate-x-5' : 'translate-x-0'
                        )}
                      />
                    </div>
                    <span className="text-sm font-medium text-[var(--foreground)]">
                      Include a ceiling
                    </span>
                  </label>
                </div>

                {/* Error from regeneration */}
                {error && (
                  <p className="text-sm text-[var(--destructive)]">{error}</p>
                )}

                {/* Regenerate button */}
                <Button
                  size="lg"
                  disabled={isRegenerating}
                  onClick={() => void handleRegenerate()}
                >
                  <RotateCw className={cn('mr-2 h-4 w-4', isRegenerating && 'animate-spin')} />
                  {isRegenerating ? 'Rebuilding your model...' : 'Rebuild 3D model'}
                </Button>
              </div>
            </CardContent>
          </Card>
        )}
      </main>
    </div>
  );
}
