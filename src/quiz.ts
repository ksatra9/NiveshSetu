export const correctAnswers = [0, 1] as const;
export type QuestionIndex = 0 | 1;
export type Answer = { first: number | null; current: number | null };
export type Answers = [Answer, Answer];

export function emptyAnswers(): Answers {
  return [{ first: null, current: null }, { first: null, current: null }];
}

export function recordAnswer(answers: Answers, index: QuestionIndex, choice: number): Answers {
  const updated: Answers = [...answers];
  updated[index] = { first: answers[index].first ?? choice, current: choice };
  return updated;
}
