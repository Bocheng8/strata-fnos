import {useEffect,useRef,useState} from 'react';
import type {ReactNode} from 'react';
import {NasPage} from './NasPages';
const key='strata-fnos-tutorial-dismissed-v1';
export function NasFirstVisit({children}:{children:ReactNode}){
  const dialog=useRef<HTMLDialogElement>(null);
  const [show,setShow]=useState(()=>{try{return localStorage.getItem(key)!=='1';}catch{return true;}});
  const close=()=>{try{localStorage.setItem(key,'1');}catch{}dialog.current?.close();setShow(false);};
  useEffect(()=>{if(show)dialog.current?.showModal();},[show]);
  // Open the upstream setup only after our tutorial closes. Two modal dialogs
  // otherwise put each other into the browser's inert/top-layer state.
  if(!show)return <>{children}</>;
  return <dialog ref={dialog} className="fnos-first-visit" aria-label="Strata 首次使用教程" onCancel={e=>{e.preventDefault();close();}}><button type="button" className="st-btn st-btn--secondary fnos-skip" onClick={close}>跳过教程</button><NasPage page="tutorial" onClose={close}/></dialog>;
}
