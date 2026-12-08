import { DiscordMark } from '@/components/ui/discord-mark'

import { DISCORD_URL } from '@/lib/links'

/**
 * OPS-136: the landing page's one Discord nudge, separate from the
 * feature tile grid. Owner framing: the free community lives in the
 * Discord, alerts and discussion, account or not.
 */
export function DiscordFollowCTA() {
  return (
    <section className="pb-2 pt-14">
      <div className="flex flex-wrap items-center justify-between gap-5 rounded-xl border border-separator-border bg-background-primary-default p-6 shadow-card">
        <div className="flex min-w-0 items-center gap-4">
          <div className="flex size-12 shrink-0 items-center justify-center rounded-xl bg-[#5865f2] text-white">
            <DiscordMark size={26} color="currentColor" />
          </div>
          <div>
            <div className="ui-display mb-1 text-[18px] tracking-[-0.01em]">
              Join the Discord
            </div>
            <p className="times max-w-[52ch] text-body-regular text-text-secondary">
              The free community lives in our Discord: +EV alerts, the daily card, model notes and
              discussion, whether you have an account or not.
            </p>
          </div>
        </div>

        <a
          href={DISCORD_URL}
          target="_blank"
          rel="noopener noreferrer"
          className="btn bg-[#5865f2] text-white"
          style={{ border: '1px solid color-mix(in oklab, #5865f2 70%, white)' }}
        >
          <DiscordMark size={15} color="currentColor" />
          Join the Discord
        </a>
      </div>
    </section>
  )
}
