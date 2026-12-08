import Link from 'next/link'

/**
 * OPS-136: tightened hero. One line saying what beezy is, the Create
 * account call to action, and the standing framing (free to read for
 * now, paywall eventually, free community in the Discord). The perf
 * chart that used to sit beside the headline is gone: the proof lives
 * on the Results page, one tile away.
 */
export function Hero() {
  return (
    <section className="reveal mt-7">
      <div className="overflow-hidden rounded-xl border border-separator-border bg-background-primary-default shadow-card">
        <div className="flex flex-col justify-center p-9">
          <span className="mono mb-4 self-start rounded-full border border-[rgba(87,242,135,0.35)] px-2.5 py-1 text-micro font-semibold text-signal">
            NFL &middot; NBA &middot; NHL &middot; MLB
          </span>

          <h1 className="ui-display hero-h1 mb-3.5 text-[40px] leading-[1.06] tracking-[-0.025em]">
            Stop betting into vig. <span className="text-signal">Strike market dislocations.</span>
          </h1>

          <p className="mb-5 max-w-[56ch] text-body-regular text-text-secondary">
            beezy builds its own number for every tracked market, flags the lines where that number
            beats the book&apos;s price, and grades every pick in public.
          </p>

          <div className="mb-3.5 flex flex-wrap gap-2.5">
            <Link href="/signup" className="btn btn-primary">Create account</Link>
            <Link href="/picks" className="btn btn-ghost">Today&apos;s picks</Link>
          </div>

          <span className="mono text-mini text-text-secondary">
            Free to read for now. The content goes behind a paywall eventually, and the free
            community lives in our Discord.
          </span>
        </div>
      </div>
    </section>
  )
}
