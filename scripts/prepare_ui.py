"""Add fnOS-only settings panels to the pinned upstream frontend, not its engine/API."""
import argparse
from pathlib import Path
import shutil

ROOT=Path(__file__).resolve().parents[1]

def replace_once(path, old, new):
    text=path.read_text(encoding='utf-8')
    if text.count(old)!=1: raise ValueError(f'Upstream UI layout changed: {path.name}: {old[:60]}')
    path.write_text(text.replace(old,new),encoding='utf-8')

def prepare(source, native=False):
    notice='<p className="small muted fnos-download-notice" role="note">下载模型需要网络环境支持，否则可能导致下载失败。</p>'
    replace_once(source/'src/components/DownloadsPanel.tsx','return <div className="dl-list">','return <div className="dl-list">'+notice)
    replace_once(source/'src/components/ManagedModelLibrary.tsx','return <div className="managed-models">','return <div className="managed-models">'+notice)
    native_models=source/'src/components/NativeModels.tsx'
    text=native_models.read_text(encoding='utf-8')
    marker='    return <Screen plainHeader'
    start=text.index(marker);end=text.index('>\n',start)+2
    native_models.write_text(text[:end]+notice+'\n'+text[end:],encoding='utf-8')
    settings=source/'src/screens/Settings.tsx'
    replace_once(settings,"import { tr }", "import { NasPage } from '../components/NasPages';\nimport { tr }")
    replace_once(settings,"{ name: 'About', icon: 'info', sections:","{ name: '使用教程', icon: 'info', sections: [] }, { name: '赞赏支持', icon: 'info', sections: [] }, { name: 'About', icon: 'info', sections:")
    replace_once(settings,"panel.name === 'Models' ? <SettingsModels />", "panel.name === '使用教程' ? (active === panel.name ? <NasPage page=\"tutorial\" /> : null) : panel.name === '赞赏支持' ? (active === panel.name ? <NasPage page=\"support\" /> : null) : panel.name === 'Models' ? <SettingsModels />")
    replace_once(source/'src/lib/store.ts',"settingsSection: 'Appearance' |", "settingsSection: '使用教程' | '赞赏支持' | 'Appearance' |")
    shutil.copy2(ROOT/'ui/NasPages.tsx',source/'src/components/NasPages.tsx')
    shutil.copy2(ROOT/'ui/NasPages.css',source/'src/components/NasPages.css')
    shutil.copytree(ROOT/'ui/public',source/'public/fnos',dirs_exist_ok=True)
    if native:
        replace_once(source/'src/components/ui.tsx','`/icons/sprite.svg?v=2#i-${name}`','`${import.meta.env.BASE_URL}icons/sprite.svg?v=2#i-${name}`')
        shutil.copy2(ROOT/'viewer/fnos-sdk.js',source/'public/fnos/fnos-sdk.js')
        shutil.copy2(ROOT/'ui/NasFileActions.ts',source/'src/lib/NasFileActions.ts')
        replace_once(source/'src/lib/deliverables.ts',"import { api }", "import { nasOpenFile } from './NasFileActions';\nimport { api }")
        replace_once(source/'src/lib/deliverables.ts',"=> api.post('/api/files/open', { sessionId, path, how })", "=> nasOpenFile(sessionId,path,how)")
        shutil.copy2(ROOT/'ui/NativePrefix.js',source/'public/fnos/native-prefix.js')
        shutil.copy2(ROOT/'ui/NasFirstVisit.tsx',source/'src/components/NasFirstVisit.tsx')
        replace_once(source/'index.html','<head>','<head><script src="/app/stratanas/fnos/native-prefix.js"></script>')
        replace_once(source/'src/lib/host-token.ts',"url.pathname.startsWith('/api/')","(url.pathname.startsWith('/api/') || url.pathname.startsWith('/app/stratanas/api/'))")
        replace_once(source/'src/main.tsx',"import { StrictMode }", "import { NasFirstVisit } from './components/NasFirstVisit';\nimport { StrictMode }")
        replace_once(source/'src/main.tsx','<App />','<NasFirstVisit><App /></NasFirstVisit>')
    # These two settings panels never start or alter the original engine or model servers.
    print('Applied fnOS tutorial and support panels to original Strata Settings')

if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('source',type=Path);parser.add_argument('--native',action='store_true')
    args=parser.parse_args();prepare(args.source,args.native)
