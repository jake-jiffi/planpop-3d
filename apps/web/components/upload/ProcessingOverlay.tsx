'use client';

import { useEffect, useState } from 'react';
import { Sparkles, Cpu, Box, Check } from 'lucide-react';
import { cn } from '@/lib/utils';

export type ProcessingStage = 'analyzing' | 'detecting' | 'building' | 'complete';

interface ProcessingStageInfo {
  id: ProcessingStage;
  label: string;
  description: string;
  icon: React.ElementType;
  minDuration: number; // minimum ms to show this stage
}

const STAGES: ProcessingStageInfo[] = [
  {
    id: 'analyzing',
    label: 'AI Analysis',
    description: 'Gemini 3 Pro is analyzing your floor plan...',
    icon: Sparkles,
    minDuration: 8000, // Gemini takes ~60-90s, but we'll animate through stages
  },
  {
    id: 'detecting',
    label: 'Wall Detection',
    description: 'Detecting walls, doors, and windows...',
    icon: Cpu,
    minDuration: 3000,
  },
  {
    id: 'building',
    label: 'Building Model',
    description: 'Generating your 3D model...',
    icon: Box,
    minDuration: 2000,
  },
  {
    id: 'complete',
    label: 'Complete',
    description: 'Your model is ready!',
    icon: Check,
    minDuration: 500,
  },
];

interface ProcessingOverlayProps {
  isProcessing: boolean;
  onComplete?: () => void;
}

export function ProcessingOverlay({ isProcessing, onComplete }: ProcessingOverlayProps): JSX.Element | null {
  const [currentStageIndex, setCurrentStageIndex] = useState(0);
  const [elapsedTime, setElapsedTime] = useState(0);

  // Reset when processing starts
  useEffect(() => {
    if (isProcessing) {
      setCurrentStageIndex(0);
      setElapsedTime(0);
    }
  }, [isProcessing]);

  // Elapsed time counter
  useEffect(() => {
    if (!isProcessing) return;

    const interval = setInterval(() => {
      setElapsedTime((prev) => prev + 1);
    }, 1000);

    return () => clearInterval(interval);
  }, [isProcessing]);

  // Animate through stages (estimated timing)
  // Since Gemini takes ~60-90 seconds, we'll slowly progress through the analyzing stage
  useEffect(() => {
    if (!isProcessing) return;

    const stage = STAGES[currentStageIndex];
    if (!stage || stage.id === 'complete') return;

    // For the analyzing stage, we stay longer
    const duration = stage.id === 'analyzing'
      ? Math.min(60000, stage.minDuration + Math.random() * 5000) // Stay on analyzing longer
      : stage.minDuration;

    const timeout = setTimeout(() => {
      if (currentStageIndex < STAGES.length - 2) {
        // Don't auto-advance past 'building' - let the actual completion trigger 'complete'
        setCurrentStageIndex((prev) => prev + 1);
      }
    }, duration);

    return () => clearTimeout(timeout);
  }, [isProcessing, currentStageIndex]);

  if (!isProcessing) return null;

  const currentStage = STAGES[currentStageIndex];
  const Icon = currentStage.icon;

  const formatTime = (seconds: number): string => {
    const mins = Math.floor(seconds / 60);
    const secs = seconds % 60;
    return mins > 0 ? `${mins}:${secs.toString().padStart(2, '0')}` : `${secs}s`;
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/50 backdrop-blur-sm">
      <div className="mx-4 w-full max-w-md rounded-2xl bg-[var(--background)] p-8 shadow-2xl">
        {/* Progress steps */}
        <div className="mb-8">
          <div className="flex items-center justify-between">
            {STAGES.slice(0, -1).map((stage, index) => {
              const isActive = index === currentStageIndex;
              const isComplete = index < currentStageIndex;
              const StageIcon = stage.icon;

              return (
                <div key={stage.id} className="flex flex-1 items-center">
                  <div className="flex flex-col items-center">
                    <div
                      className={cn(
                        'flex h-10 w-10 items-center justify-center rounded-full transition-all duration-500',
                        isComplete
                          ? 'bg-[var(--success)] text-white'
                          : isActive
                          ? 'bg-[var(--primary)] text-white animate-pulse'
                          : 'bg-[var(--muted)] text-[var(--muted-foreground)]'
                      )}
                    >
                      {isComplete ? (
                        <Check className="h-5 w-5" />
                      ) : (
                        <StageIcon className={cn('h-5 w-5', isActive && 'animate-spin-slow')} />
                      )}
                    </div>
                    <span
                      className={cn(
                        'mt-2 text-xs font-medium',
                        isActive
                          ? 'text-[var(--foreground)]'
                          : 'text-[var(--muted-foreground)]'
                      )}
                    >
                      {stage.label}
                    </span>
                  </div>
                  {index < STAGES.length - 2 && (
                    <div
                      className={cn(
                        'mx-2 h-0.5 flex-1 transition-all duration-500',
                        isComplete ? 'bg-[var(--success)]' : 'bg-[var(--muted)]'
                      )}
                    />
                  )}
                </div>
              );
            })}
          </div>
        </div>

        {/* Current stage info */}
        <div className="text-center">
          <div className="mb-4 flex justify-center">
            <div className="relative">
              <Icon className="h-12 w-12 text-[var(--primary)]" />
              {currentStage.id === 'analyzing' && (
                <div className="absolute -inset-2 animate-ping rounded-full bg-[var(--primary)] opacity-20" />
              )}
            </div>
          </div>
          <h3 className="mb-2 text-lg font-semibold text-[var(--foreground)]">
            {currentStage.description}
          </h3>
          <p className="text-sm text-[var(--muted-foreground)]">
            {currentStage.id === 'analyzing'
              ? 'AI analysis typically takes 60-90 seconds for best results'
              : 'This should only take a moment'}
          </p>

          {/* Elapsed time */}
          <div className="mt-6 inline-flex items-center gap-2 rounded-full bg-[var(--muted)] px-4 py-2">
            <div className="h-2 w-2 animate-pulse rounded-full bg-[var(--primary)]" />
            <span className="text-sm font-medium text-[var(--foreground)]">
              Elapsed: {formatTime(elapsedTime)}
            </span>
          </div>
        </div>

        {/* Progress bar */}
        <div className="mt-6">
          <div className="h-1.5 w-full overflow-hidden rounded-full bg-[var(--muted)]">
            <div
              className="h-full bg-[var(--primary)] transition-all duration-1000 ease-out"
              style={{
                width: `${Math.min(95, (currentStageIndex / (STAGES.length - 1)) * 100 + (elapsedTime / 90) * 30)}%`,
              }}
            />
          </div>
        </div>

        {/* Tip */}
        <p className="mt-6 text-center text-xs text-[var(--muted-foreground)]">
          {currentStage.id === 'analyzing'
            ? 'Gemini 3 Pro provides the most accurate element detection. Please wait...'
            : 'Almost there...'}
        </p>
      </div>
    </div>
  );
}
