// Keys (usability rule 12): F full-screen map, Esc cancels placing,
// Ctrl+Z undo, Ctrl+Y redo. Letters are ignored while typing.
import { useEffect } from "react";

export type KeyHandlers = { fullScreen?: () => void; cancel?: () => void; undo?: () => void; redo?: () => void };

function typing(t: EventTarget | null): boolean {
  const el = t as HTMLElement | null;
  return !!el && (el.tagName === "INPUT" || el.tagName === "TEXTAREA" || el.tagName === "SELECT" || el.isContentEditable);
}

export function handleKey(e: KeyboardEvent, h: KeyHandlers): boolean {
  const ctrl = e.ctrlKey || e.metaKey;
  const k = e.key.toLowerCase();
  if (k === "escape") { h.cancel?.(); return !!h.cancel; }
  if (ctrl && k === "z" && !e.shiftKey) { h.undo?.(); return !!h.undo; }
  if (ctrl && (k === "y" || (k === "z" && e.shiftKey))) { h.redo?.(); return !!h.redo; }
  if (!ctrl && !e.altKey && k === "f" && !typing(e.target)) { h.fullScreen?.(); return !!h.fullScreen; }
  return false;
}

export function useKeys(h: KeyHandlers) {
  useEffect(() => {
    const on = (e: KeyboardEvent) => { if (handleKey(e, h)) e.preventDefault(); };
    window.addEventListener("keydown", on);
    return () => window.removeEventListener("keydown", on);
  }, [h]);
}
