import {api} from './client';
export async function nasOpenFile(sessionId:string,path:string,how:'browser'|'app'|'folder'){
  // The original host resolves symlinks and checks the chat's permitted workspace.
  const file=await api.get<{path:string;isDirectory:boolean}>(`/api/files/path?sessionId=${encodeURIComponent(sessionId)}&path=${encodeURIComponent(path)}`);
  const sdkUrl=import.meta.env.BASE_URL+'fnos/fnos-sdk.js';
  try{
    const {TrimApp}=await import(/* @vite-ignore */ sdkUrl),sdk=new TrimApp();
    if(how==='folder'||file.isDirectory){
      const directory=file.isDirectory?file.path:file.path.slice(0,file.path.lastIndexOf('/'));
      await sdk.openFileManager(directory);
    }else await sdk.openFile(file.path);
  }catch{
    if(file.isDirectory||how==='folder')throw Error('请在飞牛文件管理器中打开：'+file.path);
    const response=await fetch(`${import.meta.env.BASE_URL}api/files/raw?sessionId=${encodeURIComponent(sessionId)}&path=${encodeURIComponent(path)}`);
    if(!response.ok)throw Error('文件下载失败，请稍后重试。');
    const url=URL.createObjectURL(await response.blob()),link=document.createElement('a');
    link.href=url;link.download=file.path.split('/').at(-1)||'download';link.click();setTimeout(()=>URL.revokeObjectURL(url),30000);
  }
}
