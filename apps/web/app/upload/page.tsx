'use client';

import { useState } from 'react';
import { useRouter } from 'next/navigation';
import { AlertCircle, Sparkles } from 'lucide-react';

import { Button } from '@/components/ui/button';
import { Card } from '@/components/ui/card';
import { Dropzone } from '@/components/upload/Dropzone';
import { ProcessingOverlay } from '@/components/upload/ProcessingOverlay';
import { Header } from '@/components/layout/header';
import { cn } from '@/lib/utils';

const WALL_HEIGHT_PRESETS = [2400, 2700, 3000] as const;
const WALL_THICKNESS_PRESETS = [90, 110, 140] as const;

interface ConvertPayload {
  projectId: string;
  wallHeightMm: number;
  wallThicknessMm: number;
  includeCeiling: boolean;
}

export default function UploadPage(): JSX.Element {
  const router = useRouter();

  // Upload state
  const [projectId, setProjectId] = useState<string | null>(null);

  // Wall parameters
  const [wallHeightMm, setWallHeightMm] = useState<number>(2700);
  const [wallThicknessMm, setWallThicknessMm] = useState<number>(110);
  const [includeCeiling, setIncludeCeiling] = useState<boolean>(false);

  // Submit state
  const [isGenerating, setIsGenerating] = useState<boolean>(false);
  const [error, setError] = useState<string>('');

  function handleUploadComplete(id: string): void {
    setProjectId(id);
  }

  async function handleGenerate(): Promise<void> {
    if (!projectId) return;

    setIsGenerating(true);
    setError('');

    const payload: ConvertPayload = {
      projectId,
      wallHeightMm,
      wallThicknessMm,
      includeCeiling,
    };

    try {
      const response = await fetch('/api/convert', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(payload),
      });

      if (!response.ok) {
        const body = (await response.json()) as { error?: string };
        throw new Error(body.error ?? 'Failed to generate 3D model');
      }

      router.push(`/project/${projectId}`);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Something went wrong. Please try again or upload a different plan.');
      setIsGenerating(false);
    }
  }

  return (
    <div className="min-h-screen bg-[var(--background)]">
      <Header />

      <div className="animate-fade-in-up mx-auto max-w-2xl px-4 py-12">
        <h1 className="mb-2 text-3xl font-bold text-[var(--foreground)]">
          Upload your floor plan
        </h1>
        <p className="mb-8 text-[var(--muted-foreground)]">
          Drop in a 2D floor plan and we'll turn it into a 3D model you can walk through.
        </p>

        {/* Dropzone */}
        <Dropzone onUpload={handleUploadComplete} />

        {/* Configuration form - shown after successful upload */}
        {projectId && (
          <Card className="mt-8 animate-fade-in-up p-8" style={{ animationDelay: '100ms' }}>
            <div className="space-y-8">
              {/* AI Scale Detection notice */}
              <section className="rounded-lg border border-[var(--primary-soft)] bg-[var(--primary-soft)] p-4">
                <div className="flex items-start gap-3">
                  <Sparkles className="mt-0.5 h-5 w-5 shrink-0 text-[var(--primary)]" />
                  <div>
                    <h3 className="font-medium text-[var(--foreground)]">
                      Automatic scale detection
                    </h3>
                    <p className="mt-1 text-sm text-[var(--muted-foreground)]">
                      Our AI will automatically detect the scale from measurements on your floor plan
                      (room dimensions, wall lengths, area labels, or scale bars). No manual input needed.
                    </p>
                  </div>
                </div>
              </section>

              {/* Wall height */}
              <section>
                <h2 className="mb-2 text-lg font-semibold text-[var(--foreground)]">
                  Ceiling height
                </h2>
                <p className="mb-4 text-sm text-[var(--muted-foreground)]">
                  How tall are the walls from floor to ceiling? Most homes are 2700 mm.
                </p>
                <div className="flex flex-wrap gap-2">
                  {WALL_HEIGHT_PRESETS.map((height) => (
                    <Button
                      key={height}
                      variant={wallHeightMm === height ? 'primary' : 'outline'}
                      size="sm"
                      onClick={() => setWallHeightMm(height)}
                    >
                      {height}mm
                    </Button>
                  ))}
                </div>
              </section>

              {/* Wall thickness */}
              <section>
                <h2 className="mb-2 text-lg font-semibold text-[var(--foreground)]">
                  Wall thickness
                </h2>
                <p className="mb-4 text-sm text-[var(--muted-foreground)]">
                  Standard internal walls are 90 mm. External or brick walls are usually 110-140 mm.
                </p>
                <div className="flex flex-wrap gap-2">
                  {WALL_THICKNESS_PRESETS.map((thickness) => (
                    <Button
                      key={thickness}
                      variant={wallThicknessMm === thickness ? 'primary' : 'outline'}
                      size="sm"
                      onClick={() => setWallThicknessMm(thickness)}
                    >
                      {thickness}mm
                    </Button>
                  ))}
                </div>
              </section>

              {/* Ceiling toggle */}
              <section>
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
                    Include a ceiling in the model
                  </span>
                </label>
              </section>

              {/* Error message */}
              {error && (
                <div className="flex items-start gap-3 rounded-lg border border-[var(--destructive-soft)] bg-[var(--destructive-soft)] p-4">
                  <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-[var(--destructive)]" />
                  <p className="text-sm text-[var(--destructive)]">{error}</p>
                </div>
              )}

              {/* Generate button */}
              <Button
                size="lg"
                className="w-full shadow-lg"
                style={{ boxShadow: '0 4px 24px -4px var(--primary-soft)' }}
                disabled={isGenerating}
                onClick={() => void handleGenerate()}
              >
                {isGenerating ? 'Processing...' : 'Build 3D model'}
              </Button>
            </div>
          </Card>
        )}
      </div>

      {/* Processing overlay with stage indicators */}
      <ProcessingOverlay isProcessing={isGenerating} />
    </div>
  );
}
