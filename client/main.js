const authStatus = document.querySelector("#auth-status");
const signIn = document.querySelector("#sign-in");
const signedIn = document.querySelector("#signed-in");
const apiStatus = document.querySelector("#api-status");
const checkApi = document.querySelector("#check-api");
const signOut = document.querySelector("#sign-out");

function loadScript(url, publishableKey) {
  const script = document.createElement("script");
  script.src = url;
  script.crossOrigin = "anonymous";
  if (publishableKey) {
    script.dataset.clerkPublishableKey = publishableKey;
  }

  return new Promise((resolve, reject) => {
    script.onload = resolve;
    script.onerror = () => reject(new Error("Clerk script could not load."));
    document.head.appendChild(script);
  });
}

async function initialize() {
  const response = await fetch("/config");
  if (!response.ok) {
    throw new Error("Client configuration could not load.");
  }
  const { publishableKey } = await response.json();
  if (!/^pk_(test|live)_[A-Za-z0-9+/=]+$/.test(publishableKey)) {
    authStatus.textContent = "Set CLERK_PUBLISHABLE_KEY, then restart the test client.";
    return;
  }

  const domain = atob(publishableKey.split("_")[2]).replace(/\$$/, "");
  const origin = `https://${domain}`;
  await loadScript(`${origin}/npm/@clerk/ui@1/dist/ui.browser.js`);
  await loadScript(`${origin}/npm/@clerk/clerk-js@6/dist/clerk.browser.js`, publishableKey);
  const clerk = window.Clerk;
  await clerk.load({ ui: { ClerkUI: window.__internal_ClerkUICtor } });

  let signInMounted = false;
  function renderAuth() {
    signedIn.hidden = !clerk.isSignedIn;
    signIn.hidden = clerk.isSignedIn;
    if (clerk.isSignedIn) {
      authStatus.textContent = "Signed in.";
      if (signInMounted) {
        clerk.unmountSignIn(signIn);
        signInMounted = false;
      }
    } else {
      authStatus.textContent = "Sign in with Clerk.";
      apiStatus.textContent = "";
      if (!signInMounted) {
        signInMounted = true;
        clerk.mountSignIn(signIn, { routing: "hash", forceRedirectUrl: "/" });
      }
    }
  }

  checkApi.addEventListener("click", async () => {
    checkApi.disabled = true;
    apiStatus.textContent = "Checking the session API…";
    try {
      const token = await clerk.session?.getToken();
      if (!token) {
        apiStatus.textContent = "Sign in again before checking the API.";
        return;
      }
      const response = await fetch("/api/sessions", {
        headers: { Authorization: `Bearer ${token}` },
      });
      apiStatus.textContent = response.ok
        ? "FastAPI accepted your Clerk session."
        : `Session API returned HTTP ${response.status}. Check the FastAPI setup.`;
    } catch {
      apiStatus.textContent = "Could not reach the session API.";
    } finally {
      checkApi.disabled = false;
    }
  });

  signOut.addEventListener("click", async () => {
    signOut.disabled = true;
    try {
      await clerk.signOut();
    } catch {
      authStatus.textContent = "Could not sign out. Try again.";
    } finally {
      signOut.disabled = false;
    }
  });

  clerk.addListener(renderAuth);
  renderAuth();
}

initialize().catch(() => {
  authStatus.textContent = "Clerk could not load. Check the publishable key and network connection.";
});
