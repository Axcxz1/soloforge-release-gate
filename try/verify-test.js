'use strict';
let ready;
async function checked(url,mark){
 const res=await fetch(new URL(url,self.location.href),{credentials:'omit',redirect:'error'});
 if(!res.ok)throw Error('source');
 const bytes=await res.arrayBuffer();
 const hash=Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256',bytes)),x=>x.toString(16).padStart(2,'0')).join('');
 if(hash!==mark)throw Error('integrity');
 return new Uint8Array(bytes);
}
async function init(){
 const [up,task]=await Promise.all([checked('filesize_lab.py','7781a048c67bb4aeac7a88790ab3d98a53d413a0693681b0af9de8f8acd9c86c'),checked('pickup-cases.py','250a169ef9d1647057206c70b22bc0e8306ba2cf2c52217c9ef2145734203477')]);
 self.postMessage({phase:'python'});
 const url=new URL('pyodide/',self.location.href).href;
 importScripts(url+'pyodide.js');
 const py=await loadPyodide({indexURL:url,fullStdLib:false,packages:[]});
 py.FS.writeFile('filesize_lab.py',up);py.FS.writeFile('fixed_cases.py',task);
 py.runPython("import fixed_cases as fc, json, sys\ndef verify_one(pair, data):\n    q=json.loads(data)\n    if pair not in fc.FIXTURES: raise ValueError('unknown case')\n    return json.dumps(fc.grade(pair,q))");
 return {call:py.globals.get('verify_one'),version:py.runPython('sys.version.split()[0]')};
}
self.onmessage=async({data})=>{
 try{
   if(!Number.isInteger(data.id)||typeof data.pair!=='string'||!data.example||JSON.stringify(data.example).length>400)throw Error('selection');
   const engine=await(ready??=init());
   const res=JSON.parse(engine.call(data.pair,JSON.stringify(data.example)));
   self.postMessage({phase:'done',id:data.id,version:engine.version,result:res});
 }catch(e){self.postMessage({phase:'error',id:data.id,detail:['source','integrity','selection'].includes(e.message)?e.message:'runtime'})}
};
