import { defineBackground } from "wxt/sandbox";

// The API base URL is baked in at build time via Vite env.
const API_BASE: string = import.meta.env.VITE_API_BASE_URL ?? "http://localhost:8000";

// The path that the backend's OAuth callback redirects to.
const AUTH_CALLBACK_PREFIX = `${API_BASE}/auth/google/callback`;

export default defineBackground(() => {
  chrome.runtime.onInstalled.addListener(() => {
    chrome.sidePanel.setPanelBehavior({ openPanelOnActionClick: true });
  });

  chrome.runtime.onMessage.addListener((message, sender) => {
    if (message?.type === "OPEN_SIDE_PANEL" && sender.tab?.id) {
      if (message.threadId) {
        void chrome.storage.session.set({ activeThreadId: message.threadId });
      } else {
        void chrome.storage.session.remove("activeThreadId");
      }
      void chrome.sidePanel.open({ tabId: sender.tab.id });
    } else if (message?.type === "THREAD_CHANGED") {
      if (message.threadId) {
        void chrome.storage.session.set({ activeThreadId: message.threadId });
      } else {
        void chrome.storage.session.remove("activeThreadId");
      }
    } else if (message?.type === "LAUNCH_AUTH") {
      // Side panel delegates the auth window management to the background so
      // it can observe tab navigations and the chrome.scripting API.
      const authUrl = message.authorization_url as string | undefined;
      if (authUrl) {
        void handleAuthLaunch(authUrl);
      } else {
        safeSendMessage({ type: "AUTH_COMPLETE", error: "No authorization URL provided." });
      }
    }
  });

  chrome.tabs.onUpdated.addListener(async (tabId, changeInfo, tab) => {
    if (changeInfo.status !== "complete" || !tab.url?.includes("mail.google.com")) {
      return;
    }

    await chrome.sidePanel.setOptions({
      tabId,
      path: "sidepanel.html",
      enabled: true,
    });
  });
});

// ---------------------------------------------------------------------------
// Auth window management
//
// Why not chrome.identity.launchWebAuthFlow?
//
// launchWebAuthFlow only intercepts redirects to *.chromiumapp.org.
// Our backend uses a server-side callback at http://localhost:8000/auth/google/callback
// which Google redirects to AFTER the user consents. Chrome would navigate the
// auth popup to the backend URL, the backend processes the code and returns the
// JWT as JSON, and launchWebAuthFlow would never resolve because the URL doesn't
// match *.chromiumapp.org.
//
// Instead we:
//   1. Open the Google auth URL in a small popup window (chrome.windows.create).
//   2. Monitor chrome.tabs.onUpdated for the tab to navigate to the backend callback.
//   3. Once the page is loaded (status=complete), use chrome.scripting.executeScript
//      to read document.body.innerText which contains the JWT JSON response.
//   4. Parse the JWT, store it in chrome.storage.local, close the popup, and
//      broadcast AUTH_COMPLETE to the side panel.
// ---------------------------------------------------------------------------

async function handleAuthLaunch(authorizationUrl: string): Promise<void> {
  let authWindow: chrome.windows.Window;
  try {
    authWindow = await chrome.windows.create({
      url: authorizationUrl,
      type: "popup",
      width: 520,
      height: 660,
      focused: true,
    });
  } catch (err) {
    safeSendMessage({
      type: "AUTH_COMPLETE",
      error: `Could not open auth window: ${err instanceof Error ? err.message : String(err)}`,
    });
    return;
  }

  const authWindowId = authWindow.id;
  // Find the initial tab inside the popup window.
  const tabs = authWindow.tabs ?? (await chrome.tabs.query({ windowId: authWindowId }));
  const authTabId = tabs[0]?.id;

  if (!authWindowId || !authTabId) {
    safeSendMessage({ type: "AUTH_COMPLETE", error: "Failed to obtain auth tab reference." });
    return;
  }

  // settled prevents duplicate AUTH_COMPLETE messages if both listeners fire.
  let settled = false;

  function cleanup(): void {
    chrome.tabs.onUpdated.removeListener(onTabUpdated);
    chrome.windows.onRemoved.removeListener(onWindowRemoved);
  }

  async function onTabUpdated(
    tabId: number,
    changeInfo: chrome.tabs.TabChangeInfo,
    tab: chrome.tabs.Tab,
  ): Promise<void> {
    // Only watch the specific tab in our auth popup.
    if (tabId !== authTabId) return;
    // Wait until the page finishes loading.
    if (changeInfo.status !== "complete") return;
    // Only act when the backend callback URL is reached.
    if (!tab.url?.startsWith(AUTH_CALLBACK_PREFIX)) return;
    if (settled) return;
    settled = true;
    cleanup();

    try {
      // The backend callback returns JSON: { "access_token": "eyJ...", "token_type": "bearer" }
      // Chrome renders this as plain text in the page body.
      const results = await chrome.scripting.executeScript({
        target: { tabId: authTabId },
        func: () => document.body.innerText,
      });

      const bodyText = results?.[0]?.result as string | undefined;
      if (!bodyText?.trim()) {
        throw new Error("Empty response body from auth callback.");
      }

      const data = JSON.parse(bodyText) as {
        access_token?: string;
        detail?: string;
        message?: string;
      };

      if (!data.access_token) {
        throw new Error(
          data.detail ?? data.message ?? "Backend callback did not return access_token.",
        );
      }

      // Store the token so getAuthToken() in the side panel can read it immediately.
      await chrome.storage.local.set({ authToken: data.access_token });

      // Close the auth popup gracefully.
      if (authWindowId) {
        chrome.windows.remove(authWindowId).catch(() => { /* already closed */ });
      }

      safeSendMessage({ type: "AUTH_COMPLETE", token: data.access_token });
    } catch (err) {
      if (authWindowId) {
        chrome.windows.remove(authWindowId).catch(() => { /* already closed */ });
      }
      safeSendMessage({
        type: "AUTH_COMPLETE",
        error: `Token extraction failed: ${err instanceof Error ? err.message : String(err)}`,
      });
    }
  }

  function onWindowRemoved(windowId: number): void {
    if (windowId !== authWindowId) return;
    if (settled) return;
    settled = true;
    cleanup();
    // User closed the popup before completing sign-in.
    safeSendMessage({ type: "AUTH_COMPLETE", error: "Sign-in was cancelled." });
  }

  chrome.tabs.onUpdated.addListener(onTabUpdated);
  chrome.windows.onRemoved.addListener(onWindowRemoved);
}

/** Send a message to the side panel, swallowing the "no receiver" error. */
function safeSendMessage(msg: object): void {
  chrome.runtime.sendMessage(msg).catch(() => {
    // The side panel may not be open; ignore.
  });
}
