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
})
