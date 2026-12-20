import { act, render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { MessageDetector } from "@/components/detector/MessageDetector";
import { ApiStatusIndicator } from "@/components/layout/ApiStatusIndicator";
import { ApiStatusProvider } from "@/components/providers/ApiStatusProvider";
import { EXAMPLE_MESSAGES } from "@/lib/examples";
import { jsonResponse, makePrediction } from "@/test/fixtures";

type Handler = (init?: RequestInit) => Promise<Response> | Response;

let routes: Record<string, Handler>;

beforeEach(() => {
  routes = {
    "/health": () =>
      jsonResponse({ status: "ok", service: "x", version: "2", model: { loaded: true }, database: { configured: true, checked: false } }),
    "/api/predict": () => jsonResponse(makePrediction()),
    "/api/feedback": () => jsonResponse({ feedback_id: "f", prediction_id: "p", corrected_label: "ham", agrees_with_prediction: false, created_at: "", message: "" }, 201),
  };
  vi.spyOn(globalThis, "fetch").mockImplementation(async (input, init) => {
    const path = new URL(String(input)).pathname;
    const handler = routes[path];
    if (!handler) throw new Error(`unexpected request ${path}`);
    return handler(init);
  });
});

afterEach(() => vi.restoreAllMocks());

function renderDetector() {
  return render(
    <ApiStatusProvider>
      <ApiStatusIndicator />
      <MessageDetector />
    </ApiStatusProvider>,
  );
}

describe("MessageDetector", () => {
  it("keeps Analyse disabled until there is text, and counts characters", async () => {
    const user = userEvent.setup();
    renderDetector();
    const analyse = screen.getByRole("button", { name: "Analyse message" });
    expect(analyse).toBeDisabled();

    await user.type(screen.getByLabelText("Message"), "Hi there");
    expect(analyse).toBeEnabled();
    expect(screen.getByText(/^8 \/ 5,000/)).toBeInTheDocument();
  });

  it("fills an example, analyses it and shows a SPAM verdict with evidence", async () => {
    const user = userEvent.setup();
    renderDetector();

    await user.click(screen.getByRole("button", { name: /Prize lure/ }));
    expect(screen.getByLabelText("Message")).toHaveValue(EXAMPLE_MESSAGES[0].text);

    await user.click(screen.getByRole("button", { name: "Analyse message" }));

    const verdict = await screen.findByRole("heading", { name: "Spam" });
    expect(verdict).toBeInTheDocument();
    expect(screen.getByRole("img", { name: /Spam score 0\.998/ })).toBeInTheDocument();
    expect(screen.getByText("‹phone›")).toBeInTheDocument();
    expect(screen.getByText("Contains phone number or shortcode")).toBeInTheDocument();
    expect(screen.getByText("6.2 ms")).toBeInTheDocument();
  });

  it("renders the NOT SPAM state", async () => {
    routes["/api/predict"] = () =>
      jsonResponse(makePrediction({ label: "ham", display_label: "NOT SPAM", is_spam: false, spam_probability: 0.01, ham_probability: 0.99 }));
    const user = userEvent.setup();
    renderDetector();
    await user.type(screen.getByLabelText("Message"), "See you at 7");
    await user.click(screen.getByRole("button", { name: "Analyse message" }));
    expect(await screen.findByRole("heading", { name: "Not spam" })).toBeInTheDocument();
  });

  it("submits with Ctrl+Enter", async () => {
    const user = userEvent.setup();
    renderDetector();
    await user.type(screen.getByLabelText("Message"), "Ping");
    await user.keyboard("{Control>}{Enter}{/Control}");
    expect(await screen.findByRole("heading", { name: "Spam" })).toBeInTheDocument();
  });

  it("sends feedback linked to the prediction id and confirms it", async () => {
    let body: unknown;
    routes["/api/feedback"] = (init) => {
      body = JSON.parse(String(init?.body));
      return jsonResponse({}, 201);
    };
    const user = userEvent.setup();
    renderDetector();
    await user.type(screen.getByLabelText("Message"), "Win cash");
    await user.click(screen.getByRole("button", { name: "Analyse message" }));

    const group = await screen.findByRole("group", { name: "Was this prediction correct?" });
    await user.click(within(group).getByRole("button", { name: "No, it's legitimate" }));

    expect(await screen.findByText("Thanks, recorded.")).toBeInTheDocument();
    expect(body).toEqual({ prediction_id: makePrediction().prediction_id, corrected_label: "ham" });
  });

  it("treats duplicate feedback (409) as already recorded", async () => {
    routes["/api/feedback"] = () => jsonResponse({ detail: "dup", error_code: "HTTP_409" }, 409);
    const user = userEvent.setup();
    renderDetector();
    await user.type(screen.getByLabelText("Message"), "Win cash");
    await user.click(screen.getByRole("button", { name: "Analyse message" }));
    await user.click(await screen.findByRole("button", { name: "Yes" }));
    expect(await screen.findByText(/already recorded/)).toBeInTheDocument();
  });

  it("explains that feedback is unavailable when the prediction was not logged", async () => {
    routes["/api/predict"] = () => jsonResponse(makePrediction({ logged: false, prediction_id: null }));
    const user = userEvent.setup();
    renderDetector();
    await user.type(screen.getByLabelText("Message"), "Win cash");
    await user.click(screen.getByRole("button", { name: "Analyse message" }));
    expect(await screen.findByText(/database couldn.t be reached/)).toBeInTheDocument();
    expect(screen.queryByRole("group", { name: "Was this prediction correct?" })).not.toBeInTheDocument();
  });

  it("shows the API's validation message without a retry button", async () => {
    routes["/api/predict"] = () =>
      jsonResponse({ detail: "Message must not be empty or whitespace-only.", error_code: "VALIDATION_ERROR" }, 422);
    const user = userEvent.setup();
    renderDetector();
    await user.type(screen.getByLabelText("Message"), "x");
    await user.click(screen.getByRole("button", { name: "Analyse message" }));
    const alert = await screen.findByRole("alert");
    expect(alert).toHaveTextContent("Message must not be empty or whitespace-only.");
    expect(within(alert).queryByRole("button", { name: "Try again" })).not.toBeInTheDocument();
  });

  it("recovers from a network failure via Try again", async () => {
    let calls = 0;
    routes["/api/predict"] = () => {
      calls += 1;
      if (calls === 1) throw new TypeError("Failed to fetch");
      return jsonResponse(makePrediction());
    };
    const user = userEvent.setup();
    renderDetector();
    await user.type(screen.getByLabelText("Message"), "Win cash");
    await user.click(screen.getByRole("button", { name: "Analyse message" }));

    const alert = await screen.findByRole("alert");
    expect(alert).toHaveTextContent(/Couldn't reach the API/);
    expect(screen.getByText("API offline")).toBeInTheDocument();
    await user.click(within(alert).getByRole("button", { name: "Try again" }));
    expect(await screen.findByRole("heading", { name: "Spam" })).toBeInTheDocument();
  });

  it("shows the cold-start notice for slow responses and can be cancelled", async () => {
    vi.useFakeTimers({ shouldAdvanceTime: true });
    routes["/api/predict"] = (init) =>
      new Promise((_resolve, reject) =>
        init?.signal?.addEventListener("abort", () => reject(new DOMException("aborted", "AbortError"))),
      );
    const user = userEvent.setup({ advanceTimers: vi.advanceTimersByTime });
    renderDetector();
    await user.type(screen.getByLabelText("Message"), "Win cash");
    await user.click(screen.getByRole("button", { name: "Analyse message" }));

    await act(async () => {
      await vi.advanceTimersByTimeAsync(4_000);
    });
    expect(screen.getByText(/The API is starting up/)).toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: "Cancel" }));
    await waitFor(() => expect(screen.getByText(/Nothing analysed yet/)).toBeInTheDocument());
  });

  it("marks a result as stale after the message is edited", async () => {
    const user = userEvent.setup();
    renderDetector();
    const input = screen.getByLabelText("Message");
    await user.type(input, "Win cash");
    await user.click(screen.getByRole("button", { name: "Analyse message" }));
    await screen.findByRole("heading", { name: "Spam" });
    await user.type(input, " now");
    expect(screen.getByText(/edited since this result/)).toBeInTheDocument();
  });
});
