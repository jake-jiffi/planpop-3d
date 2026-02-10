'use client';

import { cn } from '@/lib/utils';
import { useCallback, useId } from 'react';

interface ToggleProps {
  checked: boolean;
  onCheckedChange: (checked: boolean) => void;
  disabled?: boolean;
  label?: string;
  description?: string;
  className?: string;
  id?: string;
}

function Toggle({
  checked,
  onCheckedChange,
  disabled = false,
  label,
  description,
  className,
  id: externalId,
}: ToggleProps): JSX.Element {
  const generatedId = useId();
  const toggleId = externalId ?? generatedId;
  const descriptionId = description ? `${toggleId}-description` : undefined;

  const handleClick = useCallback((): void => {
    if (!disabled) {
      onCheckedChange(!checked);
    }
  }, [checked, disabled, onCheckedChange]);

  const handleKeyDown = useCallback(
    (event: React.KeyboardEvent): void => {
      if (disabled) return;
      if (event.key === ' ' || event.key === 'Enter') {
        event.preventDefault();
        onCheckedChange(!checked);
      }
    },
    [checked, disabled, onCheckedChange]
  );

  return (
    <div className={cn('flex items-start gap-3', className)}>
      <button
        type="button"
        id={toggleId}
        role="switch"
        aria-checked={checked}
        aria-describedby={descriptionId}
        tabIndex={0}
        disabled={disabled}
        onClick={handleClick}
        onKeyDown={handleKeyDown}
        className={cn(
          'relative inline-flex h-6 w-11 shrink-0 cursor-pointer rounded-full transition-colors duration-200',
          'focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[var(--ring)] focus-visible:ring-offset-2',
          'disabled:cursor-not-allowed disabled:opacity-50',
          checked ? 'bg-[var(--primary)]' : 'bg-[var(--border)]'
        )}
      >
        <span
          aria-hidden="true"
          className={cn(
            'pointer-events-none inline-block h-5 w-5 rounded-full bg-white shadow-sm transition-transform duration-200',
            'translate-y-0.5',
            checked ? 'translate-x-5' : 'translate-x-0.5'
          )}
        />
      </button>

      {(label || description) && (
        <div className="flex flex-col">
          {label && (
            <label
              htmlFor={toggleId}
              className={cn(
                'text-sm font-medium text-[var(--foreground)] cursor-pointer',
                disabled && 'cursor-not-allowed opacity-50'
              )}
            >
              {label}
            </label>
          )}
          {description && (
            <p
              id={descriptionId}
              className="text-sm text-[var(--muted-foreground)]"
            >
              {description}
            </p>
          )}
        </div>
      )}
    </div>
  );
}

export { Toggle };
export type { ToggleProps };
