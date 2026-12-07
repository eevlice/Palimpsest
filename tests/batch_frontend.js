// Run: node tests/batch_frontend.js
// Batch translation, with the real functions pulled out of index.html (no copies) and the translation call faked:
// which paragraphs a scope takes, the first call alone, then at most BATCH_PARALLEL at once, started in book order, one retry then a mark,
// stopping, and a paragraph moved or written meanwhile. Synthetic text only.
const fs = require('fs'), path = require('path');
const src = fs.readFileSync(path.join(__dirname, '..', 'index.html'), 'utf8');
function fn(name) {
  const at = src.indexOf('function ' + name + '(');
  if (at < 0) throw new Error('missing function ' + name);
  let i = src.indexOf('{', src.indexOf(')', at)), depth = 0;
  for (; i < src.length; i++) {
    if (src[i] === '{') depth++;
    else if (src[i] === '}' && --depth === 0) return (src.slice(at - 6, at) === 'async ' ? 'async ' : '') + src.slice(at, i + 1);
  }
  throw new Error('unbalanced ' + name);
}
function block(prefix) {
  const at = src.indexOf(prefix);
  if (at < 0) throw new Error('missing ' + prefix);
  let i = src.indexOf('{', at), depth = 0;
  for (; i < src.length; i++) {
    if (src[i] === '{') depth++;
    else if (src[i] === '}' && --depth === 0) return src.slice(at, i + 1) + ';';
  }
  throw new Error('unbalanced ' + prefix);
}
const line = p => src.split('\n').find(l => l.startsWith(p));

let failed = 0;
function check(name, cond, extra) {
  console.log((cond ? 'PASS ' : 'FAIL ') + name + (cond ? '' : '  ' + JSON.stringify(extra)));
  if (!cond) failed++;
}

const code = `
let P=null, winStart=0, GLOSS_FILTER=null; const WIN=10; const window={};
${line('const BATCH_PARALLEL=')}
${line('let BATCH=')}
${line('const BATCH_ERR=')}
const LOG={calls:[], starts:[], active:0, maxActive:0, fail:{}, delay:5, warned:[]};
function typeOf(i){ return /^!\\[/.test(P.segments[i])?{type:'image'}:/^# /.test(P.segments[i])?{type:'heading',level:1}:{type:'para'}; }
function computeSections(segs){ const starts=segs.map((s,i)=>/^# /.test(s)?i:-1).filter(i=>i>=0), n=segs.length;
  const secs=starts.map((st,k)=>({start:st,end:k+1<starts.length?starts[k+1]:n})); const secOf=new Int32Array(n);
  secs.forEach((s,k)=>{ for(let i=s.start;i<s.end;i++) secOf[i]=k; }); return {secs,secOf}; }
function findModelInfo(m){ return {effort:true,effort_min:'low'}; }
async function fetchTranslation(i,model,effort){
  const t=P.segments[i]; LOG.calls.push(t); LOG.active++; LOG.starts.push(LOG.active); LOG.maxActive=Math.max(LOG.maxActive,LOG.active);
  await new Promise(r=>setTimeout(r,LOG.delay));
  LOG.active--;
  if(LOG.hook) LOG.hook(t);
  const f=LOG.fail[t]; if(f&&f.n-->0) throw new Error(f.msg);
  return {final:'TR '+t, cost:0.01, tokens:{}};
}
function showTranslation(){} function updateProgress(){} function renderRail(){} function queueSave(){}
function updateSegWarn(i){ LOG.warned.push(i); } function closeBatchBar(){} function railGoto(){}
const $=id=>({classList:{toggle(){},add(){},remove(){}},innerHTML:'',set disabled(v){}});
${['needsTranslation', 'batchTargets', 'batchEffort', 'batchIndex', 'batchMs', 'fmtDuration', 'applyTranslation', 'batchOne', 'batchLabel', 'updateBatchUI'].map(fn).join('\n')}
${block('window.startBatch=')}
${block('window.stopBatch=')}
return {LOG, setP:p=>{P=p}, getP:()=>P, setWin:v=>{winStart=v}, batch:()=>BATCH, err:()=>BATCH_ERR,
  batchTargets, batchEffort, batchMs, fmtDuration, startBatch:window.startBatch, stopBatch:window.stopBatch};`;
const api = new Function(code)();

function project(n) {
  const segs = [];
  for (let k = 0; k < n; k++) segs.push(k % 10 === 0 ? '# Chapter ' + (k / 10 + 1) : 'Paragraph number ' + k + '.');
  return { id: 'p_t', model: 'anthropic::m', segments: segs, finals: segs.map(() => null), drafts: segs.map(() => null),
           approved: segs.map(() => false), cost: 0, segEffort: {} };
}

(async () => {
  let P = project(30);
  P.finals[3] = 'Elle yazıldı.'; P.finals[4] = '';            // translated, and being written by hand
  P.segments[5] = '![Bir görsel](fig.png)';
  api.setP(P); api.setWin(10);
  check('page: the untranslated paragraphs of the window, headings included',
        api.batchTargets('page').join() === '10,11,12,13,14,15,16,17,18,19');
  api.setWin(2);
  check('page: translated, hand-written and image paragraphs are left out', api.batchTargets('page').join() === '2,6,7,8,9,10,11', api.batchTargets('page'));
  check('section: the section the window starts in', api.batchTargets('section').join() === '0,1,2,6,7,8,9');
  check('rest: every untranslated paragraph of the book', api.batchTargets('rest').length === 27);
  check('effort: the paragraph\'s own, else the lowest the model allows', api.batchEffort(1, 'x') === 'low'
        && (P.segEffort[1] = 'high', api.batchEffort(1, 'x') === 'high'));
  check('duration: 10 paragraphs, 3 at once, 10 s a call -> the first alone + 3 waves = 40 s',
        api.batchMs(10, 10000) === 40000 && api.batchMs(1, 10000) === 10000 && api.batchMs(0, 10000) === 0);
  check('duration: rough', api.fmtDuration(40000) === '1 dakikadan az' && api.fmtDuration(250000) === '~4 dk'
        && api.fmtDuration(80 * 60000) === '~1 sa 20 dk' && api.fmtDuration(120 * 60000) === '~2 sa',
        [api.fmtDuration(40000), api.fmtDuration(250000), api.fmtDuration(80 * 60000), api.fmtDuration(120 * 60000)]);

  // a run: parallel limit, order, retry, mark
  P = project(12); api.setP(P); api.setWin(0);
  api.LOG.fail['Paragraph number 4.'] = { n: 1, msg: 'overloaded' };      // fails once: the retry saves it
  api.LOG.fail['Paragraph number 7.'] = { n: 2, msg: 'overloaded' };      // fails twice: marked, skipped
  await api.startBatch('page');
  const b = api.batch();
  check('run: never more than BATCH_PARALLEL calls at once', api.LOG.maxActive === 3, api.LOG.maxActive);
  check('run: the first call runs alone (it writes the cache the others read), then BATCH_PARALLEL at once',
        api.LOG.starts.slice(0, 4).join() === '1,1,2,3', api.LOG.starts);
  check('run: started in book order', api.LOG.calls.slice(0, 3).join('|') === '# Chapter 1|Paragraph number 1.|Paragraph number 2.', api.LOG.calls);
  check('run: a failure is tried once more and lands', P.finals[4] === 'TR Paragraph number 4.');
  check('run: a second failure is marked and skipped', P.finals[7] === null && api.err()[7] === 'overloaded' && b.failed.join() === '7', b.failed);
  check('run: every other paragraph is a draft, not approved', P.finals.filter(f => f && f.startsWith('TR ')).length === 9
        && P.drafts[1] === 'TR Paragraph number 1.' && !P.approved.some(Boolean));
  check('run: counts, and the cost of the calls that answered', !b.running && b.done === 10 && b.total === 10 && Math.abs(b.cost - 0.09) < 1e-9, b);

  // stop: the calls under way finish, no new one starts
  P = project(30); api.setP(P); api.setWin(0); api.LOG.calls.length = 0; api.LOG.delay = 20;
  const run = api.startBatch('rest');
  await new Promise(r => setTimeout(r, 30));                                // the first call is done, 3 are under way
  api.stopBatch();
  await run;
  check('stop: the calls under way finish, no new one starts', api.LOG.calls.length === 4 && P.finals.filter(Boolean).length === 4, api.LOG.calls.length);

  // a paragraph merged away or written by hand while its call runs: the answer does not land on the wrong one
  P = project(4); api.setP(P); api.setWin(0); api.LOG.delay = 5;
  // while paragraph 1 is being translated the heading before it is merged away (indices shift by one); while
  // paragraph 2 is, the translator writes it by hand
  api.LOG.hook = t => { if (t === 'Paragraph number 1.') { P.segments.splice(0, 1); P.finals.splice(0, 1); P.drafts.splice(0, 1); P.approved.splice(0, 1); }
                        if (t === 'Paragraph number 2.') P.finals[P.segments.indexOf(t)] = 'Elle.'; };
  await api.startBatch('page');
  api.LOG.hook = null;
  check('moved: the translation follows its paragraph to its new index; the merged-away one lands nowhere',
        P.finals[0] === 'TR Paragraph number 1.' && P.finals[2] === 'TR Paragraph number 3.' && !P.finals.includes('TR # Chapter 1'), P.finals);
  check('written meanwhile: the hand-written text is kept', P.finals[1] === 'Elle.', P.finals);

  console.log(failed ? 'FAILED ' + failed : 'ALL PASS');
  process.exit(failed ? 1 : 0);
})();
