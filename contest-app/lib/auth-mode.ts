export const AUTH_DISABLED: boolean =
  process.env.AUTH_DISABLED === '1' && (process.env.VERCEL_ENV ?? process.env.NEXT_PUBLIC_VERCEL_ENV) !== 'production'
