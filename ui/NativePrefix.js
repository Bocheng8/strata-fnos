// This script runs only in Strata's own iframe, never in the parent NAS desktop.
(()=>{
  const prefix='/app/stratanas';
  globalThis.__STRATA_HOST__=prefix;
  const map=value=>{const u=new URL(value,location.href);if(u.origin===location.origin&&(/^\/(api|fnos)\//.test(u.pathname)))u.pathname=prefix+u.pathname;return u.href;};
  const original=window.fetch.bind(window);
  window.fetch=(input,init)=>original(input instanceof Request?new Request(map(input.url),input):map(input),init);
  for(const key of ['EventSource','WebSocket']){
    const Original=window[key];
    window[key]=class extends Original{constructor(url,...args){super(map(url),...args);}};
  }
})();
