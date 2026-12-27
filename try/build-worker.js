"use strict";
const expected = "28c49475f4a0d40af2377a2591d85fce0336766a43c80a79ce041c1804736ad7";
let runtime;
async function start(){
 const file = await fetch(new URL("build_lab.py", self.location.href), { credentials:"omit",redirect:"error" });
 if(!file.ok)throw new Error("fixture");
 const bytes=await file.arrayBuffer();
 const hash=[...new Uint8Array(await crypto.subtle.digest("SHA-256",bytes))].map(n=>n.toString(16).padStart(2,"0")).join("");
 if(hash!==expected)throw new Error("mismatch");
 self.postMessage({phase:"verified"});
 const indexURL=new URL("pyodide/",self.location.href).href;
 importScripts(indexURL+"pyodide.js");
 const py=await loadPyodide({indexURL,packages:[],fullStdLib:false});
 self.postMessage({phase:"executing"});
 py.runPython("__name__ = 'review_demo'");
 py.runPython(new TextDecoder().decode(bytes));
 const suites=JSON.parse(py.runPython("json.dumps(outcome())"));
 const python=py.runPython("sys.version.split()[0]");
 const compare=py.globals.get("inspect_json");
 return {suites,python,compare,py};
}
self.onmessage=async ({data})=>{
 const id=data?.id;
 if(!Number.isSafeInteger(id)||typeof data?.build!=="string"||data.build.length>64||
    (data.build&&!/^[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)*$/.test(data.build))){
    self.postMessage({id,phase:"invalid"});return;
 }
 try{
  const {suites,python,compare,py}=await(runtime??=start());
  if(data.sweep===true){
   self.postMessage({id,phase:"batch",result:JSON.parse(py.runPython("json.dumps(sweep())")),python});
   return;
  }
  self.postMessage({id,phase:"complete",suites,python,run:JSON.parse(compare(data.build))});
 }catch(e){
  runtime=null;
  self.postMessage({id,phase:"unavailable"});
 }
};
