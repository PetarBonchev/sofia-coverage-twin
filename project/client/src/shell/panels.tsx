import { useState, useEffect, type CSSProperties } from "react";
import { useTranslation } from "react-i18next";

const sizes = { left: { min: 224, initial: 272, max: 400 }, right: { min: 274, initial: 310, max: 440 } };
type Side = keyof typeof sizes;
function clamp(side: Side, width: number) {
  const { min, initial, max } = sizes[side];
  return Math.min(max, Math.max(min, Math.round(width) || initial));
}
const read = (side: Side) => clamp(side, Number(localStorage.getItem("sct.width." + side)));

export function usePanels(left: boolean, right: boolean) {
  const { t } = useTranslation();
  const [width, set] = useState(() => ({ left: read("left"), right: read("right") }));
  const [space, resize] = useState(innerWidth);
  useEffect(() => {
    const update = () => resize(innerWidth);
    window.addEventListener("resize", update);
    return () => window.removeEventListener("resize", update);
  }, []);
  const available = space - 540;
  const l = left ? clamp("left", Math.min(width.left, available - (right ? sizes.right.min : 0))) : 0;
  const r = right ? clamp("right", Math.min(width.right, available - l)) : 0;
  const style = { "--left-width": l + "px", "--right-width": r + "px" } as CSSProperties;
  function grip(side: Side, value: number, other: number) {
    if (!value) return null;
    const { initial, min, max } = sizes[side];
    const change = (n: number) => {
      const px = clamp(side, Math.min(n, available - other));
      localStorage.setItem("sct.width." + side, String(px));
      set(prev => ({ ...prev, [side]: px }));
    };
    return <div key={side} role="separator" aria-label={t("model." + side)} tabIndex={0} aria-orientation="vertical"
      aria-valuenow={value} aria-valuemin={min} aria-valuemax={max} title={t("model.drag")}
      className={"panel-grip grip-" + side} data-testid={"resize-" + side}
      onPointerDown={e => { if (!e.button) e.currentTarget.setPointerCapture(e.pointerId); }}
      onPointerMove={e => {
        if (e.currentTarget.hasPointerCapture(e.pointerId)) change(side === "left" ? e.clientX : innerWidth - e.clientX);
      }}
      onDoubleClick={() => change(initial)}
      onKeyDown={e => {
        if (e.key === "Home") change(initial);
        if (e.key === "ArrowLeft" || e.key === "ArrowRight") change(value + ((e.key === "ArrowLeft") === (side === "left") ? -10 : 10));
      }} />;
  }
  return { style, handles: [grip("left", l, r), grip("right", r, l)] };
}
