import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { ConfusionMatrix } from "@/components/sections/performance/ConfusionMatrix";
import { ThresholdChart } from "@/components/sections/performance/ThresholdChart";
import { PredictionResult } from "@/components/results/PredictionResult";
import { MODEL } from "@/lib/staticMetrics";
import { makePrediction } from "@/test/fixtures";

describe("ConfusionMatrix", () => {
  it("renders the verified test counts with plain-language cell names", () => {
    render(<ConfusionMatrix cm={MODEL.metrics.holdout_test_tuned.confusion_matrix} />);
    expect(screen.getByText("903")).toBeInTheDocument();
    expect(screen.getByText("False alarm")).toBeInTheDocument();
    expect(screen.getByText("Missed spam")).toBeInTheDocument();
    expect(screen.getByText("111")).toBeInTheDocument();
  });
});

describe("ThresholdChart", () => {
  it("starts at the chosen threshold and is keyboard-explorable", () => {
    render(<ThresholdChart data={MODEL.thresholdCurve} threshold={MODEL.decision_threshold} />);
    const readout = () => document.querySelector('[aria-live="polite"]')?.textContent ?? "";
    expect(readout()).toMatch(/At threshold 0\.420: precision 0\.977, recall 0\.952, F1 0\.964/);

    const chart = screen.getByRole("img", { name: /Moving the threshold/ });
    fireEvent.keyDown(chart, { key: "End" });
    expect(readout()).toMatch(/At threshold 0\.850/);
    fireEvent.keyDown(chart, { key: "Home" });
    expect(readout()).toMatch(/At threshold 0\.150/);
  });

  it("offers a table view that includes the chosen threshold", () => {
    render(<ThresholdChart data={MODEL.thresholdCurve} threshold={0.42} />);
    expect(screen.getByRole("table", { name: /by threshold/ })).toBeInTheDocument();
    expect(screen.getByRole("cell", { name: "0.42" })).toBeInTheDocument();
  });
});

describe("PredictionResult", () => {
  it("hides the score scale when the model is not calibrated", () => {
    render(
      <PredictionResult
        prediction={makePrediction({ probability_calibrated: false, spam_probability: null, ham_probability: null })}
        roundTripMs={120}
        stale={false}
      />,
    );
    expect(screen.queryByRole("img", { name: /Spam score/ })).not.toBeInTheDocument();
    expect(screen.getByText(/doesn.t produce calibrated probabilities/)).toBeInTheDocument();
  });

  it("flags close calls and truncated input", () => {
    render(
      <PredictionResult
        prediction={makePrediction({ confidence_tier: "low", spam_probability: 0.45, truncated: true, message_length: 6000 })}
        roundTripMs={80}
        stale={false}
      />,
    );
    expect(screen.getByText("Close call.")).toBeInTheDocument();
    expect(screen.getByText("first 5,000 analysed")).toBeInTheDocument();
  });
});
