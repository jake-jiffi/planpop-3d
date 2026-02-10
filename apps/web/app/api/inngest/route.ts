import { serve } from 'inngest/next';

import { inngest } from '@/lib/inngest/client';
import { convertFloorplan } from '../../../../../inngest/functions/convert-floorplan';

/**
 * Inngest serve endpoint.
 *
 * Exposes GET (dev server UI), POST (event ingestion), and PUT (function
 * registration) handlers that Inngest uses to discover and invoke functions.
 */
export const { GET, POST, PUT } = serve({
  client: inngest,
  functions: [convertFloorplan],
});
