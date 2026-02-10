import { cn } from '@/lib/utils';

interface SkeletonProps {
  className?: string;
}

function Skeleton({ className }: SkeletonProps): JSX.Element {
  return (
    <div
      aria-hidden="true"
      className={cn('animate-shimmer rounded-md bg-[var(--muted)]', className)}
    />
  );
}

export { Skeleton };
