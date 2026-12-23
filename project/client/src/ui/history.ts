// Undo and redo for scenario edits (usability rule 10).
import { useCallback, useReducer } from "react";

export type History<T> = { past: T[]; present: T; future: T[] };

type Action<T> = { type: "set"; value: T } | { type: "update"; with: (present: T) => T } | { type: "undo" } | { type: "redo" } | { type: "reset"; value: T };

export function historyReducer<T>(h: History<T>, a: Action<T>): History<T> {
  switch (a.type) {
    case "set":
      return Object.is(a.value, h.present) ? h : { past: [...h.past, h.present], present: a.value, future: [] };
    case "update":
      return historyReducer(h, { type: "set", value: a.with(h.present) });
    case "undo":
      if (!h.past.length) return h;
      return { past: h.past.slice(0, -1), present: h.past[h.past.length - 1], future: [h.present, ...h.future] };
    case "redo":
      if (!h.future.length) return h;
      return { past: [...h.past, h.present], present: h.future[0], future: h.future.slice(1) };
    case "reset":
      return { past: [], present: a.value, future: [] };
  }
}

export function useHistory<T>(initial: T) {
  const [h, dispatch] = useReducer(historyReducer<T>, { past: [], present: initial, future: [] });
  return {
    value: h.present,
    set: useCallback((value: T) => dispatch({ type: "set", value }), []),
    /** An edit of whatever the value is when it is applied: safe from callbacks that ran late. */
    update: useCallback((fn: (present: T) => T) => dispatch({ type: "update", with: fn }), []),
    undo: useCallback(() => dispatch({ type: "undo" }), []),
    redo: useCallback(() => dispatch({ type: "redo" }), []),
    reset: useCallback((value: T) => dispatch({ type: "reset", value }), []),
    canUndo: h.past.length > 0,
    canRedo: h.future.length > 0,
  };
}
