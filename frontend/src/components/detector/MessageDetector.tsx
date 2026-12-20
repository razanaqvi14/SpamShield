"use client";

import { useCallback, useState } from "react";
import { MessageForm } from "@/components/detector/MessageForm";
import { useApiStatus } from "@/components/providers/ApiStatusProvider";
import { ResultPanel } from "@/components/results/ResultPanel";
import { SectionHeading } from "@/components/ui/SectionHeading";
import type { ApiError } from "@/lib/api";
import { announceTelemetryChange } from "@/lib/events";
import { useDetector } from "@/lib/hooks/useDetector";

export function MessageDetector() {
  const [message, setMessage] = useState("");
  const { markOnline, markOffline } = useApiStatus();

  const onSuccess = useCallback(() => {
    markOnline();
    announceTelemetryChange();
  }, [markOnline]);

  const onError = useCallback(
    (error: ApiError) => {
      // Only connectivity failures say anything about the API being down.
      if (error.kind === "network" || error.kind === "timeout") markOffline();
    },
    [markOffline],
  );

  const { state, analyse, cancel, reset } = useDetector(onSuccess, onError);

  return (
    <section id="detector" aria-labelledby="detector-title" className="scroll-mt-16 py-14 sm:py-20">
      <div className="mx-auto max-w-6xl space-y-10 px-5 sm:px-8">
        <SectionHeading index="01" kicker="Detector" id="detector-title" title="Analyse a message">
          <p>
            Paste an SMS or short text. It is sent to the API, scored once and discarded. The
            model learned from English SMS in a corpus published in 2011, so treat the result
            as a second opinion.
          </p>
        </SectionHeading>

        <div className="grid gap-10 lg:grid-cols-12 lg:gap-12">
          <div className="lg:col-span-5">
            <MessageForm
              message={message}
              onMessageChange={setMessage}
              onAnalyse={() => analyse(message)}
              onClear={() => {
                setMessage("");
                reset();
              }}
              onCancel={cancel}
              loading={state.phase === "loading"}
            />
          </div>
          <div className="lg:col-span-7">
            <ResultPanel
              state={state}
              currentText={message}
              onRetry={() => analyse(message)}
              onFeedbackSubmitted={announceTelemetryChange}
            />
          </div>
        </div>
      </div>
    </section>
  );
}
