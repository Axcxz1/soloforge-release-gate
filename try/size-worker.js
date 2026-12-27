'use strict';
const expected='7781a048c67bb4aeac7a88790ab3d98a53d413a0693681b0af9de8f8acd9c86c';
let engine;
async function launch(){
 const raw=await fetch(new URL('filesize_lab.py',self.location.href),{credentials:'omit',redirect:'error'});
 if(!raw.ok)throw new Error('source');
 const bytes=await raw.arrayBuffer();
 const mark=Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256',bytes)),v=>v.toString(16).padStart(2,'0')).join('');
 if(mark!==expected)throw new Error('integrity');
 self.postMessage({phase:'verified'});
 const assets=new URL('pyodide/',self.location.href).href;
 importScripts(assets+'pyodide.js');
 const py=await loadPyodide({indexURL:assets,fullStdLib:false,packages:[]});
 self.postMessage({phase:'executing'});
 py.runPython("__name__ = 'reviewed_fixture'");
 py.runPython(new TextDecoder().decode(bytes));
 const grid=JSON.parse(py.runPython('json.dumps(grid())'));
 const python=py.runPython('sys.version.split()[0]');
 const check=py.globals.get('browser_check');
 return {grid,python,check};
}
self.onmessage=async({data})=>{
 const id=data?.id;
 try{
  if(!Number.isSafeInteger(id)||typeof data.raw!=='string'||!/^[+-]?[0-9]{1,30}$/.test(data.raw)||![0,1,2,3].includes(data.d)||!['decimal','binary','gnu'].includes(data.mode))throw new Error('input');
  const {grid,python,check}=await(engine??=launch());
  const result=JSON.parse(check(data.raw,data.d,data.mode));
  self.postMessage({phase:'complete',id,grid,result,python,expected});
 }catch(e){
  self.postMessage({phase:'error',id,issue:['source','input','integrity'].includes(e.message)?e.message:'runtime'});
 }
};
