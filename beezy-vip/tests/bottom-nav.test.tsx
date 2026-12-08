import { renderToStaticMarkup } from 'react-dom/server'

jest.mock('next/link', () => ({
  __esModule: true,
  default: ({ children, href, ...rest }: { children: React.ReactNode; href: string }) => (
    <a href={href} {...rest}>{children}</a>
  ),
}))

jest.mock('next/navigation', () => ({
  usePathname: () => '/',
}))

import { BottomNav } from '@/components/layout/bottom-nav'

describe('BottomNav', () => {
  it('renders exactly the five slots (Home, Scanner, Daily Card, Results, Menu) with no Contest tab', () => {
    const html = renderToStaticMarkup(<BottomNav />)
    const labels = Array.from(html.matchAll(/<span class="ui-heading">([^<]+)<\/span>/g), m => m[1])
    expect(labels).toEqual(['Home', 'Scanner', 'Daily Card', 'Results', 'Menu'])
    expect(html).not.toContain('Contest')
    expect(html).not.toContain('href="/contest"')
    expect(html).not.toContain('contest.beezy.fyi')
  })
})
