export type ReadinessInput = {
  income: number;
  essentials: number;
  debtPayment: number;
  liquidSavings: number;
  goalAmount: number;
  goalSavings: number;
  goalMonths: number;
  riskAnswer: 'can-fall' | 'fixed' | 'unsure';
};

export const emptyReadiness: ReadinessInput = {
  income: 0, essentials: 0, debtPayment: 0, liquidSavings: 0,
  goalAmount: 0, goalSavings: 0, goalMonths: 12, riskAnswer: 'unsure',
};

const clamp = (value: number) => Math.min(1, Math.max(0, value));

// An illustrative learning rubric. Scores are not financial advice or a credit rating.
export function assessReadiness(input: ReadinessInput) {
  const amounts = [input.income, input.essentials, input.debtPayment, input.liquidSavings, input.goalAmount, input.goalSavings];
  if (amounts.some((value) => !Number.isFinite(value) || value < 0 || value > 1e12) ||
      !Number.isInteger(input.goalMonths) || input.goalMonths < 1 || input.goalMonths > 600 ||
      input.goalAmount <= 0 || input.goalSavings > input.liquidSavings ||
      !['can-fall', 'fixed', 'unsure'].includes(input.riskAnswer)) {
    throw new RangeError('Enter valid non-negative amounts, a positive goal, and a timeline of 1–600 months. Goal savings must be part of liquid savings.');
  }
  const monthlyOutgo = input.essentials + input.debtPayment;
  const surplus = input.income - monthlyOutgo;
  // Goal savings are already allocated and unavailable for the emergency buffer.
  const availableBuffer = input.liquidSavings - input.goalSavings;
  const bufferMonths = monthlyOutgo > 0 ? availableBuffer / monthlyOutgo : null;
  const debtRatio = input.income > 0 ? input.debtPayment / input.income : null;
  const components = [
    { label: 'Emergency buffer', max: 35, fraction: bufferMonths === null ? 0 : clamp(bufferMonths / 6) },
    { label: 'Monthly cash flow', max: 25, fraction: input.income > 0 ? clamp(surplus / input.income / 0.2) : 0 },
    { label: 'Debt payment load', max: 20, fraction: debtRatio === null ? 0 : clamp(1 - debtRatio / 0.4) },
    { label: 'Goal horizon', max: 10, fraction: clamp(input.goalMonths / 36) },
    { label: 'Understanding price risk', max: 10, fraction: input.riskAnswer === 'can-fall' ? 1 : 0 },
  ].map(({ label, max, fraction }) => ({ label, max, points: Math.round(max * fraction) }));
  const score = components.reduce((sum, component) => sum + component.points, 0);
  const requiredMonthly = Math.max(0, input.goalAmount - input.goalSavings) / input.goalMonths;
  return { score, components, surplus, bufferMonths, debtRatio, requiredMonthly,
    goalGap: Math.max(0, requiredMonthly - Math.max(0, surplus)),
    band: score >= 75 ? 'Stronger foundation' : score >= 50 ? 'Building foundation' : 'Foundation needs attention' };
}
