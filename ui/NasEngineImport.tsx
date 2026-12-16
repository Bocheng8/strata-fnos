import { useEffect, useState } from 'react';
import { useNative } from '../lib/native';
import type { NativeJob } from '../lib/native';

const releaseUrl = 'https://github.com/Niko1221/Strata/releases/latest';

export function NasEngineImport() {
    const native = useNative();
    const [job, setJob] = useState<NativeJob | null>(null);
    const [uploading, setUploading] = useState(false);
    const [error, setError] = useState('');
    const running = job?.state === 'running';

    useEffect(() => {
        if (!job || job.state !== 'running') return;
        const controller = new AbortController();
        const timer = window.setInterval(async () => {
            try {
                const response = await fetch('/api/engine/job', { signal: controller.signal });
                if (!response.ok) throw new Error('无法读取引擎导入状态。');
                const { job: current } = await response.json() as { job: NativeJob | null };
                if (!controller.signal.aborted && current?.id === job.id) {
                    setJob(current);
                    setError('');
                }
            } catch {
                if (!controller.signal.aborted) setError('连接中断，正在重新读取导入状态。');
            }
        }, 1400);
        return () => { window.clearInterval(timer); controller.abort(); };
    }, [job?.id, job?.state]);

    async function importPackage(file: File) {
        setUploading(true);
        setError('');
        setJob(null);
        try {
            const response = await fetch('/api/engine/from-file', {
                method: 'POST', headers: { 'x-file-name': file.name }, body: file,
            });
            const body = await response.json().catch(() => null);
            if (!response.ok) throw new Error(body?.error ?? ('引擎导入失败，HTTP ' + response.status));
            setJob(body as NativeJob);
        } catch (cause) {
            setError(cause instanceof Error ? cause.message : String(cause));
        } finally {
            setUploading(false);
        }
    }

    const activeModel = Boolean(native?.instances?.length);
    return <section className="stack stack--sm fnos-engine-import" aria-label="手动导入推理引擎">
        <strong>推理引擎 · 手动导入</strong>
        <p className="small muted">下载适合 NAS 显卡和 Linux x86_64 的官方签名引擎包，然后在这里导入原始压缩包。通过签名、文件和兼容性校验后才会安装。</p>
        <a href={releaseUrl} target="_blank" rel="noopener noreferrer">打开官方引擎下载页</a>
        <label>选择已下载的引擎包
            <input type="file" accept=".gz,.tgz,.xz,.zip" disabled={uploading || running || activeModel}
                onChange={event => {
                    const file = event.currentTarget.files?.[0];
                    event.currentTarget.value = '';
                    if (file) void importPackage(file);
                }}/>
        </label>
        {activeModel && <small className="muted">请先卸载正在运行的模型。</small>}
        {(uploading || job) && <small role="status">{uploading ? '正在上传引擎包…' : job?.summary}</small>}
        {(error || job?.state === 'error') && <small role="alert">{error || job?.error || job?.summary}</small>}
    </section>;
}
