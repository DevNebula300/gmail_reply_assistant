import { useCallback, useEffect, useState } from "react";
import {
  api,
  config,
  GenerateRepliesRequest,
  GenerateRepliesResponse,
  Length,
  setAuthToken,
  ThreadContext,
  Tone,
  UserSession,
} from "../lib/api-client";

export function useSession() {
  const [session, setSession] = useState<UserSession | null>(null);
  const [loading, setLoading] = useState(true);
  const [connecting, setConnecting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const refresh = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const data = await api.getSession();
      setSession(data);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load session");
      setSession(null);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    refresh();
  }, [refresh]);

  const login = useCallback(async () => {
    setConnecting(true);
    setError(null);
    try {
      const { authorization_url } = await api.startGoogleAuth();

      // ── Upfront URL validation ────────────────────────────────────────────
      // If the backend env is misconfigured (empty GOOGLE_CLIENT_ID), the URL
      // will be missing client_id and Google will show "invalid_request" instead
      // of the consent screen.  Surface this as a clear developer-facing error.
      if (!authorization_url) {
        throw new Error("Backend returned an empty authorization URL. Check backend logs.");
      }
      if (!authorization_url.startsWith("https://accounts.google.com")) {
        // Mock mode or unexpected URL — skip the OAuth window
        if (config.useMockApi) {
          await setAuthToken("mock_session_token_dev2026");
          const s = await api.getSession();
          setSession(s);
          return;
        }
        throw new Error(`Unexpected authorization URL: "${authorization_url}"`);
      }
      const parsed = new URL(authorization_url);
      if (!parsed.searchParams.get("client_id")) {
        throw new Error(
          "Backend OAuth URL is missing client_id. " +
          "Ensure GOOGLE_CLIENT_ID is set in backend/.env and the container was restarted.",
        );
      }
      // ─────────────────────────────────────────────────────────────────────

      if (typeof chrome === "undefined" || !chrome.runtime?.sendMessage) {
        throw new Error("Chrome extension API is not available.");
      }

      // Delegate the auth window to the background service worker (see background.ts).
      // The background opens a popup window, waits for the backend callback to load,
      // reads the JWT from the page body, stores it, then broadcasts AUTH_COMPLETE.
      const token = await new Promise<string>((resolve, reject) => {
        const TIMEOUT_MS = 5 * 60 * 1000; // 5-minute ceiling

        const timer = setTimeout(() => {
          cleanupListener();
          reject(new Error("Sign-in timed out. Please try again."));
        }, TIMEOUT_MS);

        function cleanupListener() {
          clearTimeout(timer);
          chrome.runtime.onMessage.removeListener(onAuthComplete);
        }

        function onAuthComplete(msg: { type?: string; token?: string; error?: string }) {
          if (msg?.type !== "AUTH_COMPLETE") return;
          cleanupListener();
          if (msg.token) {
            resolve(msg.token);
          } else {
            reject(new Error(msg.error ?? "Authentication failed."));
          }
        }

        chrome.runtime.onMessage.addListener(onAuthComplete);

        // Tell the background to open the auth popup.
        void chrome.runtime.sendMessage({ type: "LAUNCH_AUTH", authorization_url });
      });

      // Background already wrote the token to chrome.storage.local, but we
      // also call setAuthToken to keep localStorage in sync for non-Chrome envs.
      await setAuthToken(token);
      const updatedSession = await api.getSession();
      setSession(updatedSession);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Authentication failed");
    } finally {
      setConnecting(false);
    }
  }, []);

  const logout = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      await api.logout();
      setSession(null);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Logout failed");
    } finally {
      setLoading(false);
    }
  }, []);

  return { session, loading, connecting, error, login, logout, refresh };
}

export function useActiveThread() {
  const [threadId, setThreadId] = useState<string | null>(
    config.useMockApi ? "thread_mock_001" : null,
  );

  useEffect(() => {
    if (typeof chrome === "undefined") {
      return;
    }

    if (chrome.storage?.session) {
      chrome.storage.session.get("activeThreadId").then((result) => {
        if (typeof result.activeThreadId === "string") {
          setThreadId(result.activeThreadId);
        } else if (result.activeThreadId === null) {
          setThreadId(null);
        }
      });
    }

    const storageListener = (
      changes: { [key: string]: chrome.storage.StorageChange },
      areaName: string,
    ) => {
      if (areaName === "session" && changes.activeThreadId) {
        const newValue = changes.activeThreadId.newValue;
        setThreadId(typeof newValue === "string" ? newValue : null);
      }
    };

    const messageListener = (message: { type?: string; threadId?: string | null }) => {
      if (message?.type === "THREAD_CHANGED" || message?.type === "OPEN_SIDE_PANEL") {
        setThreadId(typeof message.threadId === "string" ? message.threadId : null);
      }
    };

    if (chrome.storage?.onChanged) {
      chrome.storage.onChanged.addListener(storageListener);
    }
    if (chrome.runtime?.onMessage) {
      chrome.runtime.onMessage.addListener(messageListener);
    }

    return () => {
      if (chrome.storage?.onChanged) {
        chrome.storage.onChanged.removeListener(storageListener);
      }
      if (chrome.runtime?.onMessage) {
        chrome.runtime.onMessage.removeListener(messageListener);
      }
    };
  }, []);

  return threadId;
}

export function useThreadContext(threadId: string | null) {
  const [context, setContext] = useState<ThreadContext | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const refresh = useCallback(() => {
    if (!threadId) {
      setContext(null);
      setLoading(false);
      setError(null);
      return;
    }

    setLoading(true);
    setError(null);
    api
      .getThreadContext(threadId)
      .then(setContext)
      .catch((err: Error) => setError(err.message))
      .finally(() => setLoading(false));
  }, [threadId]);

  useEffect(() => {
    refresh();
  }, [refresh]);

  return { context, loading, error, refresh };
}

export function useGenerateReplies(threadId: string | null, fingerprint?: string) {
  const [tone, setTone] = useState<Tone>("professional");
  const [length, setLength] = useState<Length>("medium");
  const [language, setLanguage] = useState<string>("en");
  const [instruction, setInstruction] = useState("");
  const [result, setResult] = useState<GenerateRepliesResponse | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const generate = useCallback(async () => {
    if (loading) {
      return;
    }

    if (!threadId) {
      setError("No active thread selected in Gmail.");
      return;
    }

    if (!fingerprint) {
      setError("Thread context fingerprint missing. Please select an active thread.");
      return;
    }

    setLoading(true);
    setError(null);
    try {
      const payload: GenerateRepliesRequest = {
        thread_id: threadId,
        tone,
        length,
        language,
        ...(instruction.trim() ? { instruction: instruction.trim() } : {}),
        thread_fingerprint: fingerprint,
      };
      const response = await api.generateReplies(payload);
      setResult(response);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Generation failed");
    } finally {
      setLoading(false);
    }
  }, [threadId, tone, length, language, instruction, fingerprint, loading]);

  return {
    tone,
    setTone,
    length,
    setLength,
    language,
    setLanguage,
    instruction,
    setInstruction,
    result,
    loading,
    error,
    generate,
  };
}

export function usePreferences() {
  const [preferences, setPreferences] = useState<import("../lib/api-client").StyleProfile | null>(null);
  const [loading, setLoading] = useState(false);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const data = await api.getStyleProfile();
      setPreferences(data);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load preferences");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    load();
  }, [load]);

  const save = useCallback(async (newPrefs: import("../lib/api-client").StyleProfile) => {
    setSaving(true);
    setError(null);
    try {
      const data = await api.updateStyleProfile(newPrefs);
      setPreferences(data);
      return true;
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to save preferences");
      return false;
    } finally {
      setSaving(false);
    }
  }, []);

  return { preferences, loading, saving, error, load, save };
}

export function useRewrite() {
  const [result, setResult] = useState<import("../lib/api-client").RewriteDraftResponse | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const rewrite = useCallback(async (text: string, mode: import("../lib/api-client").RewriteMode) => {
    if (loading) return;
    setLoading(true);
    setError(null);
    try {
      const payload = { text, mode };
      const response = await api.rewriteDraft(payload);
      setResult(response);
      return response;
    } catch (err) {
      setError(err instanceof Error ? err.message : "Rewrite failed");
      return null;
    } finally {
      setLoading(false);
    }
  }, [loading]);

  return { result, loading, error, rewrite };
}

export function useDrafts() {
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const upsert = useCallback(async (payload: import("../lib/api-client").UpsertDraftRequest) => {
    if (loading) return;
    setLoading(true);
    setError(null);
    try {
      const response = await api.upsertDraft(payload);
      return response;
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to save draft");
      return null;
    } finally {
      setLoading(false);
    }
  }, [loading]);

  return { loading, error, upsert };
}
