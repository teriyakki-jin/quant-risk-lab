export const LOADING_STEPS = [
  'Fetching market data',
  'Normalizing prices',
  'Calculating portfolio risk',
  'Cross-validating results',
  'Finalizing risk audit',
] as const

export function loadingStepAt(index: number): string {
  return LOADING_STEPS[Math.min(Math.max(index, 0), LOADING_STEPS.length - 1)]
}
