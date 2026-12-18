"use client";

import { useEffect, useState } from "react";

/** An object URL for `blob`, revoked when the blob changes or on unmount. */
export function useObjectUrl(blob: Blob | null | undefined): string | null {
  const [entry, setEntry] = useState<{ blob: Blob; url: string } | null>(null);
  useEffect(() => {
    if (!blob) return;
    // The URL's lifetime must match this effect (created here, revoked in
    // cleanup, StrictMode-safe), so it can't be derived during render.
    const url = URL.createObjectURL(blob);
    // eslint-disable-next-line react-hooks/set-state-in-effect -- publishes the external resource created above
    setEntry({ blob, url });
    return () => {
      URL.revokeObjectURL(url);
      setEntry((current) => (current?.url === url ? null : current));
    };
  }, [blob]);
  return blob && entry?.blob === blob ? entry.url : null;
}
