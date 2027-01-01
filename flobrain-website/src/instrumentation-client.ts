import * as Sentry from "@sentry/nextjs";
import { getSentryClientOptions } from "@/lib/sentry/config";
import { redactAccessTokens } from "@/lib/sentry/redact";

Sentry.init({
  ...getSentryClientOptions(),
  integrations: [
    Sentry.replayIntegration({
      maskAllText: true,
      maskAllInputs: true,
      blockAllMedia: true,
      beforeAddRecordingEvent: (event) => redactAccessTokens(event),
    }),
  ],
  replaysSessionSampleRate: process.env.NODE_ENV === "development" ? 0 : 0.1,
  replaysOnErrorSampleRate: 1.0,
});

export const onRouterTransitionStart = Sentry.captureRouterTransitionStart;
