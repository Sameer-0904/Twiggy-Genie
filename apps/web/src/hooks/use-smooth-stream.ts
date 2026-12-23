"use client";

import { useEffect, useRef, useState } from "react";

export interface SmoothStreamResult {
  displayedText: string;
  isRevealing: boolean;
}

/**
 * Smoothly reveals incoming SSE text at ~60fps using adaptive velocity
 * so bursty LLM deltas feel fluid rather than popping in abruptly.
 */
export function useSmoothStream(targetText: string, active: boolean): SmoothStreamResult {
  const [revealedLength, setRevealedLength] = useState<number>(() =>
    active ? 0 : targetText.length,
  );
  const [startedLive] = useState<boolean>(() => active || targetText.length === 0);
  const displayedRef = useRef<number>(active ? 0 : targetText.length);

  const reducedMotion =
    typeof window !== "undefined" &&
    typeof window.matchMedia === "function" &&
    window.matchMedia("(prefers-reduced-motion: reduce)").matches;

  const snapImmediately =
    reducedMotion || targetText.length === 0 || (!active && !startedLive);

  useEffect(() => {
    if (snapImmediately) {
      displayedRef.current = targetText.length;
      return;
    }

    if (targetText.length < displayedRef.current) {
      displayedRef.current = targetText.length;
    }

    if (displayedRef.current >= targetText.length) {
      return;
    }

    let rafId = 0;
    let prevTs = performance.now();

    const step = (now: number) => {
      const dt = Math.min(48, Math.max(8, now - prevTs));
      prevTs = now;

      const backlog = targetText.length - displayedRef.current;
      if (backlog <= 0) {
        return;
      }

      // Advance smoothly at adaptive reading speed: steady on short chunks, quicker when catching up.
      const rateFactor = active ? 0.065 : 0.11;
      const charsPerFrame = Math.max(
        1,
        Math.round((dt / 16.67) * Math.max(1.5, backlog * rateFactor)),
      );
      let nextLen = Math.min(targetText.length, displayedRef.current + charsPerFrame);

      // Nudge forward to include an immediately adjacent space so words land cleanly.
      if (nextLen < targetText.length && targetText[nextLen] === " ") {
        nextLen += 1;
      }

      displayedRef.current = nextLen;
      setRevealedLength(nextLen);

      if (nextLen < targetText.length) {
        rafId = window.requestAnimationFrame(step);
      }
    };

    rafId = window.requestAnimationFrame(step);
    return () => {
      window.cancelAnimationFrame(rafId);
    };
  }, [targetText, active, snapImmediately]);

  const effectiveLength = snapImmediately
    ? targetText.length
    : Math.min(revealedLength, targetText.length);

  return {
    displayedText: targetText.slice(0, effectiveLength),
    isRevealing: Boolean(active || effectiveLength < targetText.length),
  };
}
