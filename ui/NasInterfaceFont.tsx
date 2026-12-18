import { useState } from 'react';

const key = 'fnos.interface-font.v1';
const choices = [0.85, 0.9, 1, 1.1, 1.2, 1.3];

export function NasInterfaceFont() {
    const [scale, setScale] = useState(() => {
        const saved = Number(document.documentElement.style.getPropertyValue('--fnos-font-scale'));
        return choices.includes(saved) ? saved : 1;
    });
    return <select className="st-input" aria-label="界面字号" value={scale} onChange={event => {
        const next = Number(event.target.value);
        if (!choices.includes(next)) return;
        setScale(next);
        document.documentElement.style.setProperty('--fnos-font-scale', String(next));
        try { localStorage.setItem(key, String(next)); } catch { /* apply for this session */ }
    }}>
        {choices.map(value => <option key={value} value={value}>{Math.round(value * 100)}%</option>)}
    </select>;
}
