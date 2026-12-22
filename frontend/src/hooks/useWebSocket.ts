"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import {
  WebSocketManager,
  WSEventCallback,
  WSConnectionState,
} from "@/lib/websocket";
import { getTokens } from "@/lib/auth";

export type { WSConnectionState } from "@/lib/websocket";

/** Short signature of access token so the socket reconnects after Phase 1 refresh. */
function tokenSignature(): string {
  const t = getTokens()?.access_token;
  if (!t) return "";
  return `${t.length}:${t.slice(-12)}`;
}

export function useWebSocket(enabled = true) {
  const [connectionState, setConnectionState] =
    useState<WSConnectionState>("idle");
  const managerRef = useRef<WebSocketManager | null>(null);
  const sig = tokenSignature();

  useEffect(() => {
    if (!enabled || typeof window === "undefined") {
      setConnectionState("idle");
      managerRef.current = null;
      return;
    }

    const tokens = getTokens();
    if (!tokens?.access_token) {
      setConnectionState("disconnected");
      managerRef.current = null;
      return;
    }

    const base = process.env.NEXT_PUBLIC_WS_URL || "ws://localhost:8000";
    const wsUrl = `${base.replace(/\/$/, "")}/ws?token=${encodeURIComponent(tokens.access_token)}`;

    const manager = new WebSocketManager(wsUrl, setConnectionState);
    managerRef.current = manager;

    manager.connect().catch(() => {
      setConnectionState("failed");
    });

    return () => {
      manager.disconnect();
      managerRef.current = null;
      setConnectionState("disconnected");
    };
  }, [enabled, sig]);

  const subscribe = useCallback(
    (event: string, callback: WSEventCallback): string | null => {
      const m = managerRef.current;
      if (!m || !m.isSocketOpen()) return null;
      return m.subscribe(event, callback);
    },
    [],
  );

  const unsubscribe = useCallback((event: string, subscriptionId: string) => {
    managerRef.current?.unsubscribe(event, subscriptionId);
  }, []);

  const send = useCallback((data: unknown) => {
    managerRef.current?.send(data);
  }, []);

  return {
    connectionState,
    isConnected: connectionState === "connected",
    subscribe,
    unsubscribe,
    send,
  };
}
