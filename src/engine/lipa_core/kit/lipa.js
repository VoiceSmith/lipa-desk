// lipa.js: how an agent's widget.html and settings.html talk to lipa desk. They run in a sandboxed frame that can't go online
// or read the app; this is their only line to it, by messages to the page that holds them.
//
//   lipa.status(fn)              fn(status) now and on every change: what its agent's status() says (in Preview: a sample)
//   lipa.do(tool, target, style) asks its agent to do one of its tools, checked against its SKILL.md like a voice command
//   lipa.settings.get(key)       one of its settings; lipa.settings.on(fn) for all of them, now and on every change
//   lipa.settings.set(key, v)    changes one; the app checks it against the agent's SETTINGS and keeps it
//   lipa.preview                 true in Settings › Agents › Preview, where do() and set() change nothing
(() => {
  let state = { status: {}, settings: {}, preview: false };
  const on = { status: [], settings: [] };
  const send = (message) => parent.postMessage({ lipa: 1, ...message }, '*');

  window.addEventListener('message', (e) => {
    if (e.source !== parent || !e.data || e.data.lipa !== 1 || e.data.type !== 'state') return;
    state = e.data;
    lipa.preview = !!state.preview;
    document.documentElement.classList.toggle('lipa-preview', lipa.preview);
    on.status.forEach((fn) => fn(state.status || {}));
    on.settings.forEach((fn) => fn(state.settings || {}));
  });

  const lipa = window.lipa = {
    preview: false,
    status(fn) { on.status.push(fn); fn(state.status || {}); },
    do(tool, target = '', style = '') { send({ type: 'do', tool, target, style }); },
    settings: {
      get: (key) => (state.settings || {})[key],
      on(fn) { on.settings.push(fn); fn(state.settings || {}); },
      set(key, value) { send({ type: 'setting', key, value }); },
    },
  };

  // The frame grows and shrinks with what is in it
  const size = () => send({ type: 'size', height: Math.ceil(document.documentElement.getBoundingClientRect().height) });
  new ResizeObserver(size).observe(document.documentElement);
  window.addEventListener('load', size);
  send({ type: 'ready' });
})();
