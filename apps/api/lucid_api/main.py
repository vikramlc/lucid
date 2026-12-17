from contextlib import asynccontextmanager
import json
from fastapi import FastAPI, Depends, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload
from .db import Base, engine, SessionLocal, Workspace, Document, Brief, BriefLesson, Citation, Passage, Job, JobTarget, Saved, LabAttempt
from .content import seed, LEGACY
from .worker import choose, score

@asynccontextmanager
async def lifespan(app):
    Base.metadata.create_all(engine)
    with SessionLocal() as db: seed(db)
    yield
app=FastAPI(title='Lucid Local API',version='0.1',lifespan=lifespan)
app.add_middleware(CORSMiddleware,allow_origins=['http://localhost:3005','http://127.0.0.1:3005'],allow_methods=['GET','POST','PATCH','DELETE'],allow_headers=['*'])
def session():
    with SessionLocal() as db:yield db
class Profile(BaseModel):
    goal:str=Field(min_length=3,max_length=400)
    role:str=Field(default='Exploring',max_length=100)
    level:str=Field(default='Some experience',max_length=40)
    minutes:int=Field(default=20,ge=5,le=120)
    context:str=Field(default='',max_length=500)
class Update(Profile):pass

def workspace_or_404(db,id):
    obj=db.get(Workspace,id)
    if not obj:raise HTTPException(404,'Workspace not found')
    return obj

def profile_json(w):return {'id':w.id,'goal':w.goal,'role':w.role,'level':w.level,'minutes':w.minutes,'context':w.context}
def doc_json(d):return {'id':d.id,'title':d.title,'publisher':d.publisher,'url':d.canonical_url,'published_at':d.published_at,'fetched_at':d.fetched_at.isoformat() if d.fetched_at else None,'status':d.status,'source_kind':d.source_kind}
def checked_evidence():
    rows=json.loads((LEGACY/'evidence.json').read_text())['articles']
    result=[]
    for slug,claims in rows.items():
        path=LEGACY/'articles'/f'{slug}.json'
        title=json.loads(path.read_text())['headline'] if path.exists() else slug.replace('-',' ')
        result.append({'article_title':title,'claims':claims})
    return result
def evidence_json(db,workspace_id=None):
    drafts=[]
    if workspace_id:
        workspace_or_404(db,workspace_id)
        for b in db.scalars(select(Brief).where(Brief.workspace_id==workspace_id,Brief.status.in_(['ai_draft','curated'])).order_by(Brief.created_at.desc())):
            d=db.get(Document,b.document_id)
            for c in db.scalars(select(Citation).where(Citation.brief_id==b.id)):
                p=db.get(Passage,c.passage_id)
                if p and p.document_id==d.id:
                    drafts.append({'brief_id':b.id,'document_title':d.title,'publisher':d.publisher,'status':b.status,'claim':c.claim,'caveat':c.caveat,'passage':p.body[:500]+('…' if len(p.body)>500 else ''),'source_url':d.canonical_url+('#'+p.anchor if p.anchor else '')})
    return {'checked':checked_evidence(),'drafts':drafts}
@app.get('/health')
def health():return {'ok':True}
@app.get('/evidence')
def evidence(db:Session=Depends(session)):
    return evidence_json(db)
@app.get('/workspaces/{id}/evidence')
def workspace_evidence(id:str,db:Session=Depends(session)):
    return evidence_json(db,id)
@app.post('/workspaces',status_code=201)
def create(profile:Profile,db:Session=Depends(session)):
    w=Workspace(**profile.model_dump());db.add(w);db.commit();return profile_json(w)
@app.get('/workspaces')
def list_workspaces(db:Session=Depends(session)):
    return [profile_json(w) for w in db.scalars(select(Workspace).order_by(Workspace.created_at.desc()).limit(20))]
@app.get('/workspaces/{id}')
def get_workspace(id:str,db:Session=Depends(session)):return profile_json(workspace_or_404(db,id))
@app.patch('/workspaces/{id}')
def update_workspace(id:str,profile:Update,db:Session=Depends(session)):
    w=workspace_or_404(db,id)
    for k,v in profile.model_dump().items():setattr(w,k,v)
    db.commit();return profile_json(w)
@app.get('/workspaces/{id}/desk')
def desk(id:str,db:Session=Depends(session)):
    w=workspace_or_404(db,id)
    docs=choose(db,w)
    saved={row.document_id for row in db.scalars(select(Saved).where(Saved.workspace_id==id))}
    for d in db.scalars(select(Document).where(Document.id.in_(saved),Document.status!='retired')):
        if d not in docs:docs.append(d)
    briefs={b.document_id:b for b in db.scalars(select(Brief).where(Brief.workspace_id==id))}
    jobs=list(db.scalars(select(Job).where(Job.workspace_id==id).order_by(Job.created_at.desc()).limit(1)))
    return {'workspace':profile_json(w),'items':[{**doc_json(d),'relevance_score':score(w,d),'why':('Matches your goal or profile' if score(w,d)>=3 else 'Saved for later'),'brief_id':briefs[d.id].id if d.id in briefs else None,'brief_status':briefs[d.id].status if d.id in briefs else None,'saved':d.id in saved} for d in docs],'job':job_json(jobs[0]) if jobs else None}
def job_json(j):return {'id':j.id,'status':j.status,'stage':j.stage,'error':j.error,'attempts':j.attempts}
@app.post('/workspaces/{id}/refresh',status_code=202)
def refresh(id:str,db:Session=Depends(session)):
    workspace_or_404(db,id)
    active=db.scalar(select(Job).where(Job.workspace_id==id,Job.status.in_(['queued','running'])).order_by(Job.created_at.desc()).limit(1))
    if active:return job_json(active)
    job=Job(workspace_id=id);db.add(job);db.commit();return job_json(job)
@app.get('/jobs/{id}')
def get_job(id:str,db:Session=Depends(session)):
    j=db.get(Job,id)
    if not j:raise HTTPException(404,'Job not found')
    return job_json(j)
@app.post('/jobs/{id}/cancel')
def cancel(id:str,db:Session=Depends(session)):
    j=db.get(Job,id)
    if not j:raise HTTPException(404,'Job not found')
    if j.status in ['queued','running']:j.status='cancelled';j.stage='Cancelled';db.commit()
    return job_json(j)
@app.post('/briefs/{id}/expand',status_code=202)
def expand_brief(id:str,db:Session=Depends(session)):
    return queue_brief_job(id,db,False)
@app.post('/briefs/{id}/regenerate',status_code=202)
def regenerate_brief(id:str,db:Session=Depends(session)):
    return queue_brief_job(id,db,True)
def queue_brief_job(id,db,force):
    b=db.get(Brief,id)
    if not b:raise HTTPException(404,'Brief not found')
    if db.get(BriefLesson,id) and not force:return {'id':'','status':'done','stage':'Full lesson ready','error':'','attempts':0}
    active=db.scalar(select(Job).join(JobTarget,JobTarget.job_id==Job.id).where(JobTarget.brief_id==id,Job.status.in_(['queued','running'])).limit(1))
    if active:return job_json(active)
    job=Job(workspace_id=b.workspace_id,kind='regenerate' if force else 'expand');db.add(job);db.flush()
    db.add(JobTarget(job_id=job.id,brief_id=id));db.commit()
    return job_json(job)
@app.get('/briefs/{id}')
def brief(id:str,db:Session=Depends(session)):
    b=db.get(Brief,id)
    if not b:raise HTTPException(404,'Brief not found')
    d=db.get(Document,b.document_id);w=db.get(Workspace,b.workspace_id)
    citations=[]
    for c in db.scalars(select(Citation).where(Citation.brief_id==id)):
        p=db.get(Passage,c.passage_id)
        if p and p.document_id==d.id:citations.append({'claim':c.claim,'caveat':c.caveat,'passage':p.body[:500]+('…' if len(p.body)>500 else ''),'heading':p.heading,'source_url':d.canonical_url+('#'+p.anchor if p.anchor else '')})
    summary=b.summary
    if b.status=='source_only' and len(summary)>360: summary=summary[:360].rstrip()+'…'
    passages=list(db.scalars(select(Passage).where(Passage.document_id==d.id).order_by(Passage.position)))
    guide=[];seen=set()
    for p in passages:
        if p.heading in seen:continue
        seen.add(p.heading)
        guide.append({'heading':p.heading or 'Source note','excerpt':p.body[:380]+('…' if len(p.body)>380 else ''),'source_url':d.canonical_url+('#'+p.anchor if p.anchor else '')})
        if len(guide)==5:break
    lesson=db.get(BriefLesson,b.id)
    return {'id':b.id,'workspace_id':w.id,'document':doc_json(d),'headline':b.headline,'summary':summary,'relevance':b.relevance,'implementation':b.implementation,'limitation':b.limitation,'model':b.model,'status':b.status,'citations':citations,'source_guide':guide,'lesson':json.loads(lesson.payload) if lesson else None}
@app.put('/workspaces/{wid}/saved/{did}')
def save(wid:str,did:str,db:Session=Depends(session)):
    workspace_or_404(db,wid)
    if not db.get(Document,did):raise HTTPException(404,'Document not found')
    if not db.get(Saved,(wid,did)):db.add(Saved(workspace_id=wid,document_id=did));db.commit()
    return {'saved':True}
@app.delete('/workspaces/{wid}/saved/{did}')
def unsave(wid:str,did:str,db:Session=Depends(session)):
    row=db.get(Saved,(wid,did))
    if row:db.delete(row);db.commit()
    return {'saved':False}

class AttemptInput(BaseModel):
    use_key: bool
    operation_count: int = Field(ge=1,le=3)
@app.post('/workspaces/{wid}/labs/retry-safety/attempts')
def record_attempt(wid:str,attempt:AttemptInput,db:Session=Depends(session)):
    workspace_or_404(db,wid)
    expected=1 if attempt.use_key else 3
    if attempt.operation_count!=expected:raise HTTPException(422,'Attempt result does not match the exercise')
    row=LabAttempt(workspace_id=wid,lab_id='retry-safety',**attempt.model_dump());db.add(row);db.commit()
    return {'id':row.id,'recorded':True,'attempts':len(list(db.scalars(select(LabAttempt).where(LabAttempt.workspace_id==wid))))}
@app.get('/workspaces/{wid}/labs/retry-safety/attempts')
def list_attempts(wid:str,db:Session=Depends(session)):
    workspace_or_404(db,wid)
    rows=db.scalars(select(LabAttempt).where(LabAttempt.workspace_id==wid).order_by(LabAttempt.created_at.desc()).limit(10))
    return [{'use_key':r.use_key,'operation_count':r.operation_count,'at':r.created_at.isoformat()} for r in rows]
