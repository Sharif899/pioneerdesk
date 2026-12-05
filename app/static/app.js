/* PioneerDesk frontend: Pi sign-in, ask a question, check a message.
 *
 * Pi sign-in states: signed out, signing in, signed in (verified by
 * the server), signed in (Pi could not confirm it just now), failed.
 * The access token lives only in this page's memory: it is never
 * stored in localStorage, never logged, and cleared on sign-out.
 * Asking questions and checking messages work without signing in.
 */

function esc(text) {
  return String(text)
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;");
}

function linkify(text) {
  return esc(text).replace(
    /(https?:\/\/[^\s]+)/g,
    '<a href="$1" target="_blank" rel="noopener">$1</a>'
  );
}

async function postJSON(path, body) {
  const reply = await fetch(path, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
  const data = await reply.json().catch(() => ({}));
  if (!reply.ok) {
    const err = new Error(data.detail || data.error || ("Request failed: " + reply.status));
    err.status = reply.status;
    throw err;
  }
  return data;
}

/* ------------------------------------------------------------------ */
/* Pi sign-in                                                          */
/* ------------------------------------------------------------------ */

const signinButton = document.getElementById("signin-button");
const signinStatus = document.getElementById("signin-status");
const signinNote = document.getElementById("signin-note");

/* The Pi JS SDK loads from https://sdk.minepi.com/pi-sdk.js (see the
 * script tag in index.html). Pi Browser does not inject window.Pi;
 * without that script there is no sign-in at all. */
const piSdkAvailable = typeof window.Pi !== "undefined";
let sdkReady = false;
let accessToken = null;
let signedInUsername = null;

function setSigninState(state, username) {
  signinStatus.classList.remove("ok", "warn", "err");
  if (state === "signed-out") {
    signinStatus.textContent = "Not signed in.";
    signinButton.textContent = "Sign in with Pi";
    signinButton.disabled = false;
    signinNote.hidden = true;
    signinNote.textContent = "";
  } else if (state === "signing-in") {
    signinStatus.textContent = "Signing in with Pi…";
    signinButton.textContent = "Signing in…";
    signinButton.disabled = true;
    signinNote.hidden = true;
  } else if (state === "signed-in") {
    signinStatus.classList.add("ok");
    signinStatus.textContent = "Signed in as @" + username + " — confirmed by Pi.";
    signinButton.textContent = "Sign out of this app";
    signinButton.disabled = false;
    signinNote.hidden = false;
    signinNote.textContent =
      "Signing out only clears the sign-in on this page. It does not sign you out of Pi itself.";
  } else if (state === "signed-in-unverified") {
    signinStatus.classList.add("warn");
    signinStatus.textContent =
      "Signed in as @" + username +
      ", but Pi could not confirm it just now. You can keep using the app; nothing here needs a confirmed sign-in.";
    signinButton.textContent = "Check again";
    signinButton.disabled = false;
    signinNote.hidden = true;
  } else if (state === "failed") {
    signinStatus.classList.add("err");
    signinStatus.textContent =
      "Sign-in did not work. Please try again.";
    signinButton.textContent = "Try signing in again";
    signinButton.disabled = false;
    signinNote.hidden = true;
  } else if (state === "unavailable") {
    signinStatus.textContent =
      "Pi sign-in is not available here. Open this app in the Pi Sandbox or Pi Browser to sign in. Asking questions and checking messages still work.";
    signinButton.textContent = "Sign in with Pi";
    signinButton.disabled = false;
    signinNote.hidden = true;
  }
}

function onIncompletePaymentFound(payment) {
  /* PioneerDesk takes no payments yet, so there is nothing to finish.
   * The callback must exist: Pi.authenticate calls it when an earlier
   * payment was interrupted. Say so plainly instead of failing. */
  signinNote.hidden = false;
  signinNote.textContent =
    "You have an unfinished payment from an earlier visit. PioneerDesk does not take payments yet, so there is nothing to finish here.";
  if (payment && payment.identifier) {
    console.info("Incomplete Pi payment found (not actionable):", payment.identifier);
  }
}

function initPiSdk() {
  if (!piSdkAvailable) {
    setSigninState("unavailable");
    return;
  }
  try {
    /* Staging (Testnet) app, so sandbox mode is on. Production apps
     * call Pi.init with sandbox: false. */
    window.Pi.init({ version: "2.0", sandbox: true });
    sdkReady = true;
    setSigninState("signed-out");
  } catch (err) {
    console.error("Pi.init failed:", err);
    setSigninState("unavailable");
  }
}

async function signInWithPi() {
  if (signedInUsername) {
    /* Sign out of this app only: drop the token and the name. */
    accessToken = null;
    signedInUsername = null;
    setSigninState("signed-out");
    return;
  }
  if (!piSdkAvailable || !sdkReady) {
    setSigninState("unavailable");
    return;
  }
  setSigninState("signing-in");
  let auth;
  try {
    auth = await window.Pi.authenticate(
      ["username", "payments"],
      onIncompletePaymentFound
    );
  } catch (err) {
    console.error("Pi.authenticate failed:", err);
    setSigninState("failed");
    return;
  }
  if (!auth || !auth.user || !auth.user.username || !auth.accessToken) {
    setSigninState("failed");
    return;
  }
  accessToken = auth.accessToken;
  /* The username the SDK returns is for display only. The server
   * confirms it against the Pi Platform API before we call the
   * sign-in verified. */
  try {
    const verified = await postJSON("/pi/verify", {
      access_token: auth.accessToken,
    });
    signedInUsername = verified.username;
    setSigninState("signed-in", verified.username);
  } catch (err) {
    if (err.status === 401) {
      accessToken = null;
      setSigninState("failed");
    } else {
      /* The Pi service did not answer (502) or the request failed.
       * Show the SDK username as unverified, with a way to retry. */
      signedInUsername = auth.user.username;
      setSigninState("signed-in-unverified", auth.user.username);
    }
  }
}

signinButton.addEventListener("click", signInWithPi);

initPiSdk();

/* ------------------------------------------------------------------ */
/* Ask a question                                                      */
/* ------------------------------------------------------------------ */

const askForm = document.getElementById("ask-form");
const askResult = document.getElementById("ask-result");
const questionBox = document.getElementById("question");

async function submitQuestion() {
  const question = questionBox.value.trim();
  if (!question) return;
  const button = askForm.querySelector("button");
  button.disabled = true;
  button.setAttribute("aria-busy", "true");
  askResult.hidden = false;
  askResult.innerHTML = "<p>Checking the docs…</p>";
  try {
    const data = await postJSON("/ask", { question });
    const badge = data.grounded
      ? ""
      : '<span class="badge refusal">Not in the docs</span>';
    const sources = (data.sources || [])
      .map((s) => '<a href="' + esc(s) + '" target="_blank" rel="noopener">' + esc(s) + "</a>")
      .join("<br>");
    askResult.innerHTML =
      badge +
      '<p class="answer">' + linkify(data.answer) + "</p>" +
      (sources
        ? '<p class="meta">Sources:<br>' + sources + "</p>"
        : "") +
      '<p class="meta">Answered from: ' +
      esc((data.entries || []).join(", ") || "no entry") +
      " · " + esc(data.method) + "</p>";
  } catch (err) {
    askResult.innerHTML =
      '<p class="error">The answer service is down right now. ' +
      "Please try again in a bit.</p>";
  } finally {
    button.disabled = false;
    button.removeAttribute("aria-busy");
  }
}

askForm.addEventListener("submit", (event) => {
  event.preventDefault();
  submitQuestion();
});

/* Example questions. One tap fills the question and asks it. */
document.querySelectorAll(".chip").forEach((chip) => {
  chip.addEventListener("click", () => {
    questionBox.value = chip.dataset.question || "";
    questionBox.focus();
    submitQuestion();
  });
});

/* ------------------------------------------------------------------ */
/* Check a message                                                     */
/* ------------------------------------------------------------------ */

const checkForm = document.getElementById("check-form");
const checkResult = document.getElementById("check-result");

checkForm.addEventListener("submit", async (event) => {
  event.preventDefault();
  const message = document.getElementById("message").value.trim();
  if (!message) return;
  const button = checkForm.querySelector("button");
  button.disabled = true;
  button.setAttribute("aria-busy", "true");
  checkResult.hidden = false;
  checkResult.innerHTML = "<p>Checking…</p>";
  try {
    const data = await postJSON("/check", { message });
    const cls =
      data.verdict === "likely scam"
        ? "scam"
        : data.verdict === "suspicious"
          ? "suspicious"
          : "real";
    const items = (data.signals || [])
      .map((s) => "<li>" + esc(s) + "</li>")
      .join("");
    checkResult.innerHTML =
      '<span class="badge ' + cls + '">' + esc(data.verdict) + "</span>" +
      (items ? "<ul>" + items + "</ul>" : "<p>No warning signs found.</p>") +
      '<p class="caveat">' + esc(data.caveat) + "</p>";
  } catch (err) {
    checkResult.innerHTML =
      '<p class="error">The check failed. Please try again.</p>';
  } finally {
    button.disabled = false;
    button.removeAttribute("aria-busy");
  }
});
