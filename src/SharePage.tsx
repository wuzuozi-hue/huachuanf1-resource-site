import {useEffect,useRef,useState} from 'react';
import {Share2,X} from 'lucide-react';

export function SharePage({title}:{title:string}){
 const dialog=useRef<HTMLDialogElement>(null),input=useRef<HTMLInputElement>(null);
 const [url,setUrl]=useState(''),[status,setStatus]=useState('');
 const local=['localhost','127.0.0.1','[::1]'].includes(location.hostname);
 useEffect(()=>{document.title=title+' · F1 历史档案'},[title]);
 async function copy(){
  try{await navigator.clipboard.writeText(url);setStatus('已复制链接')}
  catch{input.current?.select();setStatus('请长按或按 Ctrl+C 复制')}
 }
 return <><button className="archive-share" aria-label="分享当前页面" onClick={()=>{
  setUrl(location.origin+location.pathname+location.hash);setStatus('');dialog.current?.showModal();
 }}><Share2 size={17}/><span>分享</span></button>
 <dialog className="share-panel" ref={dialog} aria-labelledby="share-title" onClick={e=>{if(e.target===dialog.current)dialog.current.close()}}>
 <section><button className="share-close" aria-label="关闭分享" onClick={()=>dialog.current?.close()}><X size={20}/></button>
 <h2 id="share-title">分享此页</h2><strong>{title}</strong>
 <p>{local?'这是本机预览地址，只能在这台电脑打开。请从已发布的网站分享。':'链接会保留网址中的筛选条件。访问权限与网站一致。'}</p>
 <input aria-label="当前页面链接" ref={input} value={url} readOnly onFocus={e=>e.target.select()}/>
 <button className="share-copy" onClick={copy}>{local?'复制本机地址':'复制链接'}</button><span role="status">{status}</span>
 </section></dialog></>
}
