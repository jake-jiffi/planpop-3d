import Link from 'next/link';
import { Upload, Box, Eye, Shield, Globe, Monitor, ArrowRight, Check } from 'lucide-react';

import { Header } from '@/components/layout/header';

const PRICING_PLANS = [
  { credits: 1, price: '$9.99', perCredit: '$9.99', label: 'Starter', description: '1 plan', featured: false },
  { credits: 10, price: '$79.90', perCredit: '$7.99', label: 'Builder', description: '10 plans', featured: false },
  { credits: 25, price: '$174.90', perCredit: '$6.99', label: 'Pro', description: '25 plans', featured: true },
  { credits: 100, price: '$599.00', perCredit: '$5.99', label: 'Studio', description: '100 plans', featured: false },
] as const;

const STEPS = [
  {
    icon: Upload,
    title: 'Upload your plan',
    description: 'Drag and drop a PDF, PNG, or JPG of your floor plan. That\u2019s all we need.',
  },
  {
    icon: Box,
    title: 'We build the 3D',
    description: 'Our system reads the walls and rooms, then creates a clean 3D model in under two minutes.',
  },
  {
    icon: Eye,
    title: 'Walk through & download',
    description: 'Explore your model in the browser, then download as GLB or OBJ to use anywhere.',
  },
] as const;

const TRUST_SIGNALS = [
  {
    icon: Shield,
    title: 'Private & secure',
    description: 'Your files are encrypted and auto-deleted after 30 days.',
  },
  {
    icon: Monitor,
    title: 'No software needed',
    description: 'Everything runs in your browser. Nothing to install.',
  },
  {
    icon: Globe,
    title: 'Built in Australia',
    description: 'Metric units, AUD pricing. Made for Aussie builders.',
  },
] as const;

export default function HomePage(): React.ReactElement {
  return (
    <div className="flex min-h-screen flex-col bg-[var(--background)] text-[var(--foreground)]">
      <Header />

      <main className="flex-1">
        {/* ─── Hero ─── */}
        <section className="relative overflow-hidden">
          {/* Subtle dot grid */}
          <div
            className="pointer-events-none absolute inset-0 opacity-30"
            style={{
              backgroundImage: 'radial-gradient(circle, var(--muted-foreground) 0.5px, transparent 0.5px)',
              backgroundSize: '32px 32px',
              maskImage: 'radial-gradient(ellipse 60% 50% at 50% 40%, black 10%, transparent 70%)',
              WebkitMaskImage: 'radial-gradient(ellipse 60% 50% at 50% 40%, black 10%, transparent 70%)',
            }}
          />
          {/* Primary glow */}
          <div
            className="pointer-events-none absolute inset-0"
            style={{
              background: 'radial-gradient(ellipse 60% 45% at 50% 25%, var(--primary-glow), transparent)',
            }}
          />

          <div className="relative mx-auto max-w-3xl px-6 pb-32 pt-28 text-center sm:px-8 md:pb-44 md:pt-40">
            <h1 className="animate-fade-in-up text-[2.75rem] font-extrabold leading-[1.08] tracking-tight sm:text-5xl md:text-6xl lg:text-7xl">
              See your floor plan{' '}
              <span className="gradient-text">in 3D</span>
            </h1>
            <p
              className="animate-fade-in-up mx-auto mt-6 max-w-lg text-[1.125rem] leading-relaxed text-[var(--muted-foreground)] sm:mt-7 md:text-xl"
              style={{ animationDelay: '120ms' }}
            >
              Upload a 2D floor plan and get a walkable 3D model in minutes.
              No special software needed.
            </p>
            <div
              className="animate-fade-in-up mt-10 flex flex-col items-center justify-center gap-4 sm:flex-row md:mt-12"
              style={{ animationDelay: '240ms' }}
            >
              <Link
                href="/upload"
                className="inline-flex items-center gap-2.5 rounded-full bg-[var(--primary)] px-8 py-3.5 text-[15px] font-semibold text-[var(--primary-foreground)] shadow-lg transition-all hover:bg-[var(--primary-hover)] hover:shadow-xl"
                style={{ boxShadow: '0 4px 32px -4px var(--primary-glow)' }}
              >
                <Upload className="h-[18px] w-[18px]" />
                Upload a plan
              </Link>
              <Link
                href="#how-it-works"
                className="inline-flex items-center gap-2 rounded-full px-6 py-3.5 text-[15px] font-medium text-[var(--muted-foreground)] transition-colors hover:text-[var(--foreground)]"
              >
                See how it works
                <ArrowRight className="h-4 w-4" />
              </Link>
            </div>
          </div>
        </section>

        {/* ─── How it works ─── */}
        <section id="how-it-works" className="py-28 md:py-36">
          <div className="mx-auto max-w-5xl px-6 sm:px-8 lg:px-12">
            <div className="text-center">
              <p className="text-[13px] font-semibold uppercase tracking-[0.2em] text-[var(--primary)]">How it works</p>
              <h2 className="mt-4 text-3xl font-bold tracking-tight md:text-4xl">
                From flat plan to 3D model
              </h2>
              <p className="mx-auto mt-4 max-w-lg text-[var(--muted-foreground)]">
                Three simple steps. No learning curve.
              </p>
            </div>

            <div className="stagger-children mt-16 grid grid-cols-1 gap-5 md:mt-20 md:grid-cols-3 md:gap-6">
              {STEPS.map((step, index) => (
                <div
                  key={step.title}
                  className="animate-fade-in-up group relative rounded-2xl bg-[var(--surface)] p-8 ring-1 ring-[var(--border)] transition-all duration-300 hover:bg-[var(--surface-raised)] hover:ring-[var(--border-hover)] sm:p-10"
                >
                  <div className="mb-6 inline-flex h-14 w-14 items-center justify-center rounded-2xl bg-[var(--primary-soft)] text-[var(--primary)] transition-colors duration-300 group-hover:bg-[var(--primary)] group-hover:text-[var(--primary-foreground)]">
                    <step.icon className="h-6 w-6" strokeWidth={1.75} />
                  </div>
                  <span className="absolute right-8 top-8 text-sm font-bold text-[var(--muted-foreground)] opacity-20 sm:right-10 sm:top-10">
                    {String(index + 1).padStart(2, '0')}
                  </span>
                  <h3 className="text-lg font-semibold leading-snug">{step.title}</h3>
                  <p className="mt-2.5 text-[15px] leading-relaxed text-[var(--muted-foreground)]">
                    {step.description}
                  </p>
                </div>
              ))}
            </div>
          </div>
        </section>

        {/* ─── Trust signals ─── */}
        <section className="pb-28 md:pb-36">
          <div className="mx-auto max-w-5xl px-6 sm:px-8 lg:px-12">
            <div className="stagger-children grid grid-cols-1 gap-4 sm:grid-cols-3 sm:gap-5">
              {TRUST_SIGNALS.map((signal) => (
                <div
                  key={signal.title}
                  className="animate-fade-in-up flex items-start gap-4 rounded-2xl bg-[var(--surface)] p-6 ring-1 ring-[var(--border)] sm:p-7"
                >
                  <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-[var(--primary-soft)] text-[var(--primary)]">
                    <signal.icon className="h-5 w-5" strokeWidth={1.75} />
                  </div>
                  <div>
                    <h3 className="text-[15px] font-semibold">{signal.title}</h3>
                    <p className="mt-1 text-sm leading-relaxed text-[var(--muted-foreground)]">{signal.description}</p>
                  </div>
                </div>
              ))}
            </div>
          </div>
        </section>

        {/* ─── Pricing ─── */}
        <section id="pricing" className="py-28 md:py-36">
          <div className="mx-auto max-w-5xl px-6 sm:px-8 lg:px-12">
            <div className="text-center">
              <p className="text-[13px] font-semibold uppercase tracking-[0.2em] text-[var(--primary)]">Pricing</p>
              <h2 className="mt-4 text-3xl font-bold tracking-tight md:text-4xl">
                Simple, pay-as-you-go
              </h2>
              <p className="mx-auto mt-4 max-w-md text-[var(--muted-foreground)]">
                One credit = one floor plan converted to 3D. No subscriptions.
              </p>
            </div>

            <div className="stagger-children mx-auto mt-14 grid max-w-4xl grid-cols-1 gap-4 sm:grid-cols-2 md:mt-16 lg:grid-cols-4 lg:gap-3">
              {PRICING_PLANS.map((plan) => (
                <div
                  key={plan.credits}
                  className={`animate-fade-in-up relative flex flex-col rounded-2xl p-7 transition-all duration-300 ${
                    plan.featured
                      ? 'bg-[var(--primary)] text-white shadow-2xl ring-1 ring-white/10 lg:-my-3 lg:p-8'
                      : 'bg-[var(--surface)] ring-1 ring-[var(--border)] hover:bg-[var(--surface-raised)] hover:ring-[var(--border-hover)]'
                  }`}
                  style={plan.featured ? {
                    boxShadow: '0 8px 48px -8px var(--primary-glow)',
                  } : undefined}
                >
                  {plan.featured && (
                    <span className="absolute -top-3 left-1/2 -translate-x-1/2 whitespace-nowrap rounded-full bg-[var(--foreground)] px-4 py-1 text-xs font-bold text-[var(--background)]">
                      Best value
                    </span>
                  )}
                  <div className="mb-5">
                    <h3 className={`text-xs font-bold uppercase tracking-widest ${
                      plan.featured ? 'text-white/70' : 'text-[var(--muted-foreground)]'
                    }`}>
                      {plan.label}
                    </h3>
                    <p className={`mt-3 text-[2rem] font-extrabold tracking-tight leading-none ${
                      plan.featured ? 'text-white' : ''
                    }`}>
                      {plan.price}
                    </p>
                    <p className={`mt-2 text-sm ${
                      plan.featured ? 'text-white/70' : 'text-[var(--muted-foreground)]'
                    }`}>
                      {plan.description}
                    </p>
                  </div>

                  <div className={`mb-6 flex items-center gap-2 text-sm ${
                    plan.featured ? 'text-white/80' : 'text-[var(--muted-foreground)]'
                  }`}>
                    <Check className="h-4 w-4 shrink-0" />
                    <span>{plan.perCredit} per plan</span>
                  </div>

                  <Link
                    href="/upload"
                    className={`mt-auto inline-flex items-center justify-center rounded-full px-5 py-2.5 text-sm font-semibold transition-all ${
                      plan.featured
                        ? 'bg-white text-[var(--primary)] hover:bg-white/90'
                        : 'bg-[var(--primary-soft)] text-[var(--primary)] hover:bg-[var(--primary)] hover:text-white'
                    }`}
                  >
                    Get started
                  </Link>
                </div>
              ))}
            </div>
          </div>
        </section>
      </main>

      {/* ─── Footer ─── */}
      <footer className="border-t border-[var(--border)] py-10">
        <div className="mx-auto max-w-5xl px-6 sm:px-8 lg:px-12">
          <div className="flex flex-col items-center justify-between gap-6 sm:flex-row">
            <Link href="/" className="text-lg font-bold tracking-tight">
              PlanPop <span className="text-[var(--primary)]">3D</span>
            </Link>
            <nav className="flex flex-wrap justify-center gap-8">
              <Link href="#how-it-works" className="text-sm text-[var(--muted-foreground)] transition-colors hover:text-[var(--foreground)]">
                How it works
              </Link>
              <Link href="#pricing" className="text-sm text-[var(--muted-foreground)] transition-colors hover:text-[var(--foreground)]">
                Pricing
              </Link>
              <Link href="/dashboard" className="text-sm text-[var(--muted-foreground)] transition-colors hover:text-[var(--foreground)]">
                My projects
              </Link>
            </nav>
          </div>
          <p className="mt-8 text-center text-xs text-[var(--muted-foreground)] opacity-50">&copy; {new Date().getFullYear()} PlanPop 3D. All rights reserved.</p>
        </div>
      </footer>
    </div>
  );
}
