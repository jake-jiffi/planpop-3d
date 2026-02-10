'use client';

import { useEffect, useState } from 'react';
import { useRouter } from 'next/navigation';
import { Upload, Box, Clock, FileText } from 'lucide-react';

import { Button } from '@/components/ui/button';
import { Card } from '@/components/ui/card';
import { Badge } from '@/components/ui/badge';
import { Header } from '@/components/layout/header';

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
  modelGlbPath: string | null;
  modelObjPath: string | null;
  errorMessage: string | null;
  createdAt: string;
}

const STATUS_MAP: Record<ProjectMetadata['status'], { label: string; variant: BadgeVariant }> = {
  pending: { label: 'Queued', variant: 'default' },
  processing: { label: 'Building 3D', variant: 'processing' },
  completed: { label: 'Ready', variant: 'success' },
  failed: { label: 'Failed', variant: 'destructive' },
};

function formatDate(dateString: string): string {
  const date = new Date(dateString);
  return date.toLocaleDateString('en-AU', {
    day: 'numeric',
    month: 'short',
    year: 'numeric',
  });
}

function SkeletonCard(): JSX.Element {
  return (
    <div className="animate-fade-in-up rounded-xl border border-[var(--border)] bg-[var(--background)] p-6">
      <div className="mb-4 h-32 rounded-lg animate-shimmer" />
      <div className="space-y-3">
        <div className="flex items-start justify-between gap-2">
          <div className="h-4 w-2/3 rounded animate-shimmer" />
          <div className="h-5 w-14 rounded-full animate-shimmer" />
        </div>
        <div className="h-3 w-1/2 rounded animate-shimmer" />
        <div className="h-3 w-1/3 rounded animate-shimmer" />
      </div>
    </div>
  );
}

function ProjectCard({ project }: { project: ProjectMetadata }): JSX.Element {
  const router = useRouter();
  const statusInfo = STATUS_MAP[project.status];

  return (
    <Card
      className="animate-fade-in-up cursor-pointer rounded-xl transition-all duration-200 hover:-translate-y-0.5 hover:shadow-md"
      onClick={() => router.push(`/project/${project.id}`)}
    >
      <div className="p-6">
        {/* Thumbnail placeholder */}
        <div className="mb-4 flex h-32 items-center justify-center rounded-lg bg-[var(--muted)]"
          style={project.status === 'completed' ? {
            background: 'linear-gradient(135deg, var(--primary-soft), var(--muted))',
          } : undefined}
        >
          {project.status === 'completed' ? (
            <Box className="h-10 w-10 text-[var(--primary)]" />
          ) : (
            <FileText className="h-10 w-10 text-[var(--muted-foreground)]" />
          )}
        </div>

        {/* Project info */}
        <div className="space-y-2">
          <div className="flex items-start justify-between gap-2">
            <h3 className="text-sm font-semibold text-[var(--foreground)] line-clamp-1">
              {project.name}
            </h3>
            <Badge variant={statusInfo.variant}>{statusInfo.label}</Badge>
          </div>

          <p className="text-xs text-[var(--muted-foreground)] truncate">
            {project.inputFileName}
          </p>

          <div className="flex items-center gap-1 text-xs text-[var(--muted-foreground)]">
            <Clock className="h-3 w-3" />
            <span>{formatDate(project.createdAt)}</span>
          </div>
        </div>
      </div>
    </Card>
  );
}

export default function DashboardPage(): JSX.Element {
  const router = useRouter();

  const [projects, setProjects] = useState<ProjectMetadata[]>([]);
  const [loading, setLoading] = useState<boolean>(true);
  const [error, setError] = useState<string>('');

  useEffect(() => {
    async function loadProjects(): Promise<void> {
      try {
        const response = await fetch('/api/projects');
        if (!response.ok) {
          throw new Error('Failed to load projects');
        }
        const data = (await response.json()) as { projects: ProjectMetadata[] };
        setProjects(data.projects);
      } catch {
        setError('We couldn\u2019t load your projects. Please refresh the page to try again.');
      } finally {
        setLoading(false);
      }
    }
    void loadProjects();
  }, []);

  return (
    <div className="min-h-screen bg-[var(--background)]">
      <Header />

      {/* Page header */}
      <div className="border-b border-[var(--border)] bg-[var(--background)]">
        <div className="mx-auto flex max-w-7xl items-center justify-between px-6 py-6">
          <h1 className="text-2xl font-bold text-[var(--foreground)]">
            My projects
          </h1>
          <Button onClick={() => router.push('/upload')}>
            <Upload className="mr-2 h-4 w-4" />
            New project
          </Button>
        </div>
      </div>

      <main className="mx-auto max-w-7xl px-6 py-8">
        {/* Loading state - skeleton cards */}
        {loading && (
          <div className="stagger-children grid grid-cols-1 gap-6 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4">
            {Array.from({ length: 8 }).map((_, i) => (
              <SkeletonCard key={i} />
            ))}
          </div>
        )}

        {/* Error state */}
        {error && !loading && (
          <div className="rounded-xl border border-[var(--destructive-soft)] bg-[var(--destructive-soft)] p-6 text-center">
            <p className="text-sm text-[var(--destructive)]">{error}</p>
          </div>
        )}

        {/* Empty state */}
        {!loading && !error && projects.length === 0 && (
          <div className="animate-fade-in-up flex flex-col items-center justify-center py-24">
            <div className="mb-6 flex h-20 w-20 items-center justify-center rounded-2xl bg-[var(--primary-soft)]">
              <Box className="h-10 w-10 text-[var(--primary)]" />
            </div>
            <h2 className="mb-2 text-xl font-semibold text-[var(--foreground)]">
              No projects yet
            </h2>
            <p className="mb-8 max-w-sm text-center text-sm text-[var(--muted-foreground)]">
              Upload a floor plan and we'll turn it into a 3D model you can walk through.
            </p>
            <Button onClick={() => router.push('/upload')}>
              <Upload className="mr-2 h-4 w-4" />
              Upload your first plan
            </Button>
          </div>
        )}

        {/* Project grid */}
        {!loading && !error && projects.length > 0 && (
          <div className="stagger-children grid grid-cols-1 gap-6 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4">
            {projects.map((project) => (
              <ProjectCard key={project.id} project={project} />
            ))}
          </div>
        )}
      </main>
    </div>
  );
}
