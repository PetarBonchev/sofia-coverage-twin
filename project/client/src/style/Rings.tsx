// The motif: thin concentric isochrone rings (style rule 9).
import { colors } from "./tokens";

export function Rings({ size = 24, count = 3, color = colors.accent }: { size?: number; count?: number; color?: string }) {
  const c = size / 2;
  const step = (c - 1) / count;
  return (
    <svg width={size} height={size} viewBox={`0 0 ${size} ${size}`} aria-hidden="true" focusable="false">
      {Array.from({ length: count }, (_, i) => (
        <circle key={i} cx={c} cy={c} r={step * (i + 1)} fill="none" stroke={color} strokeWidth={1}
          opacity={1 - i * (0.6 / count)} />
      ))}
    </svg>
  );
}
