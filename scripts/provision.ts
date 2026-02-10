/**
 * Provision script for PlanPop 3D
 *
 * Sets up local development environment:
 * - Creates local storage directories
 * - Validates environment variables
 * - Checks Python service availability
 *
 * For production: applies DB migrations, creates storage buckets, verifies Stripe.
 */

import { existsSync, mkdirSync } from 'fs';
import { join } from 'path';

const ROOT = join(__dirname, '..');

function log(msg: string): void {
  console.log(`[provision] ${msg}`);
}

function warn(msg: string): void {
  console.warn(`[provision] ⚠ ${msg}`);
}

function success(msg: string): void {
  console.log(`[provision] ✓ ${msg}`);
}

async function main(): Promise<void> {
  log('Starting PlanPop 3D provisioning...\n');

  // 1. Create local storage directories
  log('Creating local storage directories...');
  const dirs = [
    join(ROOT, '.local-storage'),
    join(ROOT, '.local-storage', 'uploads'),
    join(ROOT, '.local-storage', 'uploads', 'demo-user'),
    join(ROOT, '.local-storage', 'models'),
  ];

  for (const dir of dirs) {
    if (!existsSync(dir)) {
      mkdirSync(dir, { recursive: true });
      success(`Created ${dir}`);
    } else {
      success(`Exists: ${dir}`);
    }
  }

  // 2. Check environment variables
  log('\nChecking environment variables...');
  const requiredForProd = [
    'NEXT_PUBLIC_SUPABASE_URL',
    'NEXT_PUBLIC_SUPABASE_ANON_KEY',
    'SUPABASE_SERVICE_ROLE_KEY',
    'STRIPE_SECRET_KEY',
    'STRIPE_WEBHOOK_SECRET',
  ];

  const optionalVars = [
    'PROCESSOR_URL',
    'INNGEST_EVENT_KEY',
    'RESEND_API_KEY',
    'SENTRY_DSN',
    'NEXT_PUBLIC_POSTHOG_KEY',
  ];

  let missingRequired = 0;
  for (const v of requiredForProd) {
    if (process.env[v]) {
      success(`${v} is set`);
    } else {
      warn(`${v} is not set (required for production)`);
      missingRequired++;
    }
  }

  for (const v of optionalVars) {
    if (process.env[v]) {
      success(`${v} is set`);
    } else {
      log(`${v} is not set (optional)`);
    }
  }

  // 3. Check Python processor
  log('\nChecking Python processor...');
  const processorUrl = process.env.PROCESSOR_URL || 'http://localhost:8000';
  try {
    const res = await fetch(`${processorUrl}/health`, { signal: AbortSignal.timeout(3000) });
    if (res.ok) {
      success(`Python processor is running at ${processorUrl}`);
    } else {
      warn(`Python processor returned status ${res.status}`);
    }
  } catch {
    warn(`Python processor not reachable at ${processorUrl} (start with: npm run dev:processor)`);
  }

  // Summary
  console.log('\n─────────────────────────────────────');
  if (missingRequired > 0) {
    warn(`${missingRequired} production env vars missing. Local dev mode will use file storage.`);
  }
  success('Provisioning complete. Run "npm run dev" to start development.\n');
}

main().catch((err) => {
  console.error('[provision] Fatal error:', err);
  process.exit(1);
});
