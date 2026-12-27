import {useEffect, useState} from 'react';
import {useFolderPrompt} from '../lib/folder-pick';
import {Btn, Dialog} from './ui';

type Entry = {name: string; path: string; directory: boolean};
type Listing = {path: string; parent: string | null; entries: Entry[]};

export function FolderPathDialog() {
    const prompt = useFolderPrompt();
    const [listing, setListing] = useState<Listing | null>(null);
    const [path, setPath] = useState('');
    const [directory, setDirectory] = useState('');
    const [error, setError] = useState('');
    const [loading, setLoading] = useState(false);
    useEffect(() => {
        if (!prompt) return;
        setDirectory(''); setPath(''); setListing(null); setError('');
    }, [prompt]);
    useEffect(() => {
        if (!prompt) return;
        const controller = new AbortController();
        setLoading(true); setError('');
        void fetch('/app/stratanas/native/files?path=' + encodeURIComponent(directory), {
            headers: {'x-strata-files': '1'}, signal: controller.signal,
        }).then(async response => {
            const body = await response.json();
            if (!response.ok) throw Error(body.error || '无法读取文件夹。');
            if (!controller.signal.aborted) { setListing(body); setPath(body.path); }
        }).catch(cause => {
            if (!controller.signal.aborted) setError(cause instanceof Error ? cause.message : String(cause));
        }).finally(() => { if (!controller.signal.aborted) setLoading(false); });
        return () => controller.abort();
    }, [prompt, directory]);
    return <Dialog open={!!prompt} title="选择 NAS 文件或文件夹" onClose={() => prompt?.resolve(null)}
        actions={<><Btn onClick={() => prompt?.resolve(null)}>取消</Btn><Btn variant="primary" disabled={!path.trim() || loading} onClick={() => prompt?.resolve(path.trim())}>使用所选路径</Btn></>}>
        <div className="stack stack--sm">
            <p className="small">{prompt?.message}</p>
            <p className="small muted">显示已授权的 NAS 文件夹和应用数据目录。添加其他目录请在飞牛应用中心 → Strata → 设置中授权。</p>
            <div className="row"><Btn disabled={loading || listing?.parent == null} onClick={() => setDirectory(listing?.parent ?? '')}>上一级</Btn><Btn onClick={() => setDirectory('')}>授权目录</Btn></div>
            <div style={{maxHeight: 'min(40vh, 320px)', overflowY: 'auto'}} aria-label="NAS 文件列表">
                {listing?.entries.map(entry => <button type="button" className="menu__item" key={entry.path}
                    onClick={() => entry.directory ? setDirectory(entry.path) : setPath(entry.path)} aria-pressed={path === entry.path}>
                    {entry.directory ? '📁 ' : '📄 '}{entry.name}
                </button>)}
                {!loading && listing?.entries.length === 0 && <p className="small muted">当前文件夹没有子目录或可选模型文件。</p>}
            </div>
            <label className="input-field"><span>所选 NAS 路径</span><input className="st-input" value={path} onChange={event => setPath(event.target.value)} placeholder="/vol1/…" spellCheck={false}/></label>
            {loading && <p role="status">正在读取文件夹…</p>}
            {error && <p role="alert">{error}</p>}
        </div>
    </Dialog>;
}
