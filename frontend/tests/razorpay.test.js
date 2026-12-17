import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';

async function loadUtil() {
  const mod = await import('../src/utils/razorpay.js?test=' + Math.random());
  return mod;
}

test('Razorpay loader uses official checkout URL and loads only once', async () => {
  globalThis.window = {};
  globalThis.document = {
    _scripts: [],
    querySelector(sel) { return this._scripts.find(s => sel.includes(s.src)) || null; },
    createElement() { return { src:'', async:false, crossOrigin:'', onload:null, onerror:null, remove(){ this._removed=true; } }; },
    body: {
      appendChild(el) {
        globalThis.document._scripts.push(el);
        // simulate async load
        setTimeout(() => el.onload && el.onload(), 0);
      }
    }
  };

  const { loadRazorpayScript, RAZORPAY_CHECKOUT_SRC, __resetRazorpayScriptForTest } = await loadUtil();
  __resetRazorpayScriptForTest();
  assert.equal(RAZORPAY_CHECKOUT_SRC, 'https://checkout.razorpay.com/v1/checkout.js');

  const p1 = loadRazorpayScript();
  const p2 = loadRazorpayScript();
  const [r1, r2] = await Promise.all([p1, p2]);
  assert.deepEqual(r1, { ok: true });
  assert.deepEqual(r2, { ok: true });
  const scripts = globalThis.document._scripts.filter(s => s.src === RAZORPAY_CHECKOUT_SRC);
  assert.equal(scripts.length, 1);
  assert.equal(scripts[0].async, true);
  assert.equal(scripts[0].crossOrigin, 'anonymous');
});

test('Razorpay loader handles load failure and allows retry', async () => {
  globalThis.window = {};
  let appended = 0;
  globalThis.document = {
    _scripts: [],
    querySelector() { return null; },
    createElement() {
      return { src:'', async:false, crossOrigin:'', onload:null, onerror:null, remove(){ this._removed=true; } };
    },
    body: {
      appendChild(el) {
        appended += 1;
        globalThis.document._scripts.push(el);
        setTimeout(() => el.onerror && el.onerror(), 0);
      }
    }
  };

  const { loadRazorpayScript, __resetRazorpayScriptForTest } = await loadUtil();
  __resetRazorpayScriptForTest();
  const r1 = await loadRazorpayScript();
  assert.equal(r1.ok, false);
  const r2 = await loadRazorpayScript();
  assert.equal(r2.ok, false);
  assert.equal(appended, 2); // retry created a new script
});

test('CheckoutPage uses Razorpay loader and no secret-bearing code', () => {
  const source = fs.readFileSync(new URL('../src/pages/CheckoutPage.jsx', import.meta.url), 'utf8');
  const util = fs.readFileSync(new URL('../src/utils/razorpay.js', import.meta.url), 'utf8');
  assert.match(source, /loadRazorpayScript/);
  assert.match(util, /https:\/\/checkout\.razorpay\.com\/v1\/checkout\.js/);
  assert.doesNotMatch(source, /RAZORPAY_KEY_SECRET/);
  assert.doesNotMatch(source, /rzp_test_secret|whsec_|key_secret/);
  assert.doesNotMatch(util, /integrity\s*=|SRI_HASH|sha256-/i); // no invented SRI hash
});
