import type { ConfusionMatrixCounts } from "@/lib/types";
import { cn, formatInteger } from "@/lib/utils";

/**
 * 2 × 2 confusion matrix for the held-out test set. Rows are the true class, columns the
 * prediction. Correct cells sit on the diagonal; the two error cells are named in words so
 * the reader never has to decode "FP"/"FN".
 */
export function ConfusionMatrix({ cm }: { cm: ConfusionMatrixCounts }) {
  const hamTotal = cm.tn + cm.fp;
  const spamTotal = cm.fn + cm.tp;

  const cells = [
    { row: "Legitimate", col: "Legitimate", n: cm.tn, of: hamTotal, name: "Correctly passed", correct: true },
    { row: "Legitimate", col: "Spam", n: cm.fp, of: hamTotal, name: "False alarm", correct: false },
    { row: "Spam", col: "Legitimate", n: cm.fn, of: spamTotal, name: "Missed spam", correct: false },
    { row: "Spam", col: "Spam", n: cm.tp, of: spamTotal, name: "Caught", correct: true },
  ];

  return (
    <figure className="space-y-3">
      <figcaption className="space-y-1">
        <p className="text-[15px] font-medium text-ink">Confusion matrix, held-out test set</p>
        <p className="text-[13px] text-ink-3">
          {formatInteger(hamTotal + spamTotal)} messages · percentages are of each true class
        </p>
      </figcaption>

      <table className="w-full table-fixed border-collapse text-left">
        <caption className="sr-only">
          Of {hamTotal} legitimate messages, {cm.tn} were passed and {cm.fp} flagged as spam. Of{" "}
          {spamTotal} spam messages, {cm.tp} were caught and {cm.fn} missed.
        </caption>
        <thead>
          <tr>
            <td className="w-[7.5rem]" />
            <th colSpan={2} scope="colgroup" className="pb-2 text-center eyebrow">
              Predicted
            </th>
          </tr>
          <tr>
            <td />
            {["Legitimate", "Spam"].map((c) => (
              <th key={c} scope="col" className="pb-2 text-center text-[13px] font-medium text-ink-2">
                {c}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {(["Legitimate", "Spam"] as const).map((row) => (
            <tr key={row}>
              <th scope="row" className="pr-3 text-right align-middle text-[13px] font-medium text-ink-2">
                <span className="eyebrow block">Actual</span>
                {row}
              </th>
              {cells
                .filter((c) => c.row === row)
                .map((c) => (
                  <td key={c.col} className="p-0">
                    <div
                      className={cn(
                        "m-[1px] flex aspect-[4/3] flex-col justify-between p-3 sm:p-4",
                        c.correct ? "bg-ink text-paper" : c.n > 0 ? "border border-ink bg-sheet text-ink" : "border border-rule bg-sheet text-ink-3",
                      )}
                    >
                      <span className={cn("text-[12px]", c.correct ? "text-paper/70" : "text-ink-3")}>{c.name}</span>
                      <span>
                        <span className="block font-serif text-[2.25rem] leading-none tnum">{formatInteger(c.n)}</span>
                        <span className={cn("font-mono text-[11px] tnum", c.correct ? "text-paper/70" : "text-ink-3")}>
                          {((c.n / c.of) * 100).toFixed(1)}% of {formatInteger(c.of)}
                        </span>
                      </span>
                    </div>
                  </td>
                ))}
            </tr>
          ))}
        </tbody>
      </table>
    </figure>
  );
}
