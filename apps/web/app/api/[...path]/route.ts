import { NextRequest, NextResponse } from 'next/server';
async function proxy(req: NextRequest, context: {params:Promise<{path:string[]}>}) {
  const {path}=await context.params;
  if (!path.length || path.some(p=>p==='..')) return NextResponse.json({detail:'Invalid path'},{status:400});
  const url=`${process.env.API_INTERNAL_URL || 'http://localhost:8015'}/${path.map(encodeURIComponent).join('/')}`;
  try {
    const res=await fetch(url,{method:req.method,headers:{'content-type':'application/json'},body:['POST','PUT','PATCH'].includes(req.method)?await req.text():undefined,cache:'no-store'});
    return new NextResponse(await res.text(),{status:res.status,headers:{'content-type':'application/json'}});
  } catch {return NextResponse.json({detail:'Local API is unavailable'},{status:503});}
}
export const GET=proxy;export const POST=proxy;export const PUT=proxy;export const PATCH=proxy;export const DELETE=proxy;
