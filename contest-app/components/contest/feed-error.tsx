'use client'

export function FeedErrorCard({ message }: { message: string }) {
  return (
    <div className="min-h-screen flex flex-col" style={{ background: '#090a0f', color: '#f3f4f6' }}>
      <header
        className="flex items-center px-3 sm:px-5"
        style={{ height: 48, borderBottom: '1px solid #1e2230', background: '#090a0f' }}
      >
        <a
          href="https://beezy.fyi"
          className="contest-link inline-flex items-center shrink-0 no-underline mr-3"
          style={{ fontSize: 13, color: '#9ca3af', minHeight: 44 }}
        >
          &larr; beezy
        </a>
        <h1 style={{ fontSize: 18, fontWeight: 700, margin: 0 }}>Bankroll Challenge</h1>
      </header>
      <main className="flex-1 flex items-start justify-center px-4 pt-12">
        <section
          aria-label="Contest unavailable"
          style={{ width: '100%', maxWidth: 420, background: '#11131a', border: '1px solid #ef4444', borderRadius: 8, padding: 18 }}
        >
          <h2 style={{ fontSize: 16, fontWeight: 700, margin: '0 0 6px' }}>Unable to load current lines</h2>
          <p style={{ fontSize: 13, color: '#9ca3af', margin: 0, lineHeight: 1.5 }}>{message}</p>
        </section>
      </main>
    </div>
  )
}
