'use strict';
// Inputs are signed decimal digits. The Python source is a fixed, locally reviewed fixture.
const sha256='fc6d5d6eeb152b27ed887fac2e067faca0a68f651687c401792dd284fd89160e';
let engine;
async function start(){
  const source=new URL('intword_lab.py',self.location.href);
  const assets=new URL('pyodide/',self.location.href).href;
  const raw=await fetch(source,{credentials:'omit',redirect:'error'});
  if(!raw.ok)throw new Error('unavailable');
  const bytes=await raw.arrayBuffer();
  const digest=[...new Uint8Array(await crypto.subtle.digest('SHA-256',bytes))].map(x=>x.toString(16).padStart(2,'0')).join('');
  if(digest!==sha256)throw new Error('integrity');
  self.postMessage({phase:'verified'});
  importScripts(assets+'pyodide.js');
  const py=await loadPyodide({indexURL:assets,fullStdLib:false,packages:[]});
  self.postMessage({phase:'modules'});
  py.runPython("__name__ = 'reviewed_fixture'\n"+new TextDecoder().decode(bytes));
  const total=JSON.parse(py.runPython('json.dumps(grid())'));
  const call=py.globals.get('browser_check');
  if(total.compared!==792 || total.review!==2 || total.proposal!==514 || total.prior!==8)throw new Error('agreement');
  return {total,call,python:py.runPython('sys.version.split()[0]')};
}
self.onmessage=async({data})=>{
  const id=data?.id;
  try{
    if(!data||!Number.isSafeInteger(id)||typeof data.raw!=='string'||!/^[+-]?[0-9]{1,110}$/.test(data.raw))throw new Error('input');
    const {call,total,python}=await(engine??=start());
    self.postMessage({id,phase:'done',one:JSON.parse(call(data.raw)),total,sha256,python});
  }catch(error){
    const problem=['input','integrity','agreement','unavailable'].includes(error.message)?error.message:'execution';
    self.postMessage({id,phase:'error',problem});
  }
};

