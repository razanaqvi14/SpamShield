import { readFileSync } from "node:fs";
import path from "node:path";
import { describe, expect, it } from "vitest";
import { MODEL } from "@/lib/staticMetrics";

/*
 * Every metric on the site is rendered from frontend/src/data/*.json. These tests fail if
 * those snapshots drift from the Phase 2 artifacts they were copied from, so the UI can
 * never show numbers the training run did not produce.
 */
const FRONTEND = path.resolve(__dirname, "../../..");
const REPO = path.resolve(FRONTEND, "..");

const PAIRS: Array<[string, string]> = [
  ["src/data/model_metadata.json", "artifacts/model_metadata.json"],
  ["src/data/cv_results.json", "docs/evaluation/cv_results.json"],
  ["src/data/test_evaluation.json", "docs/evaluation/test_evaluation.json"],
  ["src/data/threshold_curve.json", "docs/evaluation/threshold_curve.json"],
];

const readJson = (p: string) => JSON.parse(readFileSync(p, "utf-8")) as unknown;

describe("evaluation snapshot integrity", () => {
  it.each(PAIRS)("%s matches %s", (snapshot, source) => {
    expect(readJson(path.join(FRONTEND, snapshot))).toEqual(readJson(path.join(REPO, source)));
  });

  it("exposes the verified held-out confusion matrix", () => {
    const cm = MODEL.metrics.holdout_test_tuned.confusion_matrix;
    expect(cm.tn + cm.fp + cm.fn + cm.tp).toBe(MODEL.metrics.holdout_test_tuned.support_total);
    expect(MODEL.metrics.holdout_test_tuned.support_total).toBe(MODEL.training_config.test_rows);
  });

  it("uses the same decision threshold everywhere", () => {
    expect(MODEL.metrics.holdout_test_tuned.threshold).toBe(MODEL.decision_threshold);
    expect(MODEL.thresholdCurve.some((p) => p.threshold === MODEL.decision_threshold)).toBe(true);
  });
});
