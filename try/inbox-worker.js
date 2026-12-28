'use strict';
// A compact reproduction of the first-pickup contract. No user SQL, network telemetry or model.
importScripts('engine/sql-wasm.js');
const sqlite=initSqlJs({locateFile:file=>'engine/'+file});
function replay(SQL,records) {
  const db=new SQL.Database(),result=[];
  try{
    db.run('CREATE TABLE jobs(ticket INTEGER PRIMARY KEY, patch INTEGER NOT NULL);CREATE TABLE inbox(ticket INTEGER PRIMARY KEY, patch INTEGER NOT NULL)');
    db.run('BEGIN');
    for (const record of records) {
      const {key,stages,approved,cut,slot}=record;
      if(!Number.isSafeInteger(key)||!Array.isArray(stages)||stages.length>2||stages.some(n=>![1,2].includes(n))||![0,1,2].includes(approved)||!['first','close'].includes(cut))throw Error('case');
      const claim=()=>db.run('INSERT OR IGNORE INTO inbox SELECT ticket,patch FROM jobs WHERE ticket=?',[slot]);
      if(record.policy==='overwrite')for(const [i,n] of stages.entries()){
        db.run('INSERT OR IGNORE INTO jobs VALUES (?,?)',[slot,n]);
        if(i===0&&cut==='first')claim();
      }
      if(approved)db.run('INSERT OR REPLACE INTO jobs VALUES (?,?)',[slot,approved]);
      else db.run('DELETE FROM jobs WHERE ticket=?',[slot]);
      claim();
    }
    db.run('COMMIT');
    const stored=new SQL.Database(db.export());
    try{
      const lookup=name=>new Map(stored.exec('SELECT ticket,patch FROM '+name)[0]?.values||[]);
      const show=lookup('jobs'),picked=lookup('inbox');
      for(const r of records)result.push([r.key,r.policy,show.get(r.slot)||0,picked.get(r.slot)||0]);
      return {version:stored.exec('SELECT sqlite_version()')[0].values[0][0],result};
    }finally{stored.close()}
  }finally{db.close()}
}
self.onmessage=async event=>{
  try{
    const records=event.data;
    if (!Array.isArray(records)||records.length>248)throw Error('size');
    self.postMessage(replay(await sqlite,records));
  }catch(e){self.postMessage({error:true})}
};

