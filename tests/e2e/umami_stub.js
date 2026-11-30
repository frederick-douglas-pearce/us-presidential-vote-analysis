// The e2e suite's stand-in for Umami's tracker (#506), served for its script address
// by the browser guard (tests/e2e/conftest.py). It only records each umami.track call
// on window.__umamiCalls, as [name, data or null]. It never wraps history, never calls
// the tag's before-send hook and never sends anything, so a test cannot pass on the
// stand-in's behavior: what it records is what the dashboard's own script called.
window.umami = {
  track: function (name, data) {
    (window.__umamiCalls = window.__umamiCalls || []).push([
      name,
      data === undefined ? null : data,
    ]);
  },
};
