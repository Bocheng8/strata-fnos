import {useEffect,useRef,useState} from 'react';
import {NasPage} from './NasPages';
const key='strata-fnos-tutorial-dismissed-v1';
export function NasFirstVisit(){
  const dialog=useRef<HTMLDialogElement>(null);
  const [show,setShow]=useState(()=>{try{return localStorage.getItem(key)!=='1';}catch{return true;}});
  const close=()=>{try{localStorage.setItem(key,'1');}catch{}dialog.current?.close();setShow(false);};
  useEffect(()=>{if(show)dialog.current?.showModal();},[show]);
  if(!show)return null;
  return <dialog ref={dialog} className="fnos-first-visit" aria-label="Strata 首次使用教程" onCancel={e=>{e.preventDefault();close();}}><button type="button" className="st-btn st-btn--secondary fnos-skip" onClick={close}>跳过教程</button><NasPage page="tutorial" onClose={close}/></dialog>;
}
