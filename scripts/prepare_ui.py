"""Add fnOS-only settings panels to the pinned upstream frontend, not its engine/API."""
import argparse
import re
from pathlib import Path
import shutil

ROOT=Path(__file__).resolve().parents[1]

def replace_once(path, old, new):
    text=path.read_text(encoding='utf-8')
    if text.count(old)!=1: raise ValueError(f'Upstream UI layout changed: {path.name}: {old[:60]}')
    path.write_text(text.replace(old,new),encoding='utf-8')

def patch_navigation(sidebar, settings, source):
    replace_once(sidebar, "import { DownloadsDock }", "import { DownloadsList }")
    replace_once(sidebar, "    const spaciousNav = useMedia('(min-height: 760px)');\n", "")
    replace_once(sidebar, '        <DownloadsDock/>\n', '')
    replace_once(sidebar, """        {spaciousNav ? <NavLink route="monitor" label={tr("Monitor")} icon="activity" current={location.route}/> : null}
""", '')
    replace_once(sidebar, ' spaciousNav={spaciousNav}', '')
    replace_once(sidebar, 'settingsOpen, spaciousNav, dark', 'settingsOpen, dark')
    replace_once(sidebar, '    spaciousNav: boolean;\n', '')
    sidebar_text=sidebar.read_text(encoding='utf-8')
    start=sidebar_text.index('    const overflowRoutes =')
    end=sidebar_text.index('    const overflowActive',start)
    routes="""    const overflowRoutes = [
        { route: 'monitor', label: 'Monitor', icon: 'activity' },
        { route: 'skills', label: 'Skills', icon: 'skills' },
        { route: 'serving', label: 'Serving', icon: 'link' },
    ] as const;
    const [downloadsOpen, setDownloadsOpen] = useState(false);
"""
    sidebar.write_text(sidebar_text[:start]+routes+sidebar_text[end:],encoding='utf-8')
    replace_once(sidebar, '{overflowRoutes.map(d =>', """<button type="button" role="menuitem" className="menu__item" onClick={() => { setOpen(false); setDownloadsOpen(true); }}><Icon name="download"/>{tr("Downloads")}</button>{overflowRoutes.map(d =>""")
    replace_once(sidebar, '<QuitStrataDialog open={quitOpen}', """<Dialog open={downloadsOpen} title={tr("Downloads")} wide onClose={() => setDownloadsOpen(false)} actions={<Btn onClick={() => setDownloadsOpen(false)}>{tr("Close")}</Btn>}><DownloadsList/></Dialog><QuitStrataDialog open={quitOpen}""")

    replace_once(settings, "import { NasPage }", "import { NasCarousel } from '../components/NasCarousel';\nimport { NasPage }")
    replace_once(settings, '    <nav className="settingsindex"', '    <div className="fnos-settings-index">\n    <nav className="settingsindex"')
    replace_once(settings, '    </nav>', '    </nav>\n    <NasCarousel/>\n    </div>')
    settings.write_text(''.join(
        line.replace('AutoUpdateCheckSetting, ', '').replace("label: 'Reading size'", "label: '阅读字号'").replace("label: 'Interface size'", "label: '页面缩放'")
        for line in settings.read_text(encoding='utf-8').splitlines(keepends=True)
        if 'control: <AutoUpdateCheckSetting' not in line
    ),encoding='utf-8')

    shutil.copy2(ROOT/'ui/NasInterfaceFont.tsx',source/'src/components/NasInterfaceFont.tsx')
    replace_once(settings, "import { NasCarousel }", "import { NasInterfaceFont } from '../components/NasInterfaceFont';\nimport { NasCarousel }")
    font_field="""        { section: 'Reading & focus', label: '界面字号', hint: '调整菜单与界面的文字大小。聊天正文可用阅读字号单独调整。', aliases: 'interface font size', control: <NasInterfaceFont/> },
"""
    anchor="        { section: 'Reading & focus', label: '阅读字号'"
    replace_once(settings, anchor, font_field+anchor)

    # Most chrome text uses tokens; older screens also have direct pixel sizes.
    # Leave conversation-specific font variables to the original reading control.
    for css in (source/'src').rglob('*.css'):
        text=css.read_text(encoding='utf-8')
        text=re.sub(r'(?<=font-size:)(\s*)([0-9]+(?:\.[0-9]+)?px)(?=\s*(?:[;}!]))',
                    r'\1calc(\2 * var(--fnos-font-scale, 1))',text)
        text=re.sub(r'(--st-fs-[\w-]+:\s*calc\([\d.]+px \* var\(--st-ui-scale\))\)',
                    r'\1 * var(--fnos-font-scale, 1))',text)
        css.write_text(text,encoding='utf-8')

    app=source/'src/app/App.tsx'
    text=app.read_text(encoding='utf-8')
    start=text.index('    const autoUpdateCheck =')
    end=text.index('    const paletteOpen =',start)
    text=(text[:start]+text[end:]).replace('markAutoUpdateChecked, ', '')
    app.write_text(''.join(line for line in text.splitlines(keepends=True)
                           if "from '../lib/update-check'" not in line),encoding='utf-8')
    # Below tablet width keep the upstream overlay to preserve space.
    for target in (app,sidebar,source/'src/styles/app.css'):
        replace_once(target, '(max-width: 1279px)', '(max-width: 767px)')
    replace_once(source/'src/styles/app.css', '--st-nav-w: 268px;', '--st-nav-w: 218px;')
    sizes=source/'src/lib/default-sizes.ts'
    replace_once(sizes, 'DEFAULT_UI_SCALE = 0.9', 'DEFAULT_UI_SCALE = 0.85')
    replace_once(sizes, 'UI_SCALE_CHOICES = [0.9,', 'UI_SCALE_CHOICES = [0.7, 0.8, 0.85, 0.9,')


def prepare(source, native=False):
    notice='<p className="small muted fnos-download-notice" role="note">下载模型需要网络环境支持，否则可能导致下载失败。</p>'
    replace_once(source/'src/components/DownloadsPanel.tsx','return <div className="dl-list">','return <div className="dl-list">'+notice)
    replace_once(source/'src/components/ManagedModelLibrary.tsx','return <div className="managed-models">','return <div className="managed-models">'+notice)
    native_models=source/'src/components/NativeModels.tsx'
    text=native_models.read_text(encoding='utf-8')
    marker='    return <Screen plainHeader'
    start=text.index(marker);end=text.index('>\n',start)+2
    native_models.write_text(text[:end]+notice+'\n'+text[end:],encoding='utf-8')
    sidebar=source/'src/app/Sidebar.tsx'
    nav='<div className="nav__bottom"><MoreMenu'
    support="""<button type="button" className="navitem fnos-support-link" title="赞赏支持" aria-label="赞赏支持" onClick={() => { setNavOpen(false); setSettingsSection('赞赏支持'); go('settings'); }}>
          <svg aria-hidden="true" width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.7" strokeLinejoin="round"><path d="M12 21 3.8 12.8C-2 6.8 6.2-.5 12 5.8 17.8-.5 26 6.8 20.2 12.8Z"/></svg>
          <span className="navitem__text">赞赏支持</span>
        </button>"""
    replace_once(sidebar, nav, support+nav)
    sidebar.write_text("import { setSettingsSection } from '../lib/store';\n"+sidebar.read_text(encoding='utf-8'),encoding='utf-8')
    settings=source/'src/screens/Settings.tsx'
    replace_once(settings,"import { tr }", "import { NasPage } from '../components/NasPages';\nimport { tr }")
    replace_once(settings,"{ name: 'About', icon: 'info', sections:","{ name: '使用教程', icon: 'info', sections: [] }, { name: '赞赏支持', icon: 'info', sections: [] }, { name: 'About', icon: 'info', sections:")
    replace_once(settings,"panel.name === 'Models' ? <SettingsModels />", "panel.name === '使用教程' ? (active === panel.name ? <NasPage page=\"tutorial\" /> : null) : panel.name === '赞赏支持' ? (active === panel.name ? <NasPage page=\"support\" /> : null) : panel.name === 'Models' ? <SettingsModels />")
    replace_once(source/'src/lib/store.ts',"settingsSection: 'Appearance' |", "settingsSection: '使用教程' | '赞赏支持' | 'Appearance' |")
    shutil.copy2(ROOT/'ui/NasPages.tsx',source/'src/components/NasPages.tsx')
    shutil.copy2(ROOT/'ui/NasPages.css',source/'src/components/NasPages.css')
    shutil.copytree(ROOT/'ui/public',source/'public/fnos',dirs_exist_ok=True)
    if native:
        shutil.copy2(ROOT/'ui/NasFolderPicker.tsx',source/'src/components/FolderPathDialog.tsx')
        picker=source/'src/lib/folder-pick.ts'
        replace_once(picker,"  try { return await api.post<T>(url, {}); }", "  const picked = await askForFolderPath(url.includes('/skills/') ? '请选择含有 SKILL.md 的技能文件夹。' : '请选择 NAS 上的工作文件夹。');\n  if (!picked) return { cancelled: true };\n  try { return await api.post<T>(url, { path: picked }); }")
        skills=source/'src/screens/Skills.tsx'
        text=skills.read_text(encoding='utf-8')
        start=text.index('        if (!pageIsOnThisComputer(window.location.hostname))')
        end=text.index('        const result =',start)
        skills.write_text((text[:start]+text[end:]).replace('pageIsOnThisComputer, ', ''),encoding='utf-8')
        for name in ('UseModelFiles.tsx','NativeLocalModel.tsx','ModelsFolderDialog.tsx'):
            target=source/'src/components'/name
            text=target.read_text(encoding='utf-8')
            text="import { askForFolderPath } from '../lib/folder-pick';\n"+text
            anchor='    async function '+("pick(path = '')" if name=='ModelsFolderDialog.tsx' else 'check(path: string)')+' {'
            if text.count(anchor)!=1:raise ValueError(f'Folder entry changed: {name}')
            text=text.replace(anchor,anchor+"\n        if (!path.trim()) { const picked = await askForFolderPath('请选择已授权的 NAS 模型文件夹或模型文件。'); if (!picked) return; path = picked; }")
            target.write_text(text,encoding='utf-8')
        shutil.copy2(ROOT/'ui/NasChatPhoto.ts',source/'src/lib/NasChatPhoto.ts')
        photos=source/'src/lib/chat-photos.ts'
        replace_once(photos,"import { useSyncExternalStore } from 'react';", "import { useSyncExternalStore } from 'react';\nimport { prepareNasChatPhoto } from './NasChatPhoto';")
        replace_once(photos,"if(!['image/png','image/jpeg','image/webp'].includes(file.type))throw new Error('Attach a PNG, JPEG or WebP picture. Other images can be opened in preview.');file=await shrinkPicture(file);","file=await prepareNasChatPhoto(file);")
        composer=source/'src/components/ComposerControls.tsx'
        replace_once(composer,'png|jpe?g|webp|gif|svg|bmp','png|jpe?g|webp|heic|heif|gif|svg|bmp')
        chat=source/'src/screens/Chat.tsx'
        replace_once(chat,'noModelNotice(nativeState(), { libraryLoaded: !!loaded })','noModelNotice(nativeState(), { remote: !!getState().remoteModel, libraryLoaded: !!loaded })')
        sidebar.write_text(
            sidebar.read_text(encoding='utf-8').replace("import { SidebarUpdateCard } from '../components/SidebarUpdateCard';\n", ''),
            encoding='utf-8',
        )
        replace_once(sidebar, '        <SidebarUpdateCard collapsed={collapsed}/>\n', '')
        shutil.copy2(ROOT/'ui/NasEngineImport.tsx', source/'src/components/NasEngineImport.tsx')
        updates=source/'src/components/SettingsUpdates.tsx'
        old_updates=updates.read_text(encoding='utf-8')
        about=old_updates[old_updates.index('export function AboutVersions()'):]
        imports="""import { NasEngineImport } from './NasEngineImport';
import { useEffect, useState } from 'react';
import { tr } from '../lib/i18n';
import { api } from '../lib/client';
import { useStore } from '../lib/store';
import { useNative } from '../lib/native';
"""
        for line in old_updates.splitlines():
            if line.startswith('import ') and any(x in line for x in ('releaseVersionBadge', 'shownEngineVersion', 'appVersionLabel')):
                imports+=line+'\n'
        updates.write_text(imports+"""
export function SettingsUpdates() {
    return <div className="settings-versions">
        <strong>飞牛应用中心更新</strong>
        <p>Strata 本体和 Control 随飞牛安装包更新。请在飞牛应用中心查看新版本。</p>
        <NasEngineImport/>
    </div>;
}

"""+about,encoding='utf-8')
        setup=source/'src/screens/Setup.tsx'
        setup.write_text(
            setup.read_text(encoding='utf-8')
                .replace("import { EngineFirstRun, useEngineNeeded } from '../components/EngineFirstRun';\n", '')
                .replace("import { useEffect, useState } from 'react';\n", '')
                .replace("    const needsEngine = useEngineNeeded(), [engineStepDone, setEngineStepDone] = useState(false), [cardShown, setCardShown] = useState(false);\n", '')
                .replace("    useEffect(() => { if (needsEngine) setCardShown(true); }, [needsEngine]);\n", '')
                .replace("    if (!engineStepDone && !setup?.complete && (needsEngine || cardShown))\n        return <EngineFirstRun onDone={() => setEngineStepDone(true)}/>;\n", ''),
            encoding='utf-8',
        )
        models=source/'src/components/NativeModels.tsx'
        models.write_text(
            "import { NasEngineImport } from './NasEngineImport';\n" + models.read_text(encoding='utf-8')
                .replace("import { EngineUpdateCard } from './EngineUpdateCard';\n", '')
                .replace("import { EngineUpdateDialog } from './EngineUpdateDialog';\n", '')
                .replace('<EngineUpdateCard native={native} busy={!!active}/>', '<NasEngineImport/>')
                .replace('<EngineUpdateDialog open={false} onClose={() => {}}/>', ''),
            encoding='utf-8',
        )
        for name in ('NasCarousel.tsx','NasCarousel.css'):
            shutil.copy2(ROOT/'ui'/name,source/'src/components'/name)
        sidebar_text=sidebar.read_text(encoding='utf-8')
        # The model badge is immediately before the download dock.
        lines=sidebar_text.splitlines(keepends=True)
        dock=next(i for i,line in enumerate(lines) if line.strip()=='<DownloadsDock/>')
        badge=dock-1
        assert 'model' in lines[badge].lower(), lines[badge]
        lines.insert(badge,'        {!collapsed && <NasCarousel/>}\n')
        sidebar.write_text("import { NasCarousel } from '../components/NasCarousel';\n"+''.join(lines),encoding='utf-8')
        patch_navigation(sidebar, settings, source)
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
