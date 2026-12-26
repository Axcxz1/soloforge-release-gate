'use strict';
// Only three integer selections cross this boundary. No user text is executed.
const codeHash = '1be73fb0a9871fa41c4a3d192a902592851acb27d1ee7f1e7d676ace8eaee120';
let engine;
async function ready() {
  const sourceURL = new URL('two_patches.py', self.location.href);
  const assets = new URL('pyodide/', self.location.href).href;
  const response = await fetch(sourceURL, {credentials:'omit', redirect:'error'});
  if (!response.ok) throw new Error('source');
  const content = await response.arrayBuffer();
  const fingerprint = [...new Uint8Array(await crypto.subtle.digest('SHA-256', content))]
    .map(x => x.toString(16).padStart(2,'0')).join('');
  if (fingerprint !== codeHash) throw new Error('integrity');
  self.postMessage({phase:'source'});
  importScripts(assets+'pyodide.js');
  const py = await loadPyodide({indexURL:assets, fullStdLib:false, packages:[]});
  self.postMessage({phase:'interpreter'});
  const program = new TextDecoder().decode(content);
  py.runPython("__name__ = 'reviewed_fixture'\n"+program);
  const all = JSON.parse(py.runPython('json.dumps(run_all())'));
  const call = py.globals.get('browser_check');
  if (all.total !== 162 || !Array.isArray(all.mismatches)) throw new Error('test');
  return {call, all};
}
self.onmessage = async ({data}) => {
  try {
    if (!data || ![data.size,data.length,data.flag,data.sequence].every(Number.isSafeInteger)) throw new Error('input');
    if (![-1,0,1,2,3,7].includes(data.size) || ![0,1,2,3,4,5,6,9,17].includes(data.length) || ![0,1,2].includes(data.flag)) throw new Error('input');
    const {call, all} = await (engine ??= ready());
    const one = JSON.parse(call(data.size, data.length, data.flag));
    self.postMessage({phase:'result',one,all,hash:codeHash,sequence:data.sequence});
  } catch (e) {
    const stage = ['input','source','integrity','test'].includes(e.message) ? e.message : 'runtime';
    self.postMessage({phase:'error',stage,sequence:data?.sequence});
  }
};
