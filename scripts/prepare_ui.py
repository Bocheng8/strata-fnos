"""Add fnOS-only settings panels to the pinned upstream frontend, not its engine/API."""
import argparse
from pathlib import Path
import shutil

ROOT=Path(__file__).resolve().parents[1]

def replace_once(path, old, new):
    text=path.read_text(encoding='utf-8')
    if text.count(old)!=1: raise ValueError(f'Upstream UI layout changed: {path.name}: {old[:60]}')
    path.write_text(text.replace(old,new),encoding='utf-8')

def prepare(source):
    settings=source/'src/screens/Settings.tsx'
    replace_once(settings,"import { tr }", "import { NasPage } from '../components/NasPages';\nimport { tr }")
    replace_once(settings,"{ name: 'About', icon: 'info', sections:","{ name: '使用教程', icon: 'info', sections: [] }, { name: '赞赏支持', icon: 'info', sections: [] }, { name: 'About', icon: 'info', sections:")
    replace_once(settings,"panel.name === 'Models' ? <SettingsModels />", "panel.name === '使用教程' ? (active === panel.name ? <NasPage page=\"tutorial\" /> : null) : panel.name === '赞赏支持' ? (active === panel.name ? <NasPage page=\"support\" /> : null) : panel.name === 'Models' ? <SettingsModels />")
    replace_once(source/'src/lib/store.ts',"settingsSection: 'Appearance' |", "settingsSection: '使用教程' | '赞赏支持' | 'Appearance' |")
    shutil.copy2(ROOT/'ui/NasPages.tsx',source/'src/components/NasPages.tsx')
    shutil.copy2(ROOT/'ui/NasPages.css',source/'src/components/NasPages.css')
    shutil.copytree(ROOT/'ui/public',source/'public/fnos',dirs_exist_ok=True)
    # These two settings panels never start or alter the original engine or model servers.
    print('Applied fnOS tutorial and support panels to original Strata Settings')

if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('source',type=Path)
    prepare(parser.parse_args().source)
