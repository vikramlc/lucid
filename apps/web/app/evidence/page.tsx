'use client';

import Link from 'next/link';
import {useEffect,useState} from 'react';

type CheckedClaim={id:string;claim:string;support:string;limitation:string;source_url:string;source_label:string;checked_at:string};
type CheckedArticle={article_title:string;claims:CheckedClaim[]};
type DraftClaim={brief_id:string;document_title:string;publisher:string;status:string;claim:string;caveat:string;passage:string;source_url:string};
type EvidenceData={checked:CheckedArticle[];drafts:DraftClaim[]};

export default function EvidenceArchive(){
  const [data,setData]=useState<EvidenceData|null>(null);
  const [error,setError]=useState('');
  useEffect(()=>{
    let active=true;
    async function load(){
      const id=localStorage.getItem('lucid-local-workspace');
      try{
        let response=await fetch(id?`/api/workspaces/${encodeURIComponent(id)}/evidence`:'/api/evidence',{cache:'no-store'});
        if(response.status===404&&id)response=await fetch('/api/evidence',{cache:'no-store'});
        if(!response.ok)throw new Error('Could not load the evidence archive');
        if(active)setData(await response.json());
      }catch(e){if(active)setError((e as Error).message)}
    }
    void load();
    return()=>{active=false};
  },[]);
  const checkedCount=data?.checked.reduce((sum,article)=>sum+article.claims.length,0)||0;
  return <div className="reading evidencearchive">
    <header><Link href="/">← Your desk</Link><span>lucid.</span></header>
    <main>
      <p className="eyebrow">EVIDENCE ARCHIVE</p>
      <h1>Trace the claim<br/><em>back to its source.</em></h1>
      <p className="lede">See what supports a claim, where that support ends, and which claims still need review.</p>
      {error&&<p className="error" role="alert">{error}</p>}
      {!data&&!error&&<p className="empty" role="status">Loading evidence…</p>}
      {data&&<>
        <section className="evidencesection">
          <div className="sectionhead"><h2>Your desk</h2><span>{data.drafts.length} source-linked claim{data.drafts.length===1?'':'s'}</span></div>
          <p className="evidencenote">The status on each card distinguishes a source-mapped lesson from an AI draft. Open the original for full context.</p>
          {data.drafts.length===0?<div className="empty">No AI draft claims in this goal yet. Source previews do not include claim-level evidence.</div>:data.drafts.map((item,i)=><article className="evidence" key={`${item.brief_id}-${i}`}>
            <p className="eyebrow">{item.status==='curated'?'SOURCE-MAPPED LESSON':'AI DRAFT'} · {item.publisher}</p>
            <h3>{item.claim}</h3>
            <p><b>Source passage:</b> {item.passage}</p>
            <p><b>Boundary:</b> {item.caveat}</p>
            <div className="evidencelinks"><Link href={`/brief/${item.brief_id}`}>Read brief →</Link><a href={item.source_url} target="_blank" rel="noopener noreferrer">Open original ↗</a></div>
          </article>)}
        </section>
        <section className="evidencesection">
          <div className="sectionhead"><h2>Checked archive</h2><span>{checkedCount} checked claims</span></div>
          <p className="evidencenote">These claims were manually mapped to specific passages in the earlier Lucid research archive. The check dates appear with each source.</p>
          {data.checked.map(article=><div className="evidencegroup" key={article.article_title}>
            <h3>{article.article_title}</h3>
            {article.claims.map(item=><article className="evidence" key={item.id}>
              <p className="eyebrow">CHECKED {item.checked_at}</p>
              <h3>{item.claim}</h3>
              <p><b>What supports it:</b> {item.support}</p>
              <p><b>Boundary:</b> {item.limitation}</p>
              <a href={item.source_url} target="_blank" rel="noopener noreferrer">{item.source_label} ↗</a>
            </article>)}
          </div>)}
        </section>
      </>}
    </main>
  </div>;
}
