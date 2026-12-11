import nextConfig from '../next.config'

describe('Content-Security-Policy headers', () => {
  it('allows Clerk custom domain scripts while keeping self in script-src', async () => {
    const rules = await nextConfig.headers?.()
    const catchAllRule = rules?.find((rule) => rule.source === '/(.*)')
    expect(catchAllRule).toBeDefined()

    const cspHeader = catchAllRule?.headers.find(
      (header) => header.key === 'Content-Security-Policy'
    )
    expect(cspHeader).toBeDefined()

    const scriptSrc = cspHeader?.value
      .split(';')
      .map((directive) => directive.trim())
      .find((directive) => directive.startsWith('script-src '))
    expect(scriptSrc).toBeDefined()

    const sources = scriptSrc!.split(/\s+/).slice(1)
    expect(sources).toContain('https://clerk.beezy.fyi')
    expect(sources).toContain("'self'")
  })

  it('allows Cloudflare Turnstile (Clerk bot protection) in script-src, frame-src and connect-src', async () => {
    const rules = await nextConfig.headers?.()
    const catchAllRule = rules?.find((rule) => rule.source === '/(.*)')
    const cspHeader = catchAllRule?.headers.find(
      (header) => header.key === 'Content-Security-Policy'
    )
    expect(cspHeader).toBeDefined()

    const directives = cspHeader!.value
      .split(';')
      .map((directive) => directive.trim())
      .filter(Boolean)

    for (const name of ['script-src', 'frame-src', 'connect-src']) {
      const directive = directives.find((d) => d.startsWith(`${name} `))
      expect(directive).toBeDefined()
      const sources = directive!.split(/\s+/).slice(1)
      expect(sources).toContain('https://challenges.cloudflare.com')
      // introducing frame-src/connect-src must not newly block first-party traffic
      expect(sources).toContain("'self'")
    }
  })

  it('allows Clerk Protect in script-src and connect-src', async () => {
    const rules = await nextConfig.headers?.()
    const catchAllRule = rules?.find((rule) => rule.source === '/(.*)')
    const cspHeader = catchAllRule?.headers.find(
      (header) => header.key === 'Content-Security-Policy'
    )
    expect(cspHeader).toBeDefined()

    const directives = cspHeader!.value
      .split(';')
      .map((directive) => directive.trim())
      .filter(Boolean)

    for (const name of ['script-src', 'connect-src']) {
      const directive = directives.find((d) => d.startsWith(`${name} `))
      expect(directive).toBeDefined()
      const sources = directive!.split(/\s+/).slice(1)
      expect(sources).toContain('https://cdn.protect.clerk.com')
    }
  })
})
