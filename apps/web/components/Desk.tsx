'use client';

import {useEffect, useState} from 'react';

type Profile = {id:string; goal:string; role:string; level:string; minutes:number; context:string};
type Item = {id:string; title:string; publisher:string; url:string; published_at:string; status:string; source_kind:string; why:string; brief_id:string|null; brief_status:string|null; saved:boolean; relevance_score:number};
type Job = {id:string; status:string; stage:string; error:string};
type DeskData = {workspace:Profile; items:Item[]; job:Job|null};
const empty = {goal:'', role:'Backend engineer', level:'Some experience', minutes:20, context:''};

async function call<T>(path:string, init?:RequestInit):Promise<T> {
  const res = await fetch('/api'+path, {...init, headers:{'content-type':'application/json'}, cache:'no-store'});
  const body = await res.json();
  if (!res.ok) throw new Error(body.detail || 'Request failed');
  return body as T;
}

export default function Desk() {
  const [form,setForm] = useState(empty);
  const [workspace,setWorkspace] = useState<Profile|null>(null);
  const [recent,setRecent] = useState<Profile[]>([]);
  const [data,setData] = useState<DeskData|null>(null);
  const [busy,setBusy] = useState(false);
  const [error,setError] = useState('');
  const [view,setView] = useState<'all'|'saved'>('all');

  async function load(id:string) {
    try {
      const d=await call<DeskData>(`/workspaces/${id}/desk`);
      setWorkspace(d.workspace); setData(d); setError('');
    } catch (e) {setError((e as Error).message)}
  }
  async function loadRecent() {
    try {setRecent(await call<Profile[]>('/workspaces'))} catch (e) {setError((e as Error).message)}
  }
  useEffect(()=>{void loadRecent(); const id=localStorage.getItem('lucid-local-workspace'); if(id) void load(id)},[]);
  useEffect(()=>{
    if (!data?.job || !['queued','running'].includes(data.job.status)) return;
    const timer=setInterval(()=>void load(data.workspace.id),2000);
    return ()=>clearInterval(timer);
  },[data?.job?.status,data?.workspace?.id]);

  async function submit(e:React.FormEvent) {
    e.preventDefault(); setBusy(true); setError('');
    try {
      const p=await call<Profile>('/workspaces',{method:'POST',body:JSON.stringify(form)});
      localStorage.setItem('lucid-local-workspace',p.id);
      setWorkspace(p); await load(p.id); await loadRecent(); await refresh(p.id);
    } catch(err) {setError((err as Error).message)} finally {setBusy(false)}
  }
  async function refresh(id=workspace?.id) {
    if(!id) return;
    setBusy(true);
    try {await call(`/workspaces/${id}/refresh`,{method:'POST'}); await load(id)}
    catch(e) {setError((e as Error).message)} finally {setBusy(false)}
  }
  async function toggleSave(item:Item) {
    if(!workspace) return;
    try {await call(`/workspaces/${workspace.id}/saved/${item.id}`,{method:item.saved?'DELETE':'PUT'}); await load(workspace.id)}
    catch(e) {setError((e as Error).message)}
  }
  function openWorkspace(id:string) {localStorage.setItem('lucid-local-workspace',id); setView('all'); void load(id)}
  function startNew() {localStorage.removeItem('lucid-local-workspace'); setWorkspace(null); setData(null); setForm(empty); setError(''); setView('all')}
  const visible=data?.items.filter(x=>view==='all'||x.saved)||[];
  const jobActive=['queued','running'].includes(data?.job?.status||'');

  return <div className="shell">
    <aside className="sidebar">
      <a className="brand" href="/" aria-label="Lucid home"><span>l</span>ucid.</a>
      <div><span className="navlabel">YOUR WORKSPACE</span>
        <nav aria-label="Main navigation">
          <button className={view==='all'?'active':''} onClick={()=>setView('all')}>◈ &nbsp;Your desk</button>
          <button className={view==='saved'?'active':''} onClick={()=>setView('saved')}>▧ &nbsp;Saved</button>
          <a href="https://vikramlc.github.io/lucid/evidence.html">◎ &nbsp;Evidence archive</a>
          <a href="/lab">◇ &nbsp;Mini lab</a>
        </nav>
      </div>
      {recent.length>0&&<div className="recent"><span className="navlabel">RECENT GOALS</span><div className="recentlist">{recent.slice(0,5).map(p=><button key={p.id} className={workspace?.id===p.id?'selected':''} onClick={()=>openWorkspace(p.id)} title={p.goal}>{p.goal}</button>)}</div></div>}
      <div className="sidebarfoot"><p>Understand the idea.<br/>Inspect its source.<br/>Try something useful.</p><a href="https://vikramlc.github.io/lucid/">Current Lucid site ↗</a></div>
    </aside>
    <div className="main">
      <header className="topbar"><span>Research desk <b>/</b> {workspace?'Your learning path':'Start here'}</span><span className="localbadge">LOCAL PREVIEW</span></header>
      <main className="content">
        {!workspace?<>
          <p className="eyebrow">A PERSONAL RESEARCH DESK</p>
          <h1>What are you<br/><em>working toward?</em></h1>
          <p className="lede">Tell Lucid your goal. We&apos;ll find useful sources and help you move from reading to doing.</p>
          <form onSubmit={submit} className="onboarding">
            <label>Your learning goal<textarea required minLength={3} maxLength={400} placeholder="For example: Build APIs that stay reliable when requests are retried" value={form.goal} onChange={e=>setForm({...form,goal:e.target.value})}/></label>
            <div className="examples">{['Build reliable APIs','Understand data pipelines','Improve frontend performance'].map(x=><button type="button" key={x} onClick={()=>setForm({...form,goal:x})}>{x}</button>)}</div>
            <div className="fields">
              <label>Your role<input list="role-suggestions" maxLength={100} value={form.role} onChange={e=>setForm({...form,role:e.target.value})}/><datalist id="role-suggestions">{['Backend engineer','Data engineer','Frontend engineer','Engineering manager','Exploring'].map(x=><option key={x} value={x}/>)}</datalist></label>
              <label>Starting point<select value={form.level} onChange={e=>setForm({...form,level:e.target.value})}>{['Learning the basics','Some experience','Going deeper'].map(x=><option key={x}>{x}</option>)}</select></label>
              <label>Time today<select value={form.minutes} onChange={e=>setForm({...form,minutes:Number(e.target.value)})}>{[10,20,40].map(x=><option key={x} value={x}>{x} minutes</option>)}</select></label>
            </div>
            <details><summary>Make it more relevant to my work</summary><label>Domain, stack, or current challenge<textarea maxLength={500} placeholder="Payments, Python and PostgreSQL. Skip ML research." value={form.context} onChange={e=>setForm({...form,context:e.target.value})}/></label></details>
            <button className="primary" disabled={busy}>Create my desk ↗</button>
          </form>
          {recent.length>0&&<div className="returning"><h2>Continue a goal</h2><div className="returninggoals">{recent.slice(0,3).map(p=><button className="quiet" key={p.id} onClick={()=>openWorkspace(p.id)}>{p.goal} →</button>)}</div></div>}
        </>:<>
          <div className="deskhead"><div><p className="eyebrow">YOUR LEARNING DESK</p><h1>Make one thing <em>clearer.</em></h1><p className="lede">{workspace.goal}</p><p className="meta">{workspace.role} · {workspace.level} · {workspace.minutes} minutes{workspace.context?' · '+workspace.context:''}</p></div><button className="quiet" onClick={startNew}>New goal</button></div>
          <section className="jobbox" aria-live="polite"><span className="pulse"/>{data?.job?`${data.job.stage} · ${data.job.status}`:'Source library ready'}{data?.job?.error&&<span className="joberror">{data.job.error}</span>}{data?.job?.status==='running'&&<button onClick={()=>void call(`/jobs/${data.job?.id}/cancel`,{method:'POST'}).then(()=>load(workspace.id))}>Cancel</button>}<button className="quiet" disabled={busy||['queued','running'].includes(data?.job?.status||'')} onClick={()=>void refresh()}>Refresh sources</button></section>
          <div className="sectionhead"><h2>{view==='saved'?'Saved for later':'Recommended reading'}</h2><span>{visible.length} sources</span></div>
          <div className="cards">{visible.map(item=><article key={item.id} className="sourcecard"><div><p className="eyebrow">{item.publisher} · {item.source_kind.replace('_',' ')}</p><h3>{item.title}</h3><p>{item.why}</p><p className="meta">{item.published_at|| (item.source_kind==='official_docs'?'Living documentation':'Publication date unknown')} · {item.status==='available'?'Source available':item.status==='catalogued'?'Waiting for refresh':'Source link only'}</p></div><div className="cardactions">{item.brief_id&&<a className="primary" href={`/brief/${item.brief_id}`}>Read the brief →</a>}<a className="quiet" href={item.url} target="_blank" rel="noopener noreferrer">Original ↗</a><button className="quiet" aria-pressed={item.saved} onClick={()=>void toggleSave(item)}>{item.saved?'Saved ✓':'Save'}</button></div></article>)}</div>
          {view==='saved'&&visible.length===0&&<div className="empty">Nothing saved yet. Save a source from your desk to keep it here.</div>}
          {view==='all'&&visible.length===0&&<section className="coverage" aria-live="polite"><p className="eyebrow">SOURCE COVERAGE</p><h3>{jobActive?'Looking for relevant reading…':'We could not find a close match yet'}</h3><p>{jobActive?'Lucid is checking its approved source library for this goal. Results will appear here when ready.':'The current library is small, so some goals are outside its coverage. Try a related or more specific goal.'}</p>{!jobActive&&<button className="quiet" onClick={startNew}>Adjust my goal →</button>}</section>}
          <p className="trust">Results come from a small source catalog. Source passages are shown as source material; model drafts are labeled. Check originals before relying on any claim.</p>
        </>}
        {error&&<p className="error" role="alert">{error}</p>}
      </main>
      <footer className="footer">Lucid Local · Sources and model processing run on this machine · <a href="https://vikramlc.github.io/lucid/">Public archive</a></footer>
    </div>
  </div>;
}
