"use client";

import { useId, useMemo, useState, type KeyboardEvent, type PointerEvent } from "react";
import type { ThresholdPoint } from "@/lib/types";
import { formatMetric } from "@/lib/utils";

/*
 * Precision / recall / F1 for spam as the decision threshold moves.
 * Data: docs/evaluation/threshold_curve.json — out-of-fold predictions on the TRAINING split
 * (5-fold CV). This is the curve the threshold was tuned on; the test set was not used.
 * Series colours are validated (dataviz validate_palette.js) against --color-sheet.
 */
const SERIES = [
  { key: "precision_spam", label: "Precision", color: "var(--color-viz-1)" },
  { key: "recall_spam", label: "Recall", color: "var(--color-viz-2)" },
  { key: "f1_spam", label: "F1", color: "var(--color-viz-3)" },
] as const;

const W = 920;
const H = 340;
const M = { top: 16, right: 72, bottom: 34, left: 44 };
const Y_MIN = 0.88;
const Y_MAX = 1.0;
const Y_TICKS = [0.88, 0.92, 0.96, 1.0];

interface ThresholdChartProps {
  data: ThresholdPoint[];
  threshold: number;
}

export function ThresholdChart({ data, threshold }: ThresholdChartProps) {
  const titleId = useId();
  const xMin = data[0].threshold;
  const xMax = data[data.length - 1].threshold;
  const pw = W - M.left - M.right;
  const ph = H - M.top - M.bottom;
  const x = (v: number) => M.left + ((v - xMin) / (xMax - xMin)) * pw;
  const y = (v: number) => M.top + (1 - (v - Y_MIN) / (Y_MAX - Y_MIN)) * ph;

  const thresholdIndex = useMemo(
    () => data.reduce((best, p, i) => (Math.abs(p.threshold - threshold) < Math.abs(data[best].threshold - threshold) ? i : best), 0),
    [data, threshold],
  );
  const [active, setActive] = useState<number | null>(null);
  const shown = active ?? thresholdIndex;
  const point = data[shown];

  const paths = useMemo(
    () =>
      SERIES.map((s) => ({
        ...s,
        d: data.map((p, i) => `${i === 0 ? "M" : "L"}${x(p.threshold).toFixed(1)},${y(p[s.key]).toFixed(1)}`).join(""),
      })),
    // eslint-disable-next-line react-hooks/exhaustive-deps
    [data],
  );

  const onPointer = (e: PointerEvent<SVGRectElement>) => {
    const rect = e.currentTarget.getBoundingClientRect();
    const rel = (e.clientX - rect.left) / rect.width;
    const value = xMin + rel * (xMax - xMin);
    let idx = Math.round(((value - xMin) / (xMax - xMin)) * (data.length - 1));
    idx = Math.max(0, Math.min(data.length - 1, idx));
    setActive(idx);
  };

  const onKey = (e: KeyboardEvent<SVGSVGElement>) => {
    const step = e.shiftKey ? 10 : 1;
    if (e.key === "ArrowRight") setActive(Math.min(data.length - 1, shown + step));
    else if (e.key === "ArrowLeft") setActive(Math.max(0, shown - step));
    else if (e.key === "Home") setActive(0);
    else if (e.key === "End") setActive(data.length - 1);
    else return;
    e.preventDefault();
  };

  // End labels, nudged apart only if they'd overlap.
  const last = data[data.length - 1];
  const ends = SERIES.map((s) => ({ ...s, yPos: y(last[s.key]) })).sort((a, b) => a.yPos - b.yPos);
  for (let i = 1; i < ends.length; i++) {
    if (ends[i].yPos - ends[i - 1].yPos < 13) ends[i].yPos = ends[i - 1].yPos + 13;
  }

  const tableRows = data.filter(
    (p, i) => Math.abs((p.threshold * 100) % 5) < 1e-6 || Math.abs((p.threshold * 100) % 5 - 5) < 1e-6 || i === thresholdIndex,
  );

  return (
    <figure className="space-y-3">
      <figcaption id={titleId} className="space-y-1">
        <p className="text-[15px] font-medium text-ink">Moving the threshold trades precision for recall</p>
        <p className="text-[13px] text-ink-3">
          Spam metrics across thresholds, from cross-validated predictions on the training split
          (the test set was not used). Hover, or focus and use ← →.
        </p>
      </figcaption>

      <ul className="flex flex-wrap gap-x-5 gap-y-1 text-[12px] text-ink-2" aria-hidden="true">
        {SERIES.map((s) => (
          <li key={s.key} className="flex items-center gap-1.5">
            <span className="h-0.5 w-4" style={{ background: s.color }} />
            {s.label}
          </li>
        ))}
        <li className="flex items-center gap-1.5">
          <span className="w-4 border-t-[1.5px] border-dashed border-thresh" />
          Chosen threshold
        </li>
      </ul>

      <div className="relative">
        <svg
          viewBox={`0 0 ${W} ${H}`}
          className="block h-auto w-full overflow-visible focus-visible:outline-2 focus-visible:outline-offset-4"
          role="img"
          aria-labelledby={titleId}
          aria-describedby={`${titleId}-readout`}
          tabIndex={0}
          onKeyDown={onKey}
        >
          {Y_TICKS.map((t) => (
            <g key={t}>
              <line x1={M.left} x2={W - M.right} y1={y(t)} y2={y(t)} stroke="var(--color-rule)" strokeWidth={1} />
              <text x={M.left - 8} y={y(t)} dy="0.32em" textAnchor="end" className="fill-ink-3 font-mono text-[11px]">
                {t.toFixed(2)}
              </text>
            </g>
          ))}
          {[0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8].map((t) => (
            <text key={t} x={x(t)} y={H - M.bottom + 18} textAnchor="middle" className="fill-ink-3 font-mono text-[11px]">
              {t.toFixed(1)}
            </text>
          ))}
          <text x={M.left + pw / 2} y={H - 2} textAnchor="middle" className="fill-ink-3 text-[11px]">
            decision threshold
          </text>

          {/* Reference: chosen threshold */}
          <line
            x1={x(threshold)}
            x2={x(threshold)}
            y1={M.top}
            y2={H - M.bottom}
            stroke="var(--color-thresh)"
            strokeWidth={1.5}
            strokeDasharray="6 4"
          />
          <text x={x(threshold) + 6} y={H - M.bottom - 8} className="fill-thresh font-mono text-[11px]">
            {threshold} chosen
          </text>

          {paths.map((p) => (
            <path key={p.key} d={p.d} fill="none" stroke={p.color} strokeWidth={2} strokeLinejoin="round" strokeLinecap="round" />
          ))}

          {ends.map((s) => (
            <text key={s.key} x={W - M.right + 8} y={s.yPos} dy="0.32em" className="fill-ink-2 text-[12px]">
              {s.label}
            </text>
          ))}

          {/* Crosshair + markers */}
          <line x1={x(point.threshold)} x2={x(point.threshold)} y1={M.top} y2={H - M.bottom} stroke="var(--color-ink)" strokeWidth={1} opacity={0.35} />
          {SERIES.map((s) => (
            <circle
              key={s.key}
              cx={x(point.threshold)}
              cy={y(point[s.key])}
              r={4.5}
              fill={s.color}
              stroke="var(--color-sheet)"
              strokeWidth={2}
            />
          ))}

          <rect
            x={M.left}
            y={M.top}
            width={pw}
            height={ph}
            fill="transparent"
            onPointerMove={onPointer}
            onPointerLeave={() => setActive(null)}
          />
        </svg>

        <div
          className="pointer-events-none absolute top-2 min-w-[9.5rem] border border-rule-strong bg-sheet px-3 py-2 text-[12px] shadow-[0_1px_0_rgba(0,0,0,0.04)]"
          style={{
            left: `${(x(point.threshold) / W) * 100}%`,
            transform: point.threshold > (xMin + xMax) / 2 ? "translateX(calc(-100% - 12px))" : "translateX(12px)",
          }}
          aria-hidden="true"
        >
          <p className="mb-1 font-mono text-[11px] text-ink-3">threshold {point.threshold.toFixed(3)}</p>
          {SERIES.map((s) => (
            <p key={s.key} className="flex items-center justify-between gap-4">
              <span className="flex items-center gap-1.5 text-ink-3">
                <span className="h-0.5 w-3" style={{ background: s.color }} />
                {s.label}
              </span>
              <span className="font-mono font-medium text-ink tnum">{formatMetric(point[s.key])}</span>
            </p>
          ))}
          <p className="mt-1 flex justify-between gap-4 border-t border-rule pt-1 text-ink-3">
            <span>False alarm rate</span>
            <span className="font-mono text-ink tnum">{(point.ham_fpr * 100).toFixed(2)}%</span>
          </p>
        </div>
      </div>

      <p id={`${titleId}-readout`} className="sr-only" aria-live="polite">
        At threshold {point.threshold.toFixed(3)}: precision {formatMetric(point.precision_spam)}, recall{" "}
        {formatMetric(point.recall_spam)}, F1 {formatMetric(point.f1_spam)}, false alarm rate{" "}
        {(point.ham_fpr * 100).toFixed(2)} percent.
      </p>

      <details className="group text-[13px]">
        <summary className="cursor-pointer text-ink-2 underline decoration-rule-strong underline-offset-4 hover:text-ink">
          Show as a table
        </summary>
        <div className="mt-3 max-h-72 overflow-auto border border-rule">
          <table className="w-full text-left font-mono text-[12px] tnum">
            <caption className="sr-only">Spam precision, recall, F1 and false alarm rate by threshold</caption>
            <thead className="sticky top-0 bg-sheet text-ink-3">
              <tr>
                {["Threshold", "Precision", "Recall", "F1", "False alarms"].map((h) => (
                  <th key={h} scope="col" className="border-b border-rule px-3 py-2 font-normal">
                    {h}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {tableRows.map((p) => (
                <tr key={p.threshold} className={p.threshold === data[thresholdIndex].threshold ? "bg-thresh-wash" : ""}>
                  <td className="px-3 py-1.5">{p.threshold.toFixed(2)}</td>
                  <td className="px-3 py-1.5">{formatMetric(p.precision_spam)}</td>
                  <td className="px-3 py-1.5">{formatMetric(p.recall_spam)}</td>
                  <td className="px-3 py-1.5">{formatMetric(p.f1_spam)}</td>
                  <td className="px-3 py-1.5">{(p.ham_fpr * 100).toFixed(2)}%</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </details>
    </figure>
  );
}
