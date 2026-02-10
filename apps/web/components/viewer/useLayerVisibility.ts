'use client';

import { useState, useCallback, useMemo } from 'react';

export type GroupState = 'all' | 'none' | 'mixed';

export interface LayerGroup {
  name: string;
  displayName: string;
  items: string[];
}

export interface UseLayerVisibilityReturn {
  /** Current visibility for each mesh name */
  visibility: Record<string, boolean>;
  /** Toggle single item visibility */
  toggleItem: (meshName: string) => void;
  /** Set single item visibility */
  setItemVisibility: (meshName: string, visible: boolean) => void;
  /** Toggle entire group visibility */
  toggleGroup: (groupName: string) => void;
  /** Set entire group visibility */
  setGroupVisibility: (groupName: string, visible: boolean) => void;
  /** Show all items */
  showAll: () => void;
  /** Hide all items */
  hideAll: () => void;
  /** Get visibility state for a group (all/none/mixed) */
  getGroupState: (group: LayerGroup) => GroupState;
  /** Grouped mesh names */
  groups: LayerGroup[];
  /** Set mesh names from loaded model */
  setMeshNames: (names: string[]) => void;
}

/**
 * Groups mesh names by their prefix (e.g., wall_0, wall_1 -> "Walls" group)
 */
function groupMeshNames(names: string[]): LayerGroup[] {
  const groupMap = new Map<string, string[]>();

  // Define display names and sort order
  const groupConfig: Record<string, { displayName: string; order: number }> = {
    wall: { displayName: 'Walls', order: 1 },
    floor: { displayName: 'Floor', order: 2 },
    ceiling: { displayName: 'Ceiling', order: 3 },
    window: { displayName: 'Windows', order: 4 },
    door: { displayName: 'Doors', order: 5 },
    furniture: { displayName: 'Furniture', order: 6 },
    fixture: { displayName: 'Fixtures', order: 7 },
  };

  for (const name of names) {
    // Extract group prefix from name (e.g., "wall_3" -> "wall", "floor" -> "floor")
    const match = name.match(/^(\w+?)(?:_\d+)?$/);
    if (match) {
      const groupKey = match[1].toLowerCase();
      if (!groupMap.has(groupKey)) {
        groupMap.set(groupKey, []);
      }
      groupMap.get(groupKey)!.push(name);
    }
  }

  // Convert to array and sort
  const groups: LayerGroup[] = [];
  for (const [key, items] of groupMap) {
    const config = groupConfig[key];
    groups.push({
      name: key,
      displayName: config?.displayName || key.charAt(0).toUpperCase() + key.slice(1) + 's',
      items: items.sort((a, b) => {
        // Sort by numeric suffix if present
        const numA = parseInt(a.match(/_(\d+)$/)?.[1] || '0');
        const numB = parseInt(b.match(/_(\d+)$/)?.[1] || '0');
        return numA - numB;
      }),
    });
  }

  // Sort groups by configured order
  groups.sort((a, b) => {
    const orderA = groupConfig[a.name]?.order ?? 100;
    const orderB = groupConfig[b.name]?.order ?? 100;
    return orderA - orderB;
  });

  return groups;
}

export function useLayerVisibility(
  initialShowCeiling: boolean = true
): UseLayerVisibilityReturn {
  const [meshNames, setMeshNamesState] = useState<string[]>([]);
  const [visibility, setVisibility] = useState<Record<string, boolean>>({});

  // Group mesh names
  const groups = useMemo(() => groupMeshNames(meshNames), [meshNames]);

  // Set mesh names and initialize visibility
  const setMeshNames = useCallback((names: string[]) => {
    setMeshNamesState(names);
    // Initialize all as visible, except ceiling respects initialShowCeiling
    const initialVisibility: Record<string, boolean> = {};
    for (const name of names) {
      // Match any mesh that belongs to the ceiling group (e.g., "ceiling", "ceiling_0", "ceiling_1")
      const nameLower = name.toLowerCase();
      const isCeiling = nameLower === 'ceiling' || nameLower.startsWith('ceiling_');
      if (isCeiling) {
        initialVisibility[name] = initialShowCeiling;
      } else {
        initialVisibility[name] = true;
      }
    }
    setVisibility(initialVisibility);
  }, [initialShowCeiling]);

  // Toggle single item
  const toggleItem = useCallback((meshName: string) => {
    setVisibility((prev) => ({
      ...prev,
      [meshName]: !prev[meshName],
    }));
  }, []);

  // Set single item visibility
  const setItemVisibility = useCallback((meshName: string, visible: boolean) => {
    setVisibility((prev) => ({
      ...prev,
      [meshName]: visible,
    }));
  }, []);

  // Get group state
  const getGroupState = useCallback((group: LayerGroup): GroupState => {
    const visibleCount = group.items.filter((item) => visibility[item]).length;
    if (visibleCount === 0) return 'none';
    if (visibleCount === group.items.length) return 'all';
    return 'mixed';
  }, [visibility]);

  // Toggle group visibility
  const toggleGroup = useCallback((groupName: string) => {
    const group = groups.find((g) => g.name === groupName);
    if (!group) return;

    const currentState = getGroupState(group);
    // If all visible or mixed, hide all. If none visible, show all.
    const newVisible = currentState === 'none';

    setVisibility((prev) => {
      const updated = { ...prev };
      for (const item of group.items) {
        updated[item] = newVisible;
      }
      return updated;
    });
  }, [groups, getGroupState]);

  // Set group visibility
  const setGroupVisibility = useCallback((groupName: string, visible: boolean) => {
    const group = groups.find((g) => g.name === groupName);
    if (!group) return;

    setVisibility((prev) => {
      const updated = { ...prev };
      for (const item of group.items) {
        updated[item] = visible;
      }
      return updated;
    });
  }, [groups]);

  // Show all
  const showAll = useCallback(() => {
    setVisibility((prev) => {
      const updated = { ...prev };
      for (const name of meshNames) {
        updated[name] = true;
      }
      return updated;
    });
  }, [meshNames]);

  // Hide all
  const hideAll = useCallback(() => {
    setVisibility((prev) => {
      const updated = { ...prev };
      for (const name of meshNames) {
        updated[name] = false;
      }
      return updated;
    });
  }, [meshNames]);

  return {
    visibility,
    toggleItem,
    setItemVisibility,
    toggleGroup,
    setGroupVisibility,
    showAll,
    hideAll,
    getGroupState,
    groups,
    setMeshNames,
  };
}
