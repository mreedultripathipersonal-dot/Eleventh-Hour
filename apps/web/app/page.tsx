"use client";
import {useEffect,useState} from "react";
type Video={id:string,title:string,seconds:number|null};
type Course={id:string,title:string,videos:Video[],unavailable:number};
type Note={at:number,text:string};
type Desk={course:Course,index:number,at:number,notes:Record<string,Note[]>};
const storage="eleventh-hour.desk.v1";
function clock(n:number){return Math.floor(n/60)+":"+String(n%60).padStart(2,"0")}
export default function Page(){
  const [desk,save]=useState<Desk|null>(null),[url,setUrl]=useState(""),[preview,setPreview]=useState<Course|null>(null);
  const [choose,setChoose]=useState(false),[busy,setBusy]=useState(false),[message,setMessage]=useState(""),[draft,setDraft]=useState("");
  const [offset,setOffset]=useState("0");
  useEffect(()=>{try{const raw=localStorage.getItem(storage);if(raw){const saved=JSON.parse(raw);save(saved);setOffset(String(saved.at))}}catch{setMessage("Could not restore the saved desk.")}},[]);
  function persist(next:Desk){save(next);try{localStorage.setItem(storage,JSON.stringify(next))}catch{setMessage("Browser storage is unavailable. Keep this tab open.")}}
  const [deviceKey,setDeviceKey]=useState("");
  const [syncing,setSyncing]=useState(false);
  async function device(action:"publish"|"load"){
    setSyncing(true);setMessage("");
    try{
      const linked=JSON.parse(localStorage.getItem(storage+".device")||"null");
      const key=action==="load"?deviceKey.trim()||linked?.key:linked?.key;
      if(action==="load"&&!key)throw Error("Enter your private device key.");
      if(action==="load"&&desk&&!window.confirm("Replace this browser's desk with the saved server copy?"))return;
      const method=action==="load"?"GET":key?"PUT":"POST";
      const res=await fetch("/api/v1/device-desk",{method,cache:"no-store",
        headers:{"Content-Type":"application/json",...(key?{Authorization:"Bearer "+key}:{})},
        body:method==="GET"?undefined:JSON.stringify({desk,revision:linked?.revision||0})});
      const data=await res.json();
      if(!res.ok)throw Error(data.detail||"Device sync failed.");
      const activeKey=data.key||key;
      if(action==="load"){persist(data.desk);setOffset(String(data.desk.at));setDraft("");setPreview(null)}
      localStorage.setItem(storage+".device",JSON.stringify({key:activeKey,revision:data.revision}));
      setDeviceKey(activeKey);setMessage(action==="load"?"Desk loaded on this device.":"Desk saved. Use your private key on the other device.");
    }catch(err){setMessage(err instanceof Error?err.message:"Device sync failed.")}
    finally{setSyncing(false)}
  }
  async function inspect(scope="auto"){
    setBusy(true);setMessage("");setPreview(null);setChoose(false);
    try{const res=await fetch("/api/v1/preview?"+new URLSearchParams({url,scope}));const data=await res.json();
      if(!res.ok) throw Error(typeof data.detail==="string"?data.detail:"Import failed.");
      if(data.chooseScope)setChoose(true);else setPreview(data);
    }catch(e){setMessage(e instanceof Error?e.message:"Import failed.")}finally{setBusy(false)}
  }
  const video=desk?.course.videos[desk.index];
  function savePoint(withNote:boolean){
    if(!desk||!video)return;
    const at=Number(offset);
    if(!offset.trim()||!Number.isSafeInteger(at)||at<0||(video.seconds!==null&&at>video.seconds)){setMessage("Enter a timestamp within this video.");return}
    if(withNote&&!draft.trim())return;
    const notes={...desk.notes};
    if(withNote){notes[video.id]=[...(notes[video.id]||[]),{at,text:draft.trim()}];setDraft("")}
    setMessage("");persist({...desk,at,notes});
  }
  return <main><header>Eleventh-Hour</header><h1>Study desk</h1>
    <section><h2>Import a course</h2><form onSubmit={e=>{e.preventDefault();void inspect()}}>
    <label>YouTube video or playlist<input type="url" required value={url} disabled={busy} onChange={e=>{setUrl(e.target.value);setChoose(false);setPreview(null)}} placeholder="https://www.youtube.com/…"/></label>
    <button disabled={busy}>{busy?"Reading course…":"Preview course"}</button></form>
    {choose&&<p><button onClick={()=>inspect("video")}>This video</button> <button onClick={()=>inspect("playlist")}>Full playlist</button></p>}
    {preview&&<article><h3>{preview.title}</h3><p>{preview.videos.length} playable · {preview.unavailable} unavailable · {Math.round(preview.videos.reduce((n,v)=>n+(v.seconds||0),0)/60)} known minutes</p>
    <button onClick={()=>{if(desk&&desk.course.id!==preview.id&&!window.confirm("Replace the course and notes saved on this browser?"))return;
    if(desk?.course.id!==preview.id){persist({course:preview,index:0,at:0,notes:{}});setOffset("0");setDraft("")}setPreview(null)}}>Open course</button></article>}</section>
    <section><h2>Continue on another device</h2>
    <p>Save your desk, then open this site on your other device and enter the private key. Anyone with the key can read and update this desk.</p>
    <label>Private device key<input type="password" autoComplete="off" value={deviceKey} onChange={e=>setDeviceKey(e.target.value)}/></label>
    <button disabled={syncing||!desk} onClick={()=>device("publish")}>Save desk for other devices</button>{" "}
    <button disabled={syncing} onClick={()=>device("load")}>Load saved desk</button>{" "}
    <button onClick={()=>{const link=JSON.parse(localStorage.getItem(storage+".device")||"null");if(link)window.prompt("Copy your private device key",link.key);else setMessage("Save your desk first.")}}>Show saved key</button></section>
    <p role="status">{message}</p>
    {desk&&video&&<section><h2>{desk.course.title}</h2><label>Lecture<select value={desk.index} onChange={e=>{persist({...desk,index:Number(e.target.value),at:0});setOffset("0");setDraft("")}}>
    {desk.course.videos.map((v,i)=><option key={i} value={i}>{i+1}. {v.title}</option>)}</select></label>
    <iframe title={video.title} src={`https://www.youtube-nocookie.com/embed/${video.id}?start=${desk.at}`} allowFullScreen/>
    <h3>Timestamped notebook</h3><label>Video timestamp in seconds<input type="number" min="0" value={offset} onChange={e=>setOffset(e.target.value)}/></label>
    <button onClick={()=>savePoint(false)}>Save resume point</button>
    <label>Lecture note<textarea value={draft} onChange={e=>setDraft(e.target.value)}/></label>
    <button disabled={!draft.trim()} onClick={()=>savePoint(true)}>Save note at timestamp</button>
    {(desk.notes[video.id]||[]).map((note,i)=><p key={i}><button onClick={()=>{persist({...desk,at:note.at});setOffset(String(note.at))}}>{clock(note.at)}</button> {note.text}</p>)}</section>}
  </main>
}
