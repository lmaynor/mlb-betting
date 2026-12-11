import Link from 'next/link'
import { DISCORD_URL } from '@/lib/links'

/**
 * OPS-136: the home page feature rundown. One tile per surface the site
 * actually has today, each with a plain-language line and a link to the
 * live surface. The Discord tile points at the same invite the rest of
 * the site uses. No contest tile: the contest is invite-only and stays
 * unlinked from the landing page (OPS-119).
 */
const TILES: { title: string; desc: string; href: string; external?: boolean }[] = [
  {
    title: '+EV Scanner',
    desc: 'Every tracked line across the books, flagged where our number beats the price.',
    href: '/ev',
  },
  {
    title: 'Daily Card',
    desc: 'The plays our stack stands behind, published before the games.',
    href: '/picks',
  },
  {
    title: 'Results',
    desc: 'Every pick graded in the open, wins and losses alike.',
    href: '/results',
  },
  {
    title: 'The Models',
    desc: 'A bottom-up model for each market, with its record and how it is graded.',
    href: '/models',
  },
  {
    title: 'Free in the Discord',
    desc: 'Alerts and discussion where the free community lives. No account needed.',
    href: DISCORD_URL,
    external: true,
  },
]

export function FeatureTiles() {
  return (
    <section aria-labelledby="feature-tiles-heading" className="reveal mt-6">
      <h2 id="feature-tiles-heading" className="mb-3 text-headline-bold text-text-primary">
        What you get
      </h2>
      <div className="grid gap-2.5 sm:grid-cols-2 lg:grid-cols-3">
        {TILES.map(t =>
          t.external ? (
            <a
              key={t.title}
              href={t.href}
              target="_blank"
              rel="noopener noreferrer"
              className="card-hover block rounded-xl border border-separator-border bg-background-primary-default p-4 no-underline shadow-card"
            >
              <div className="mb-1 flex items-center justify-between gap-2">
                <span className="text-body-2-bold text-text-primary">{t.title}</span>
                <span aria-hidden className="text-text-secondary">&rarr;</span>
              </div>
              <div className="text-caption-1-regular text-text-secondary">{t.desc}</div>
            </a>
          ) : (
            <Link
              key={t.title}
              href={t.href}
              className="card-hover block rounded-xl border border-separator-border bg-background-primary-default p-4 no-underline shadow-card"
            >
              <div className="mb-1 flex items-center justify-between gap-2">
                <span className="text-body-2-bold text-text-primary">{t.title}</span>
                <span aria-hidden className="text-text-secondary">&rarr;</span>
              </div>
              <div className="text-caption-1-regular text-text-secondary">{t.desc}</div>
            </Link>
          ),
        )}
      </div>
    </section>
  )
}
