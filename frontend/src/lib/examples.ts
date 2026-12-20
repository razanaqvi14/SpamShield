/**
 * Example messages for the detector.
 *
 * These are ORIGINAL messages written for this demo, not rows from the UCI training or
 * test data, so trying them does not replay memorised examples. `intent` is what a human
 * would call the message; it is not the model's prediction. The appointment reminder is
 * included on purpose: it is legitimate, but the model flags it as spam (see Limitations).
 */
export interface ExampleMessage {
  id: string;
  label: string;
  intent: "spam" | "legitimate";
  note?: string;
  text: string;
}

export const EXAMPLE_MESSAGES: ExampleMessage[] = [
  {
    id: "prize",
    label: "Prize lure",
    intent: "spam",
    text: "Congratulations! Your number was selected for a £500 shopping voucher. Reply CLAIM or call 09058094521 before midnight. T&Cs apply, 18+ only.",
  },
  {
    id: "delivery",
    label: "Parcel fee scam",
    intent: "spam",
    text: "Your parcel is on hold due to an unpaid £1.99 delivery fee. Pay now at royal-post-redelivery.info to avoid it being returned.",
  },
  {
    id: "running-late",
    label: "Running late",
    intent: "legitimate",
    text: "Running about 15 minutes late, traffic on the ring road is awful. Order me a flat white if you get there first?",
  },
  {
    id: "appointment",
    label: "Appointment reminder",
    intent: "legitimate",
    note: "Known hard case",
    text: "Your appointment with Dr Patel is confirmed for Tue 14 May at 10:40. Reply C to cancel or call 0161 496 0000 to rearrange.",
  },
];
