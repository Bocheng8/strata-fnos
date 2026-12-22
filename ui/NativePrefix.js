// This script runs only in Strata's own iframe, never in the parent NAS desktop.
(()=>{
  const prefix='/app/stratanas';
  globalThis.__STRATA_HOST__=prefix;
  // The chat creates an IndexedDB ID for each picture before uploading it.
  // randomUUID is HTTPS-only, but getRandomValues also works on HTTP NAS pages.
  if (typeof crypto.randomUUID !== 'function') {
    Object.defineProperty(crypto, 'randomUUID', {
      configurable: true,
      writable: true,
      value() {
        const bytes = crypto.getRandomValues(new Uint8Array(16));
        bytes[6] = (bytes[6] & 0x0f) | 0x40;
        bytes[8] = (bytes[8] & 0x3f) | 0x80;
        const hex = Array.from(bytes, byte => byte.toString(16).padStart(2, '0')).join('');
        return `${hex.slice(0, 8)}-${hex.slice(8, 12)}-${hex.slice(12, 16)}-${hex.slice(16, 20)}-${hex.slice(20)}`;
      },
    });
  }
  try {
    const fontScale=Number(localStorage.getItem('fnos.interface-font.v1'));
    if ([0.85,0.9,1,1.1,1.2,1.3].includes(fontScale))
      document.documentElement.style.setProperty('--fnos-font-scale',String(fontScale));
  } catch { /* storage is optional */ }
  const rooted=/^\/(api|fnos|icons|fonts|examples|assets)\//;
  const map=value=>{const u=new URL(value,location.href);const origin=u.origin.replace(/^ws/,'http');if(origin===location.origin&&rooted.test(u.pathname))u.pathname=prefix+u.pathname;return u.href;};
  const original=window.fetch.bind(window);
  window.fetch=(input,init)=>original(input instanceof Request?new Request(map(input.url),input):map(input),init);
  for(const key of ['EventSource','WebSocket']){
    const Original=window[key];
    window[key]=class extends Original{constructor(url,...args){super(map(url),...args);}};
  }
  // Host responses include raw file/image URLs rooted at /api; React assigns these
  // to DOM properties as well as attributes. Keep them inside the NAS app gateway.
  for(const [Type,key] of [[HTMLImageElement,'src'],[HTMLIFrameElement,'src'],[HTMLAnchorElement,'href'],[HTMLSourceElement,'src'],[HTMLMediaElement,'src'],[HTMLVideoElement,'poster']]){
    const descriptor=Object.getOwnPropertyDescriptor(Type.prototype,key);
    Object.defineProperty(Type.prototype,key,{...descriptor,set(value){descriptor.set.call(this,map(value));}});
  }
  const attribute=Element.prototype.setAttribute;
  Element.prototype.setAttribute=function(name,value){return attribute.call(this,name,/^(src|href|poster)$/i.test(name)&&rooted.test(String(value))?map(value):value);};
})();
