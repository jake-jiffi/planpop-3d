'use client';

import Link from 'next/link';
import { usePathname, useRouter } from 'next/navigation';
import { Upload, ArrowLeft } from 'lucide-react';
import { cn } from '@/lib/utils';

interface HeaderProps {
  variant?: 'default' | 'back';
  backHref?: string;
  backLabel?: string;
  children?: React.ReactNode;
}

const NAV_LINKS = [
  { href: '/#how-it-works', label: 'How it works' },
  { href: '/#pricing', label: 'Pricing' },
  { href: '/dashboard', label: 'My projects' },
] as const;

export function Header({ variant = 'default', backHref, backLabel, children }: HeaderProps): JSX.Element {
  const pathname = usePathname();
  const router = useRouter();

  return (
    <header className="sticky top-0 z-40 glass">
      <div className="mx-auto flex h-16 max-w-6xl items-center justify-between px-6 lg:px-8">
        {variant === 'back' ? (
          <div className="flex items-center gap-3">
            <button
              type="button"
              onClick={() => router.push(backHref ?? '/dashboard')}
              className="inline-flex items-center gap-1.5 rounded-lg px-3 py-2 text-sm font-medium text-[var(--muted-foreground)] transition-colors hover:text-[var(--foreground)] hover:bg-[var(--surface-raised)]"
            >
              <ArrowLeft className="h-4 w-4" />
              {backLabel ?? 'Back'}
            </button>
            <div className="h-5 w-px bg-[var(--border)]" />
            <div className="flex items-center gap-3">
              {children}
            </div>
          </div>
        ) : (
          <>
            <div className="flex items-center gap-10">
              <Link href="/" className="text-lg font-bold tracking-tight text-[var(--foreground)]">
                PlanPop <span className="text-[var(--primary)]">3D</span>
              </Link>
              <nav className="hidden items-center gap-8 md:flex">
                {NAV_LINKS.map((link) => {
                  const isActive = pathname === link.href || (link.href === '/dashboard' && pathname.startsWith('/dashboard'));
                  return (
                    <Link
                      key={link.href}
                      href={link.href}
                      className={cn(
                        'text-[13px] font-medium tracking-wide transition-colors',
                        isActive
                          ? 'text-[var(--foreground)]'
                          : 'text-[var(--muted-foreground)] hover:text-[var(--foreground)]'
                      )}
                    >
                      {link.label}
                    </Link>
                  );
                })}
              </nav>
            </div>
            <Link
              href="/upload"
              className="inline-flex items-center gap-2 rounded-full bg-[var(--primary)] px-5 py-2 text-sm font-medium text-[var(--primary-foreground)] transition-all hover:bg-[var(--primary-hover)] hover:shadow-lg"
              style={{ boxShadow: '0 2px 12px -2px var(--primary-glow)' }}
            >
              <Upload className="h-4 w-4" />
              Upload a plan
            </Link>
          </>
        )}
      </div>
    </header>
  );
}
