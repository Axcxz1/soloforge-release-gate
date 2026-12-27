'use strict';
let ready;
async function getSource(name,sha){
  const link=new URL(name,self.location.href);
  const res=await fetch(link,{credentials:'omit',redirect:'error'});
  if(!res.ok)throw Error('fetch');
  const raw=await res.arrayBuffer();
  const h=Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256',raw)),s=>s.toString(16).padStart(2,'0')).join('');
  if(h!==sha)throw Error('file integrity');
  return new Uint8Array(raw);
}
async function launch(){
 const [released,local]=await Promise.all([getSource('published-table.py','cd7815765fc75be9a9ea7638b7ad3b259db64cc7a02a6297f3ccf0186ec9b9a2'),getSource('test-table.py','f8a5c50239379f4ad5b84c5a5ecc1c53f843be8dbbea98e3f0f6dc57cd8cfe5d')]);
 self.postMessage({stage:'prepared'});
 const base=new URL('pyodide/',self.location.href).href;
 importScripts(base+'pyodide.js');
 const py=await loadPyodide({indexURL:base,fullStdLib:false,packages:[]});
 for(let [name,bytes]of [['release_table',released],['trial_table',local]]){
   py.FS.mkdir(name);py.FS.writeFile(name+'/__init__.py',bytes);
 }
 py.runPython("import release_table, trial_table, json, sys\ndef exercise(index, width, disable):\n    cell=['False','True',False,'false','No'][index]\n    def show(lib,n):\n        kw={'tablefmt':'plain','disable_numparse':disable}\n        if n:kw['maxcolwidths']=[n]\n        return lib.tabulate([[cell]],**kw)\n    return json.dumps([show(release_table,None),show(release_table,width),show(trial_table,width)])");
 return {call:py.globals.get('exercise'),version:py.runPython('sys.version.split()[0]')};
}
self.onmessage=async({data:m})=>{
 try{
   if(!Number.isInteger(m.id)||!Number.isInteger(m.index)||m.index<0||m.index>4||![3,8,32].includes(m.width)||typeof m.disable!=='boolean')throw Error('input');
   const env=await(ready??=launch());
   const answer=JSON.parse(env.call(m.index,m.width,m.disable));
   self.postMessage({stage:'done',answer,version:env.version,id:m.id});
 }catch(e){self.postMessage({stage:'failed',id:m.id,code:e.message==='file integrity'?'integrity':'runtime'})}
};
