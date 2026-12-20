import { lessons } from "./content.ts";
export type Progress = { done: number[]; current: number };
export const empty: Progress = { done: [], current: 0 };
const key = "nivesh-lessons-v1";
const valid = (n: number) =>
  Number.isInteger(n) && n >= 0 && n < lessons.length;
export function loadProgress(): Progress {
  try {
    const v = JSON.parse(localStorage.getItem(key) || "null");
    if (valid(v?.current) && Array.isArray(v.done) && v.done.every(valid))
      return { current: v.current, done: Array.from(new Set<number>(v.done)) };
  } catch {}
  return empty;
}
export function saveProgress(v: Progress) {
  try {
    if (v === empty) localStorage.removeItem(key);
    else localStorage.setItem(key, JSON.stringify(v));
    return true;
  } catch {
    return false;
  }
}
export function finish(v: Progress): Progress {
  const done = Array.from(new Set([...v.done, v.current]));
  const next = lessons.findIndex((_, i) => i > v.current && !done.includes(i));
  const first = lessons.findIndex((_, i) => !done.includes(i));
  return { done, current: next >= 0 ? next : first >= 0 ? first : v.current };
}
