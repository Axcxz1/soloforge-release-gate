'use strict';
// An ephemeral SQLite database. Only fixed statements run. The page sends recorded decisions,
// never SQL or model-authored code. No session, persistence, telemetry or external request.
importScripts('engine/sql-wasm.js');
const engine=initSqlJs({locateFile:f=>'engine/'+f});
const code={A:1,B:2,AB:3,'':0};
function run(SQLite,caseRow){
 const db=new SQLite.Database();
 const defined=k=>Object.hasOwn(code,k);
 try{
  const {mode,mapped,eligible}=caseRow;
  if(!Array.isArray(mapped)||mapped.length<1||mapped.length>2||mapped.some(q=>!defined(q))||
     !defined(eligible)||!['inside','key','after'].includes(mode))throw Error('invalid input');
  const unique=mode==='inside'?'':' UNIQUE';
  db.run('CREATE TABLE work (job TEXT'+unique+', lane TEXT NOT NULL)');
  const events=[];
  function save(lane){
   db.run(mode==='inside'?'INSERT INTO work(job,lane) VALUES (?,?)':'INSERT OR IGNORE INTO work(job,lane) VALUES (?,?)',
     ['one-review',lane]);
   events.push({lane,kind:db.getRowsModified()?'insert':'skip'});
  }
  let accepted='';
  for(const proposed of mapped){
   if(proposed&&mode!=='after')save(proposed);
   const passed=proposed.length>0&&[...proposed].every(letter=>eligible.includes(letter));
   events.push({lane:proposed,kind:passed?'accept':'deny'});
   if(passed){accepted=proposed;break}
  }
  if(accepted&&mode==='after')save(accepted);
  // Reopen a serialized copy. Do not infer writes from changes() alone.
  const disk=new SQLite.Database(db.export());
  try{
   const written=(disk.exec('SELECT lane FROM work ORDER BY rowid')[0]?.values||[]).map(([l])=>l);
   return {accepted,written,events,version:disk.exec('SELECT sqlite_version()')[0].values[0][0]};
  }finally{disk.close()}
 }finally{db.close()}
}
self.onmessage=async event=>{
 const {request,rows}=event.data;
 try{
  const SQL=await engine;
  if(rows.length>200)throw Error('unknown payload');
  self.postMessage({request,rows:rows.map(row=>run(SQL,row))});
 }catch(_err){self.postMessage({request,error:true})}
};
