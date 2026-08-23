export interface EditablePosition {
  symbol: string
  weightPercent: number
}

export interface ApiPosition {
  symbol: string
  weight: number
}

export function normalizePositions(positions: EditablePosition[]): ApiPosition[] {
  return positions.map((position) => ({
    symbol: position.symbol.trim().toUpperCase(),
    weight: position.weightPercent / 100,
  }))
}

export function validatePositions(positions: EditablePosition[]): string | null {
  if (positions.length < 1 || positions.length > 20) {
    return '종목은 1개 이상 20개 이하로 입력해 주세요.'
  }
  const normalized = normalizePositions(positions)
  if (normalized.some((position) => !/^[A-Z0-9.^-]{1,15}$/.test(position.symbol))) {
    return '올바른 티커 심볼을 입력해 주세요.'
  }
  if (normalized.some((position) => position.weight <= 0 || position.weight > 1)) {
    return '각 종목의 비중은 0%보다 크고 100% 이하여야 합니다.'
  }
  if (new Set(normalized.map((position) => position.symbol)).size !== normalized.length) {
    return '중복된 종목이 있습니다.'
  }
  const total = normalized.reduce((sum, position) => sum + position.weight, 0)
  if (Math.abs(total - 1) > 0.000001) {
    return '비중 합계는 100%여야 합니다.'
  }
  return null
}
