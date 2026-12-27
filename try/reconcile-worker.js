'use strict';
/* Two fresh memory-only replicas of the recorded queue states. No trace or SQL goes out. */
importScripts('engine/sql-wasm.js');
const engine=initSqlJs({locateFile:file=>'engine/'+file});
const rows=db=>(db.exec('SELECT patch FROM queue ORDER BY rowid')[0]?.values||[]).map(([x])=>x);
function replay(SQL,item){
 const r={};
 if(!Number.isSafeInteger(item.n)||![1,2].includes(item.accepted)||![1,2].includes(item.first)||item.accepted===item.first)throw Error('Choose a recorded correction');
 for(const key of ['first','accepted']){
  let db=new SQL.Database();
  try{
   db.run('CREATE TABLE queue(job INTEGER UNIQUE, patch INTEGER NOT NULL); CREATE TABLE archive(job INTEGER, patch INTEGER);');
   db.run('INSERT INTO queue VALUES (?,?)',[item.n,item[key]]);
   const old=db.export();db.close();db=new SQL.Database(old);
   db.run('INSERT OR IGNORE INTO queue VALUES (?,?)',[item.n,item.accepted]);
   const count=db.getRowsModified(),before=db.export();db.close();db=new SQL.Database(before);
   const observed=rows(db);
   if(observed.length!==1)throw Error('queue must contain one row');
   const conflict=observed[0]!==item.accepted;
   if(conflict&&observed[0]===item.first){
     // This replay only models an owned pending ticket with an explicit rejection.
     db.run('BEGIN IMMEDIATE');
     db.run('INSERT INTO archive SELECT * FROM queue WHERE job=? AND patch=?',[item.n,item.first]);
     db.run('UPDATE queue SET patch=? WHERE job=? AND patch=?',[item.accepted,item.n,item.first]);
     db.run('COMMIT');
   }
   const now=db.export();db.close();db=new SQL.Database(now);
   const kept=(db.exec('SELECT patch FROM archive')[0]?.values||[]).map(([v])=>v);
   r[key]={count,atRead:observed[0],fixed:rows(db)[0],conflict,kept};
  }finally{db.close()}
 }
 return r;
}
self.onmessage=async e=>{
 try{
  if(!Array.isArray(e.data)||e.data.length>32)throw Error('Unknown cohort');
  const SQL=await engine;self.postMessage({pairs:e.data.map(r=>replay(SQL,r))});
 }catch{self.postMessage({error:true})}
};
