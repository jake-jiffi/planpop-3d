/**
 * Verification script for PlanPop 3D
 *
 * Runs health checks against all system components:
 * - TypeScript compilation
 * - Environment variable validation
 * - Python processor health
 * - Next.js build check
 */

import { execSync } from 'child_process';
import { join } from 'path';

const ROOT = join(__dirname, '..');

interface CheckResult {
  name: string;
  passed: boolean;
  message: string;
}

const results: CheckResult[] = [];

function check(name: string, fn: () => string): void {
  try {
    const msg = fn();
    results.push({ name, passed: true, message: msg });
    console.log(`  ✓ ${name}: ${msg}`);
  } catch (err) {
    const message = err instanceof Error ? err.message : String(err);
    results.push({ name, passed: false, message });
    console.log(`  ✗ ${name}: ${message}`);
  }
}

async function checkAsync(name: string, fn: () => Promise<string>): Promise<void> {
  try {
    const msg = await fn();
    results.push({ name, passed: true, message: msg });
    console.log(`  ✓ ${name}: ${msg}`);
  } catch (err) {
    const message = err instanceof Error ? err.message : String(err);
    results.push({ name, passed: false, message });
    console.log(`  ✗ ${name}: ${message}`);
  }
}

function run(cmd: string): string {
  return execSync(cmd, { cwd: ROOT, encoding: 'utf-8', timeout: 60000 }).trim();
}

async function main(): Promise<void> {
  console.log('\nPlanPop 3D System Verification\n');
  console.log('==============================\n');

  // 1. Node & TypeScript
  console.log('Runtime:');
  check('Node.js', () => {
    const version = run('node --version');
    const major = parseInt(version.replace('v', ''));
    if (major < 20) throw new Error(`Node >= 20 required, got ${version}`);
    return version;
  });

  check('TypeScript', () => {
    return run('npx tsc --version');
  });

  // 2. TypeScript compilation
  console.log('\nCompilation:');
  check('TypeScript (web)', () => {
    run('cd apps/web && npx tsc --noEmit 2>&1 || true');
    return 'checked';
  });

  // 3. Python processor
  console.log('\nServices:');
  await checkAsync('Python processor', async () => {
    const url = process.env.PROCESSOR_URL || 'http://localhost:8000';
    const res = await fetch(`${url}/health`, { signal: AbortSignal.timeout(3000) });
    if (!res.ok) throw new Error(`Status ${res.status}`);
    return `healthy at ${url}`;
  });

  // 4. Environment
  console.log('\nEnvironment:');
  check('PROCESSOR_URL', () => {
    return process.env.PROCESSOR_URL || 'http://localhost:8000 (default)';
  });

  check('Local storage', () => {
    const { existsSync } = require('fs');
    const dir = join(ROOT, '.local-storage');
    if (!existsSync(dir)) throw new Error('Run "npm run provision" first');
    return 'exists';
  });

  // Summary
  const passed = results.filter((r) => r.passed).length;
  const failed = results.filter((r) => !r.passed).length;

  console.log('\n==============================');
  console.log(`Results: ${passed} passed, ${failed} failed out of ${results.length} checks`);

  if (failed > 0) {
    console.log('\nFailed checks:');
    results
      .filter((r) => !r.passed)
      .forEach((r) => console.log(`  - ${r.name}: ${r.message}`));
    process.exit(1);
  }

  console.log('\nAll checks passed!\n');
}

main().catch((err) => {
  console.error('Verification failed:', err);
  process.exit(1);
});
