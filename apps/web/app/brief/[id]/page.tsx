'use client';

import {use,useEffect,useState} from 'react';
import Link from 'next/link';

type Citation={claim:string;caveat:string;passage:string;heading:string;source_url:string};
type SourceNote={heading:string;excerpt:string;source_url:string};
type SourceCode={heading:string;language:string;code:string};
type Lesson={headline:string;dek:string;concept:string;mechanism:string;worked_example:string;implementation_steps:string[];verification_steps:string[];limitations:string[];quiz:{question:string;answer:string};source_code:SourceCode[]};
type Brief={id:string;headline:string;summary:string;relevance:string;implementation:string;limitation:string;model:string;status:string;document:{title:string;url:string;publisher:string;published_at:string};citations:Citation[];source_guide:SourceNote[];lesson:Lesson|null};
type Job={id:string;status:string;stage:string;error:string};

async function getBrief(id:string){
  const response=await fetch(`/api/briefs/${id}`,{cache:'no-store'});
  const body=await response.json();
  if(!response.ok)throw new Error(body.detail||'Brief unavailable');
  return body as Brief;
}
function inlineCode(value:string){
  return value.split(/(`[^`]+`)/g).map((part,i)=>part.startsWith('`')&&part.endsWith('`')?<code key={i}>{part.slice(1,-1)}</code>:part);
}
export default function BriefPage({params}:{params:Promise<{id:string}>}){
  const {id}=use(params);
  const [brief,setBrief]=useState<Brief|null>(null);
  const [job,setJob]=useState<Job|null>(null);
  const [error,setError]=useState('');
  const [quizOpen,setQuizOpen]=useState(false);

  async function expand(force=false){
    try{
      setError('');
      const response=await fetch(`/api/briefs/${id}/${force?'regenerate':'expand'}`,{method:'POST'});
      const body=await response.json();
      if(!response.ok)throw new Error(body.detail||'Could not start the full lesson');
      setJob(body as Job);
      if(body.status==='done')setBrief(await getBrief(id));
    }catch(e){setError((e as Error).message)}
  }
  useEffect(()=>{
    let active=true;
    getBrief(id).then(b=>{if(!active)return;setBrief(b);if(!b.lesson)void expand()}).catch(e=>{if(active)setError(e.message)});
    return()=>{active=false};
  },[id]);
  useEffect(()=>{
    if(!job?.id||!['queued','running'].includes(job.status))return;
    const timer=setInterval(async()=>{
      try{
        const response=await fetch(`/api/jobs/${job.id}`,{cache:'no-store'});
        const current=await response.json() as Job;
        setJob(current);
        if(current.status==='done')setBrief(await getBrief(id));
      }catch(e){setError((e as Error).message)}
    },2000);
    return()=>clearInterval(timer);
  },[job?.id,job?.status,id]);

  const lesson=brief?.lesson;
  return <div className="reading fullbrief">
    <header><Link href="/">← Your desk</Link><span>lucid.</span></header>
    <main>
      {error&&!brief&&<p role="alert" className="error">{error}</p>}
      {!brief&&!error&&<p role="status">Loading brief…</p>}
      {brief&&<>
        <p className="eyebrow">{brief.document.publisher} · {brief.status==='curated'?'SOURCE-MAPPED LESSON':lesson?'AI LESSON DRAFT':brief.status==='ai_draft'?'AI DRAFT':'SOURCE PREVIEW'}</p>
        <h1>{lesson?.headline||brief.headline}</h1>
        <p className="lede">{lesson?.dek||brief.relevance}</p>
        <div className="trust">{brief.status==='curated'?'This Lucid lesson was mapped to the cited documentation. The code excerpts come from the source; they have not been run in your environment.':lesson?'This is an AI-written lesson grounded in the linked source passages. Claims and code have not been independently tested.':'A source preview is available while Lucid prepares a fuller lesson.'} <a href={brief.document.url} target="_blank" rel="noopener noreferrer">Open original ↗</a></div>
        {lesson&&job&&['queued','running','failed'].includes(job.status)&&<section className="lessonprogress" aria-live="polite"><span className="pulse"/><div><h2>{job.status==='failed'?'Rewrite did not complete':'Rewriting this lesson'}</h2><p>{job.error||job.stage}</p></div>{job.status==='failed'&&<button className="quiet" onClick={()=>void expand(true)}>Try again</button>}</section>}
        {!lesson&&<section className="lessonprogress" aria-live="polite">
          <span className="pulse"/>
          <div><h2>{job&&['queued','running'].includes(job.status)?'Building the full lesson':job?.status==='failed'?'Full lesson could not be completed':'Preparing a fuller explanation'}</h2><p>{job&&['queued','running'].includes(job.status)?job.stage:job?.error||'You can read the source guide below while Lucid works.'}</p></div>
          {job?.status==='failed'&&<button className="quiet" onClick={()=>void expand()}>Try again</button>}
        </section>}
        {error&&<p className="error" role="alert">{error}</p>}
        {lesson?<>
          <nav className="briefnav" aria-label="On this page"><a href="#concept">Concept</a><a href="#mechanism">How it works</a><a href="#example">Example</a><a href="#build">Build it</a><a href="#evidence">Evidence</a></nav>
          <section id="concept"><p className="eyebrow">01 / THE CONCEPT</p><h2>What is the idea?</h2><p>{inlineCode(lesson.concept)}</p></section>
          <section id="mechanism"><p className="eyebrow">02 / HOW IT WORKS</p><h2>What happens under the hood?</h2><p>{inlineCode(lesson.mechanism)}</p></section>
          <section id="example"><p className="eyebrow">03 / WORKED EXAMPLE</p><h2>Follow one case</h2><p>{inlineCode(lesson.worked_example)}</p></section>
          <section id="build"><p className="eyebrow">04 / APPLY IT</p><h2>Build it, step by step</h2><ol className="lessonsteps">{lesson.implementation_steps.map((step,i)=><li key={i}>{inlineCode(step)}</li>)}</ol>
            {lesson.source_code.length>0&&<div className="sourcecode"><h3>Code excerpts from the source</h3><p className="meta">These are excerpts, not a complete runnable project. Follow the original guide for its full setup and dependencies.</p>{lesson.source_code.map((sample,i)=><div key={i}><p className="meta">{sample.heading} · {sample.language||'code'}</p><pre><code>{sample.code}</code></pre></div>)}<a href={brief.document.url} target="_blank" rel="noopener noreferrer">View the complete code in the source ↗</a></div>}
          </section>
          <section><p className="eyebrow">05 / CHECK YOUR WORK</p><h2>How would you verify it?</h2><ul className="lessonlist">{lesson.verification_steps.map((step,i)=><li key={i}>{inlineCode(step)}</li>)}</ul></section>
          <section id="evidence"><p className="eyebrow">06 / EVIDENCE LENS</p><h2>What supports the claims?</h2><p className="evidencenote">{brief.status==='curated'?'These claims were mapped to the cited documentation. Check the original for full context.':'These mappings were generated from source passages and still need human review.'}</p>{brief.citations.map((c,i)=><article className="evidence" key={i}><h3>{c.claim}</h3><p><b>Source passage:</b> {c.passage}</p><p><b>Boundary:</b> {c.caveat}</p><a href={c.source_url} target="_blank" rel="noopener noreferrer">Open source ↗</a></article>)}</section>
          <section><p className="eyebrow">07 / TRADEOFFS</p><h2>Where might it fail?</h2><ul className="lessonlist">{lesson.limitations.map((point,i)=><li key={i}>{inlineCode(point)}</li>)}</ul></section>
          <section className="selfcheck"><p className="eyebrow">RECALL CHECK</p><h2>Can you explain it back?</h2><p>{inlineCode(lesson.quiz.question)}</p><button className="quiet" aria-expanded={quizOpen} onClick={()=>setQuizOpen(!quizOpen)}>{quizOpen?'Hide explanation':'Reveal explanation'}</button>{quizOpen&&<p>{inlineCode(lesson.quiz.answer)}</p>}</section>
        </>:<>
          <section><h2>Quick source preview</h2><p>{brief.summary}</p></section>
          <section><h2>Read the source in context</h2><p className="evidencenote">These short excerpts point to the most useful parts of the original. They are not a substitute for the full article.</p>{brief.source_guide.map((note,i)=><article className="evidence" key={i}><h3>{note.heading}</h3><p>{note.excerpt}</p><a href={note.source_url} target="_blank" rel="noopener noreferrer">Open this source section ↗</a></article>)}</section>
        </>}
        <div className="cardactions"><Link className="primary" href="/lab">Explore mini labs ↗</Link><Link className="quiet" href="/evidence">Evidence archive →</Link>{lesson&&brief.status!=='curated'&&<button className="quiet" disabled={job?.status==='queued'||job?.status==='running'} onClick={()=>void expand(true)}>Rewrite lesson</button>}<a className="quiet" href={brief.document.url} target="_blank" rel="noopener noreferrer">Original source ↗</a></div>
      </>}
    </main>
  </div>;
}
