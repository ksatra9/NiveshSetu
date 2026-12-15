import { useEffect, useRef, useState } from 'react';
import { LAST_STEP } from './finance.ts';

export function useTimeline(position: number, setPosition: (value: number) => void, onSettle: (value: number) => void) {
  const frame = useRef<number | null>(null);
  const [playing, setPlaying] = useState(false);

  function cancel() {
    if (frame.current !== null) cancelAnimationFrame(frame.current);
    frame.current = null;
    setPlaying(false);
  }

  useEffect(() => () => {
    if (frame.current !== null) cancelAnimationFrame(frame.current);
  }, []);

  function move(value: number) {
    cancel();
    setPosition(value);
  }

  function settle(value: number) {
    const step = Math.round(Math.min(LAST_STEP, Math.max(0, value)));
    move(step);
    onSettle(step);
  }

  function play() {
    cancel();
    if (window.matchMedia('(prefers-reduced-motion: reduce)').matches) {
      settle(LAST_STEP);
      return;
    }
    setPlaying(true);
    setPosition(0);
    const began = performance.now();
    function animate(now: number) {
      const progress = Math.min(1, Math.max(0, (now - began - 200) / 900));
      if (progress === 1) {
        settle(LAST_STEP);
        return;
      }
      setPosition(progress * LAST_STEP);
      frame.current = requestAnimationFrame(animate);
    }
    frame.current = requestAnimationFrame(animate);
  }

  return { position, playing, move, settle, play };
}
