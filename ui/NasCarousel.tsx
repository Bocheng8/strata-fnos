import { useEffect, useState } from 'react';
import './NasCarousel.css';

type Slide = { image: string; href?: string | null; alt: string };
const local: Slide[] = [
  { image: '/app/stratanas/fnos/promos/radiance.jpg', alt: 'Radiance 飞牛版介绍' },
  { image: '/app/stratanas/fnos/promos/basalt.jpg', alt: 'Basalt 飞牛版介绍' },
];

export function NasCarousel() {
  const [remote, setRemote] = useState<Slide[]>([]);
  const [index, setIndex] = useState(0);
  const [paused, setPaused] = useState(false);
  const [focused, setFocused] = useState(false);
  const [reduced, setReduced] = useState(true);

  useEffect(() => {
    const preference = matchMedia('(prefers-reduced-motion: reduce)');
    const update = () => setReduced(preference.matches);
    update();
    preference.addEventListener('change', update);
    return () => preference.removeEventListener('change', update);
  }, []);
  useEffect(() => {
    const controller = new AbortController();
    async function refresh() {
      try {
        const response = await fetch('/app/stratanas/native/ads', { signal: controller.signal });
        if (!response.ok) throw Error('Ads unavailable');
        const { slides } = await response.json() as { slides: Slide[] };
        if (!controller.signal.aborted) setRemote(Array.isArray(slides) ? slides : []);
      } catch {
        if (!controller.signal.aborted) setRemote([]);
      }
    }
    void refresh();
    const timer = window.setInterval(refresh, 5 * 60 * 1000);
    return () => { controller.abort(); window.clearInterval(timer); };
  }, []);

  const slides = remote.length ? remote : local;
  useEffect(() => {
    if (paused || focused || reduced || slides.length < 2) return;
    const timer = window.setInterval(() => setIndex(i => (i + 1) % slides.length), 3000);
    return () => window.clearInterval(timer);
  }, [paused, focused, reduced, slides.length]);

  const active = index % slides.length;
  return <div className="fnos-carousel" aria-label="应用推荐" onMouseEnter={() => setPaused(true)}
    onMouseLeave={() => setPaused(false)} onFocus={() => setFocused(true)}
    onBlur={event => { if (!event.currentTarget.contains(event.relatedTarget)) setFocused(false); }}>
    <div className="fnos-carousel__track" style={{ transform: 'translateX(-' + active * 100 + '%)' }}>
      {slides.map((slide, i) => {
        const visible = i === active;
        const image = <img src={slide.image} alt={slide.alt} referrerPolicy="no-referrer"
          onError={() => { if (remote.length) setRemote(items => items.filter(item => item.image !== slide.image)); }}/>;
        return <div key={i} className="fnos-carousel__slide" aria-hidden={!visible}>
          {slide.href ? <a href={slide.href} target="_blank" rel="noopener noreferrer" tabIndex={visible ? 0 : -1}>{image}</a> : image}
        </div>;
      })}
    </div>
    {slides.length > 1 && <div className="fnos-carousel__pages">
      {slides.map((item, i) => <button key={i} type="button" aria-label={item.alt} aria-pressed={active === i} onClick={() => setIndex(i)}/>)}
    </div>}
  </div>;
}
