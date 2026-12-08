import { fmtMoney } from './odds'

export type OnboardingStep = 1 | 2 | 3
export type StepStatus = 'done' | 'current' | 'upcoming'

export interface ArrivalState {
  signedIn: boolean
  hasCode: boolean
  joined: boolean
}

export const ONBOARDING_STEPS: readonly { step: OnboardingStep; label: string }[] = [
  { step: 1, label: 'Invite code' },
  { step: 2, label: 'Create account' },
  { step: 3, label: 'Start betting' },
]

export function resolveOnboardingStep(a: ArrivalState): OnboardingStep | null {
  if (a.joined) return null
  if (a.signedIn) return 3
  if (a.hasCode) return 2
  return 1
}

export function onboardingStepStatuses(current: OnboardingStep): StepStatus[] {
  return ONBOARDING_STEPS.map(({ step }) => {
    if (step < current) return 'done'
    if (step === current) return 'current'
    return 'upcoming'
  })
}

export interface FundedFigures {
  bankrollCents: number
  bankrollLabel: string
  boosts: number
}

export function fundedFigures(input: { startBankrollCents: number; profitBoostsPerPlayer: number }): FundedFigures {
  return {
    bankrollCents: input.startBankrollCents,
    bankrollLabel: fmtMoney(input.startBankrollCents, { whole: true }),
    boosts: input.profitBoostsPerPlayer,
  }
}
