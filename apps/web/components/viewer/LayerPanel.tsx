'use client';

import { useState } from 'react';
import { cn } from '@/lib/utils';
import type { LayerGroup, GroupState } from './useLayerVisibility';

interface LayerPanelProps {
  /** Grouped mesh data */
  groups: LayerGroup[];
  /** Current visibility for each mesh */
  visibility: Record<string, boolean>;
  /** Toggle single item visibility */
  onToggleItem: (meshName: string) => void;
  /** Toggle group visibility */
  onToggleGroup: (groupName: string) => void;
  /** Get visibility state for a group */
  getGroupState: (group: LayerGroup) => GroupState;
  /** Show all items */
  onShowAll: () => void;
  /** Hide all items */
  onHideAll: () => void;
  /** Whether the panel is open */
  isOpen: boolean;
  /** Callback to toggle panel */
  onToggle: () => void;
}

// Eye icon for visible state
function EyeIcon({ className }: { className?: string }): JSX.Element {
  return (
    <svg
      xmlns="http://www.w3.org/2000/svg"
      width="16"
      height="16"
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth="2"
      strokeLinecap="round"
      strokeLinejoin="round"
      className={className}
    >
      <path d="M2 12s3-7 10-7 10 7 10 7-3 7-10 7-10-7-10-7Z" />
      <circle cx="12" cy="12" r="3" />
    </svg>
  );
}

// EyeOff icon for hidden state
function EyeOffIcon({ className }: { className?: string }): JSX.Element {
  return (
    <svg
      xmlns="http://www.w3.org/2000/svg"
      width="16"
      height="16"
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth="2"
      strokeLinecap="round"
      strokeLinejoin="round"
      className={className}
    >
      <path d="M9.88 9.88a3 3 0 1 0 4.24 4.24" />
      <path d="M10.73 5.08A10.43 10.43 0 0 1 12 5c7 0 10 7 10 7a13.16 13.16 0 0 1-1.67 2.68" />
      <path d="M6.61 6.61A13.526 13.526 0 0 0 2 12s3 7 10 7a9.74 9.74 0 0 0 5.39-1.61" />
      <line x1="2" x2="22" y1="2" y2="22" />
    </svg>
  );
}

// Chevron icon for expand/collapse
function ChevronIcon({ expanded, className }: { expanded: boolean; className?: string }): JSX.Element {
  return (
    <svg
      xmlns="http://www.w3.org/2000/svg"
      width="14"
      height="14"
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth="2"
      strokeLinecap="round"
      strokeLinejoin="round"
      className={cn('transition-transform duration-150', expanded && 'rotate-90', className)}
    >
      <path d="m9 18 6-6-6-6" />
    </svg>
  );
}

// Layers icon for panel toggle button
function LayersIcon({ className }: { className?: string }): JSX.Element {
  return (
    <svg
      xmlns="http://www.w3.org/2000/svg"
      width="18"
      height="18"
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth="2"
      strokeLinecap="round"
      strokeLinejoin="round"
      className={className}
    >
      <path d="m12.83 2.18a2 2 0 0 0-1.66 0L2.6 6.08a1 1 0 0 0 0 1.83l8.58 3.91a2 2 0 0 0 1.66 0l8.58-3.9a1 1 0 0 0 0-1.83Z" />
      <path d="m22 12.5-8.58 3.91a2 2 0 0 1-1.66 0L3 12.5" />
      <path d="m22 17.5-8.58 3.91a2 2 0 0 1-1.66 0L3 17.5" />
    </svg>
  );
}

// X icon for close
function XIcon({ className }: { className?: string }): JSX.Element {
  return (
    <svg
      xmlns="http://www.w3.org/2000/svg"
      width="16"
      height="16"
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth="2"
      strokeLinecap="round"
      strokeLinejoin="round"
      className={className}
    >
      <path d="M18 6 6 18" />
      <path d="m6 6 12 12" />
    </svg>
  );
}

interface VisibilityToggleProps {
  visible: boolean;
  onClick: () => void;
  mixed?: boolean;
  size?: 'sm' | 'md';
}

function VisibilityToggle({ visible, onClick, mixed, size = 'md' }: VisibilityToggleProps): JSX.Element {
  const sizeClasses = size === 'sm' ? 'w-6 h-6' : 'w-7 h-7';

  return (
    <button
      type="button"
      onClick={(e) => {
        e.stopPropagation();
        onClick();
      }}
      className={cn(
        'flex items-center justify-center rounded transition-all duration-150',
        sizeClasses,
        visible ? 'text-slate-200 hover:text-white' : 'text-slate-500 hover:text-slate-400',
        mixed && 'text-slate-400'
      )}
      title={visible ? 'Hide' : 'Show'}
    >
      {visible ? <EyeIcon /> : <EyeOffIcon />}
    </button>
  );
}

interface LayerGroupRowProps {
  group: LayerGroup;
  visibility: Record<string, boolean>;
  groupState: GroupState;
  onToggleGroup: () => void;
  onToggleItem: (name: string) => void;
}

function LayerGroupRow({
  group,
  visibility,
  groupState,
  onToggleGroup,
  onToggleItem,
}: LayerGroupRowProps): JSX.Element {
  const [expanded, setExpanded] = useState(false);
  const hasMultipleItems = group.items.length > 1;

  return (
    <div className="border-b border-white/10 last:border-b-0">
      {/* Group header */}
      <div
        className={cn(
          'flex items-center gap-2 px-3 py-2 cursor-pointer hover:bg-white/5 transition-colors',
          hasMultipleItems && 'cursor-pointer'
        )}
        onClick={() => hasMultipleItems && setExpanded(!expanded)}
      >
        {/* Expand/collapse chevron (only if multiple items) */}
        <div className="w-4 flex justify-center">
          {hasMultipleItems && (
            <ChevronIcon expanded={expanded} className="text-slate-400" />
          )}
        </div>

        {/* Group name and count */}
        <div className="flex-1 flex items-center gap-2">
          <span className="text-[13px] font-medium text-slate-200">
            {group.displayName}
          </span>
          {hasMultipleItems && (
            <span className="text-[11px] text-slate-500">({group.items.length})</span>
          )}
        </div>

        {/* Group visibility toggle */}
        <VisibilityToggle
          visible={groupState !== 'none'}
          mixed={groupState === 'mixed'}
          onClick={onToggleGroup}
        />
      </div>

      {/* Expanded items */}
      {expanded && hasMultipleItems && (
        <div className="bg-black/20">
          {group.items.map((item) => (
            <div
              key={item}
              className="flex items-center gap-2 px-3 py-1.5 pl-9 hover:bg-white/5 transition-colors"
            >
              <span className="flex-1 text-[12px] text-slate-400 truncate">
                {item}
              </span>
              <VisibilityToggle
                visible={visibility[item] ?? true}
                onClick={() => onToggleItem(item)}
                size="sm"
              />
            </div>
          ))}
        </div>
      )}
    </div>
  );
}

export function LayerPanel({
  groups,
  visibility,
  onToggleItem,
  onToggleGroup,
  getGroupState,
  onShowAll,
  onHideAll,
  isOpen,
  onToggle,
}: LayerPanelProps): JSX.Element {
  // Don't render anything if no groups
  if (groups.length === 0) {
    return (
      <button
        type="button"
        onClick={onToggle}
        className="flex items-center justify-center rounded-lg bg-black/60 p-2 text-slate-400 cursor-not-allowed backdrop-blur-sm"
        title="No layers available"
        disabled
      >
        <LayersIcon />
      </button>
    );
  }

  // Toggle button when closed
  if (!isOpen) {
    return (
      <button
        type="button"
        onClick={onToggle}
        className="flex items-center justify-center rounded-lg bg-black/60 p-2 text-slate-300 hover:text-white transition-all duration-150 border-none cursor-pointer backdrop-blur-sm"
        title="Show layer panel"
      >
        <LayersIcon />
      </button>
    );
  }

  // Full panel when open
  return (
    <div className="rounded-lg bg-black/70 backdrop-blur-sm overflow-hidden w-56 max-h-[60vh] flex flex-col">
      {/* Header */}
      <div className="flex items-center justify-between px-3 py-2 border-b border-white/10">
        <span className="text-[13px] font-semibold text-slate-200">Layers</span>
        <div className="flex items-center gap-1">
          <button
            type="button"
            onClick={onShowAll}
            className="text-[11px] text-slate-400 hover:text-white px-1.5 py-0.5 rounded hover:bg-white/10 transition-colors"
            title="Show all layers"
          >
            All
          </button>
          <button
            type="button"
            onClick={onHideAll}
            className="text-[11px] text-slate-400 hover:text-white px-1.5 py-0.5 rounded hover:bg-white/10 transition-colors"
            title="Hide all layers"
          >
            None
          </button>
          <button
            type="button"
            onClick={onToggle}
            className="flex items-center justify-center w-6 h-6 text-slate-400 hover:text-white rounded hover:bg-white/10 transition-colors ml-1"
            title="Close panel"
          >
            <XIcon />
          </button>
        </div>
      </div>

      {/* Groups list */}
      <div className="overflow-y-auto flex-1">
        {groups.map((group) => (
          <LayerGroupRow
            key={group.name}
            group={group}
            visibility={visibility}
            groupState={getGroupState(group)}
            onToggleGroup={() => onToggleGroup(group.name)}
            onToggleItem={onToggleItem}
          />
        ))}
      </div>
    </div>
  );
}
