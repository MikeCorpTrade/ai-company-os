"use client";

import { useRef, useState, useSyncExternalStore } from "react";

import type { WriteFailure, WriteResult } from "@/lib/api";

/** Sous la limite de 1 Mio des Server Actions et de l'API : au-delà, Next.js coupe sans expliquer. */
const MAX_REQUEST_BYTES = 1_000_000;

const subscribe = () => () => {};

/** Faux jusqu'au chargement du JavaScript : un formulaire envoyé avant perdrait la saisie. */
export function useReady(): boolean {
  return useSyncExternalStore(
    subscribe,
    () => true,
    () => false,
  );
}

/**
 * Lance une écriture à la fois. Après un succès, `pending` reste vrai : la page va changer, et un
 * second clic ne doit rien renvoyer. Si elle ne change pas, appeler `reset`.
 */
export function useWrite() {
  const busy = useRef(false);
  const [pending, setPending] = useState(false);
  const [failure, setFailure] = useState<WriteFailure | null>(null);

  function reset() {
    busy.current = false;
    setPending(false);
    setFailure(null);
  }

  async function write<Args extends unknown[], T>(
    action: (...args: Args) => Promise<WriteResult<T>>,
    ...args: Args
  ): Promise<{ value: T } | null> {
    if (busy.current) {
      return null;
    }
    busy.current = true;
    setPending(true);
    setFailure(null);
    const result = await send(action, args);
    if (result.status === "ok") {
      return { value: result.value };
    }
    busy.current = false;
    setPending(false);
    setFailure(result);
    return null;
  }

  return { write, reset, pending, failure };
}

async function send<Args extends unknown[], T>(
  action: (...args: Args) => Promise<WriteResult<T>>,
  args: Args,
): Promise<WriteResult<T>> {
  if (new Blob([JSON.stringify(args)]).size > MAX_REQUEST_BYTES) {
    return { status: "refused", code: "payload_too_large", fields: [] };
  }
  try {
    return await action(...args);
  } catch {
    return {
      status: "uncertain",
      reason:
        "le dashboard n'a pas répondu correctement ; si cela se répète, copiez votre saisie et rechargez la page",
    };
  }
}
