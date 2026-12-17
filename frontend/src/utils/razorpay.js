const RAZORPAY_CHECKOUT_SRC = 'https://checkout.razorpay.com/v1/checkout.js';

let loadPromise = null;

/**
 * Load the official Razorpay Checkout script once.
 *
 * Notes on SRI: Razorpay's checkout script is a provider-hosted, mutable asset
 * (it can change without a versioned URL). Subresource Integrity requires a
 * stable, provider-published hash for the exact served bytes; Razorpay does not
 * publish a verifiable, stable SRI hash for this mutable script. Pinning an
 * unverified or stale hash would break checkout. We therefore do NOT invent an
 * SRI hash. Compensating controls: strict https official origin only, duplicate
 * injection prevention, CSP script-src allowlisting of the exact origin, and
 * server-side signature verification (never trust client-only success).
 */
export function loadRazorpayScript() {
  if (typeof window === 'undefined') {
    return Promise.resolve({ ok: false, error: 'unavailable' });
  }
  if (window.Razorpay) {
    return Promise.resolve({ ok: true });
  }

  const existing = document.querySelector(`script[src="${RAZORPAY_CHECKOUT_SRC}"]`);
  if (existing) {
    if (loadPromise) return loadPromise;
    loadPromise = new Promise((resolve) => {
      existing.addEventListener('load', () => resolve({ ok: true }), { once: true });
      existing.addEventListener('error', () => resolve({ ok: false, error: 'load_failed' }), { once: true });
    });
    return loadPromise;
  }

  loadPromise = new Promise((resolve) => {
    const script = document.createElement('script');
    script.src = RAZORPAY_CHECKOUT_SRC;
    script.async = true;
    script.crossOrigin = 'anonymous';
    script.onload = () => resolve({ ok: true });
    script.onerror = () => {
      // Allow a later retry if the network/load failed.
      loadPromise = null;
      script.remove();
      resolve({ ok: false, error: 'load_failed' });
    };
    document.body.appendChild(script);
  });

  return loadPromise;
}

export function __resetRazorpayScriptForTest() {
  loadPromise = null;
}

export { RAZORPAY_CHECKOUT_SRC };
