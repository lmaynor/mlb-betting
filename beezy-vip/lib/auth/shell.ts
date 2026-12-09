/**
 * Self-contained HTML shell served directly by /auth/handoff when the server
 * does not see a Clerk session (e.g. stale __session cookie while __client_uat
 * is set, or a browser that dropped session cookies).
 *
 * Avoids shipping the Next.js + React + Clerk UI bundle just to call
 * window.Clerk.load(), fetch a fresh Bearer JWT, and POST /api/contest-bridge/mint.
 */

const HANDOFF_SCRIPT = `
(function () {
  var connectingEl = document.getElementById('view-connecting');
  var timeoutEl = document.getElementById('view-timeout');
  var haltedEl = document.getElementById('view-halted');
  var portalLink = document.getElementById('timeout-portal-link');
  var retryBtn = document.getElementById('timeout-retry-btn');
  var timeoutContestLink = document.getElementById('timeout-contest-link');
  var haltedBackLink = document.getElementById('halted-back-link');

  var portalUrl =
    'https://accounts.beezy.fyi/sign-in?redirect_url=' +
    encodeURIComponent(window.location.origin + '/auth/handoff');
  portalLink.setAttribute('href', portalUrl);
  retryBtn.addEventListener('click', function () {
    window.location.reload();
  });

  var RECOVERY_KEY = 'beezy_handoff_recovery';
  var settled = false;
  var timer = null;

  function showOnly(targetEl) {
    connectingEl.style.display = targetEl === connectingEl ? 'block' : 'none';
    timeoutEl.style.display = targetEl === timeoutEl ? 'block' : 'none';
    haltedEl.style.display = targetEl === haltedEl ? 'block' : 'none';
  }

  function showTimeout(contestUrl) {
    if (contestUrl) {
      timeoutContestLink.setAttribute('href', contestUrl);
      timeoutContestLink.style.display = 'flex';
    } else {
      timeoutContestLink.style.display = 'none';
    }
    showOnly(timeoutEl);
  }

  function showHalted(contestUrl) {
    if (contestUrl) {
      haltedBackLink.setAttribute('href', contestUrl);
      haltedBackLink.textContent = 'Back to Bowl Bankroll';
    } else {
      haltedBackLink.setAttribute('href', '/');
      haltedBackLink.textContent = 'Back to Beezy';
    }
    showOnly(haltedEl);
  }

  function finish(fn) {
    if (settled) return;
    settled = true;
    if (timer !== null) {
      window.clearTimeout(timer);
      timer = null;
    }
    fn();
  }

  function hasClientRecovery() {
    try {
      return window.sessionStorage.getItem(RECOVERY_KEY) === '1';
    } catch (e) {
      return true;
    }
  }

  function markClientRecovery() {
    try {
      window.sessionStorage.setItem(RECOVERY_KEY, '1');
      return true;
    } catch (e) {
      return false;
    }
  }

  function clearClientRecovery() {
    try {
      window.sessionStorage.removeItem(RECOVERY_KEY);
    } catch (e) {}
  }

  function recoverOrTimeout() {
    finish(function () {
      if (!TRIED_AUTH && !hasClientRecovery() && markClientRecovery()) {
        window.location.replace(portalUrl);
        return;
      }
      showTimeout();
    });
  }

  timer = window.setTimeout(recoverOrTimeout, 6000);

  var script = document.createElement('script');
  script.src = 'https://clerk.beezy.fyi/npm/@clerk/clerk-js@6/dist/clerk.browser.js';
  script.async = true;
  script.crossOrigin = 'anonymous';
  script.setAttribute('data-clerk-publishable-key', CLERK_PUBLISHABLE_KEY);

  script.onerror = function () {
    recoverOrTimeout();
  };

  script.onload = async function () {
    if (settled) return;
    try {
      if (!window.Clerk || typeof window.Clerk.load !== 'function') {
        finish(function () {
          showTimeout();
        });
        return;
      }
      await window.Clerk.load();
      if (settled) return;

      var headers = {};
      if (window.Clerk.session) {
        var token = await window.Clerk.session.getToken({ skipCache: true });
        if (settled) return;
        if (!token) {
          finish(function () {
            showTimeout();
          });
          return;
        }
        headers['Authorization'] = 'Bearer ' + token;
      }

      var res = await fetch('/api/contest-bridge/mint', {
        method: 'POST',
        headers: headers
      });
      if (settled) return;
      var data = await res.json().catch(function () {
        return {};
      });
      if (settled) return;

      if (!res.ok) {
        finish(function () {
          showTimeout(data && data.contestUrl);
        });
        return;
      }
      if (data && data.redirectUrl) {
        finish(function () {
          clearClientRecovery();
          window.location.replace(data.redirectUrl);
        });
        return;
      }
      if (data && data.action === 'bounce' && data.portalUrl) {
        finish(function () {
          window.location.replace(data.portalUrl);
        });
        return;
      }
      if (data && data.action === 'halt') {
        finish(function () {
          showHalted(data.contestUrl);
        });
        return;
      }
      finish(function () {
        showTimeout(data && data.contestUrl);
      });
    } catch (err) {
      finish(function () {
        showTimeout();
      });
    }
  };

  document.head.appendChild(script);
})();
`

function safeJsString(value: string): string {
  return JSON.stringify(value)
    .replace(/</g, '\\u003c')
    .replace(/>/g, '\\u003e')
    .replace(/\u2028/g, '\\u2028')
    .replace(/\u2029/g, '\\u2029')
}

export function handoffShellHtml(publishableKey: string, triedAuth: boolean): string {
  const pkLiteral = safeJsString(publishableKey)
  const triedAuthLiteral = triedAuth ? 'true' : 'false'
  return `<!DOCTYPE html>
<html lang="en" class="dark">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Connecting your Beezy account</title>
  <style>
    *, *::before, *::after { box-sizing: border-box; }
    html, body { margin: 0; padding: 0; background: #090a0f; color: #f3f4f6; font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Helvetica, Arial, sans-serif; -webkit-font-smoothing: antialiased; }
    main { min-height: 100vh; display: flex; align-items: center; justify-content: center; padding: 24px; }
    .card { width: 100%; max-width: 448px; border-radius: 12px; border: 1px solid #1e2230; background: #11131a; padding: 24px; text-align: center; box-shadow: 0 1px 2px rgba(0, 0, 0, 0.25); }
    h1 { margin: 0; font-size: 18px; line-height: 1.4; font-weight: 600; color: #f3f4f6; }
    p { margin: 8px 0 0; font-size: 14px; line-height: 1.5; color: #7d8596; }
    .actions { margin-top: 20px; display: flex; flex-direction: column; gap: 8px; }
    .btn { display: flex; width: 100%; align-items: center; justify-content: center; border-radius: 8px; padding: 10px 16px; font-size: 14px; font-weight: 600; text-decoration: none; cursor: pointer; border: 1px solid transparent; font-family: inherit; }
    .btn-primary { background: #57f287; color: #090a0f; }
    .btn-primary:hover { opacity: 0.92; }
    .btn-ghost { background: transparent; color: #f3f4f6; border-color: #2e3446; }
    .btn-ghost:hover { background: #1b1f2b; }
  </style>
</head>
<body>
  <main>
    <div id="view-connecting" class="card">
      <h1>Connecting your Beezy account...</h1>
      <p>Hold on a moment while we finish signing you in.</p>
    </div>
    <div id="view-timeout" class="card" style="display: none;">
      <h1>Sign-in is taking too long</h1>
      <p>We could not finish connecting your account automatically. Continue directly to Beezy Sign-In or try again.</p>
      <div class="actions">
        <a id="timeout-portal-link" href="#" class="btn btn-primary">Continue to Beezy Sign-In</a>
        <button id="timeout-retry-btn" type="button" class="btn btn-ghost">Try again</button>
        <a id="timeout-contest-link" href="#" class="btn btn-ghost" style="display: none;">Back to Bowl Bankroll</a>
      </div>
    </div>
    <div id="view-halted" class="card" style="display: none;">
      <h1>Your browser blocked sign-in cookies</h1>
      <p>Sign-in could not be completed because your browser did not keep the session cookie. Try opening this page in Safari or Chrome, or signing in with Google or Discord.</p>
      <div class="actions">
        <a id="halted-back-link" href="/" class="btn btn-primary">Back to Beezy</a>
      </div>
    </div>
  </main>
  <script>var CLERK_PUBLISHABLE_KEY = ${pkLiteral};var TRIED_AUTH = ${triedAuthLiteral};${HANDOFF_SCRIPT}</script>
</body>
</html>`
}
