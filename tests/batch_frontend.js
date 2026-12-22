// Run: node tests/batch_frontend.js
// Batch translation, with the real functions pulled out of index.html (no copies) and the translation call faked:
// which paragraphs a scope takes, the first call alone, then at most BATCH_PARALLEL at once, started in book order, one retry then a mark,
// stopping, and a paragraph moved or written meanwhile; the model picked on the confirmation strip. Synthetic text only.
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
let P=null, winStart=0, GLOSS_FILTER=null, MERGE_MODE=false; const WIN=10; const window={};
${line('let MERGE_SEL=')}
${line('const selActive=')}
${line('const handEdited=')}
${line('const BATCH_PARALLEL=')}
${line('let BATCH=')}
${line('const BATCH_ERR=')}
const LOG={models:[], fetches:[], calls:[], groups:[], prevs:[], groupBad:{}, group:false, starts:[], active:0, maxActive:0, fail:{}, delay:5, warned:[]};
function typeOf(i){ return /^!\\[/.test(P.segments[i])?{type:'image'}:/^\\|/.test(P.segments[i])?{type:'table'}:/^# /.test(P.segments[i])?{type:'heading',level:1}:{type:'para'}; }
function computeSections(segs){ const starts=segs.map((s,i)=>/^# /.test(s)?i:-1).filter(i=>i>=0), n=segs.length;
  const secs=starts.map((st,k)=>({start:st,end:k+1<starts.length?starts[k+1]:n})); const secOf=new Int32Array(n);
  secs.forEach((s,k)=>{ for(let i=s.start;i<s.end;i++) secOf[i]=k; }); return {secs,secOf}; }
function findModelInfo(m){ return /^gone::/.test(m)?null:{effort:true,effort_min:'low'}; }   // gone: a model no longer in the catalog
const MODEL_CATALOG=[{provider:'anthropic',label:'Claude',has_key:true,models:[{id:'m',label:'Opus T'},{id:'m2',label:'Sonnet T'},{id:'old',label:'Old T',legacy:true}]},
                     {provider:'openai',label:'ChatGPT',has_key:true,models:[{id:'g',label:'GPT T'}]}];
const esc=s=>String(s), modelOptionLabel=m=>m.legacy?m.label+' (eski)':m.label, defaultModel=()=>'anthropic::m';
const EST={'anthropic::m':0.01,'anthropic::m2':0.004,'openai::g':0.002};
async function fetch(url,opts){
  LOG.fetches.push(url+(opts?' '+opts.body:''));
  const est=/estimate[?]model=(.*)$/.exec(url);
  if(est){ const m=decodeURIComponent(est[1]); if(LOG.slow&&LOG.slow[m]) await new Promise(r=>setTimeout(r,LOG.slow[m])); return {ok:true,json:async()=>({cost:EST[m],ms:1000})}; }
  if(url==='/night/start') return {ok:true,json:async()=>({status:'running',wave:1,done:0,total:1,cost:0})};
  throw new Error('unexpected fetch '+url);
}
function nightPoll(){}
async function fetchTranslation(i,model,effort){
  LOG.models.push(model);
  const t=P.segments[i]; LOG.calls.push(t); LOG.active++; LOG.starts.push(LOG.active); LOG.maxActive=Math.max(LOG.maxActive,LOG.active);
  await new Promise(r=>setTimeout(r,LOG.delay));
  LOG.active--;
  if(LOG.hook) LOG.hook(t);
  const f=LOG.fail[t]; if(f&&f.n-->0) throw new Error(f.msg);
  return {final:'TR '+t, cost:0.01, tokens:{}};
}
async function fetchGroup(idx,model,effort){
  LOG.models.push(model);
  const ts=idx.map(i=>P.segments[i]); LOG.calls.push('G:'+ts.join('|')); LOG.groups.push(idx.slice());
  LOG.prevs.push(prevPairs(idx[0]).filter(x=>x.tgt).map(x=>x.tgt));
  LOG.active++; LOG.starts.push(LOG.active); LOG.maxActive=Math.max(LOG.maxActive,LOG.active);
  await new Promise(r=>setTimeout(r,LOG.delay)); LOG.active--;
  if(LOG.groupDown) throw new Error('overloaded');
  return {cost:0.004*ts.length, tokens:{}, results:ts.map(t=>LOG.groupBad[t]?{error:LOG.groupBad[t],cost:0.004}:{final:'TRG '+t,cost:0.004,warnings:[]})};
}
function stripMarker(s){ return s.replace(/^#+ /,''); }
function neighborText(i,dir){ const j=i+dir; return j<0||j>=P.segments.length?'':P.segments[j]; }
function memoryPairs(i){ return []; }
function showTranslation(){} function updateProgress(){} function renderRail(){} function queueSave(){} function updateRail(){} function renderWindow(){}
function updateSegWarn(i){ LOG.warned.push(i); } function closeBatchBar(){} function railGoto(){}
const EL={};
const $=id=>id.startsWith('seg-')?null:(EL[id]=EL[id]||{classList:{toggle(){},add(){},remove(){}},innerHTML:'',setAttribute(){},set disabled(v){},set textContent(v){},contains(){return false}});
${['needsTranslation', 'batchModelSelect', 'redoChoices', 'askNight', 'batchTargets', 'batchEffort', 'batchIndex', 'batchMs', 'fmtDuration', 'applyTranslation', 'groupable', 'batchJobs', 'batchGroup', 'batchOne', 'batchLabel', 'updateBatchUI', 'trPoss', 'batchLanes', 'prevPairs', 'clearForRedo'].map(fn).join('\n')}
${line('let NIGHT_PICK=')}
${line('const NIGHT_POLL=')}
${line('let BATCH_MODEL=')}
${line('const nightModel=')}
${line('const nightActive=')}
${['nightWaves', 'nightLabel'].map(fn).join('\n')}
const realGroupable=groupable; groupable=i=>LOG.group?realGroupable(i):false;   // off for the one-by-one tests
${line('const GROUP_MAX=')}
${line('const GROUP_TYPES=')}
${line('const jobSizes=')}
${line('const batchStep=')}
${block('window.startBatch=')}
${block('window.stopBatch=')}
${block('window.askBatch=')}
${block('window.pickBatchModel=')}
function askBatch(...a){ return window.askBatch(...a); }
${block('window.startNight=')}
return {LOG, setSel:a=>{MERGE_SEL=a}, getSel:()=>MERGE_SEL, trPoss, setP:p=>{P=p}, getP:()=>P, setWin:v=>{winStart=v}, batch:()=>BATCH, err:()=>BATCH_ERR,
  batchTargets, batchJobs, batchLanes, jobSizes, prevPairs, nightWaves, nightLabel, setNight:n=>{NIGHT=n}, nightActive, batchEffort, batchMs, fmtDuration, startBatch:window.startBatch, stopBatch:window.stopBatch,
  askBatch:window.askBatch, pickBatchModel:window.pickBatchModel, startNight:window.startNight, bar:()=>$('tr-confirm').innerHTML,
  setNightPick:v=>{NIGHT_PICK=v}, setNIGHT:n=>{NIGHT=n}};`;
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
  check('duration: one section of 16 in 2 groups, 1 s a paragraph -> one after another, 16 s',
        api.batchMs([[8, 8]], 1000) === 16000 && api.batchMs([], 1000) === 0);
  check('duration: the first call alone, then the sections 3 at a time, each in order',
        api.batchMs([[8, 8], [8, 2], [4], [8]], 1000) === 20000, api.batchMs([[8, 8], [8, 2], [4], [8]], 1000));
  check('duration: rough', api.fmtDuration(40000) === '1 dakikadan az' && api.fmtDuration(250000) === '~4 dk'
        && api.fmtDuration(80 * 60000) === '~1 sa 20 dk' && api.fmtDuration(120 * 60000) === '~2 sa',
        [api.fmtDuration(40000), api.fmtDuration(250000), api.fmtDuration(80 * 60000), api.fmtDuration(120 * 60000)]);

  // a run: sections in parallel (at most BATCH_PARALLEL), a section's calls in order, retry, mark
  P = project(40); api.setP(P); api.setWin(0);
  api.LOG.fail['Paragraph number 4.'] = { n: 1, msg: 'overloaded' };      // fails once: the retry saves it
  api.LOG.fail['Paragraph number 7.'] = { n: 2, msg: 'overloaded' };      // fails twice: marked, skipped
  await api.startBatch('rest');
  const b = api.batch();
  check('run: never more than BATCH_PARALLEL calls at once', api.LOG.maxActive === 3, api.LOG.maxActive);
  check('run: the first call runs alone (it writes the cache the others read), then BATCH_PARALLEL at once',
        api.LOG.starts.slice(0, 4).join() === '1,1,2,3', api.LOG.starts);
  const order = sec => api.LOG.calls.filter(t => { const n = +((t.match(/\d+/) || [])[0]); return /^#/.test(t) ? n === sec + 1 : Math.floor(n / 10) === sec; });
  check('run: a section\'s calls one after another, in book order', [0, 1, 2, 3].every(k => {
          const c = order(k).filter((t, x, a) => a.indexOf(t) === x); return c[0] === '# Chapter ' + (k + 1) && c.length === 10
            && c.slice(1).every((t, x) => t === 'Paragraph number ' + (k * 10 + x + 1) + '.'); }), api.LOG.calls);
  check('run: the 4th section waits for a free lane', api.LOG.calls.indexOf('# Chapter 4') > api.LOG.calls.indexOf('Paragraph number 9.')
        || api.LOG.calls.indexOf('# Chapter 4') > api.LOG.calls.indexOf('Paragraph number 19.'), api.LOG.calls);
  check('run: a failure is tried once more and lands', P.finals[4] === 'TR Paragraph number 4.');
  check('run: a second failure is marked and skipped', P.finals[7] === null && api.err()[7] === 'overloaded' && b.failed.join() === '7', b.failed);
  check('run: every other paragraph is a draft, not approved', P.finals.filter(f => f && f.startsWith('TR ')).length === 39
        && P.drafts[1] === 'TR Paragraph number 1.' && !P.approved.some(Boolean));
  check('run: counts, and the cost of the calls that answered', !b.running && b.done === 40 && b.total === 40 && Math.abs(b.cost - 0.39) < 1e-9, b);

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

  // groups: runs of short paragraphs next to each other, up to 8, in one call; long ones and gaps break a run
  P = project(30); api.setWin(0);
  P.segments[13] = 'A long paragraph ' + 'word '.repeat(45);
  P.finals[22] = 'Elle.';
  api.setP(P); api.LOG.group = true; api.LOG.calls.length = 0; api.LOG.groups.length = 0; api.LOG.starts.length = 0;
  const jobs = api.batchJobs(api.batchTargets('rest'), 'x', 'p_t');
  // each job as first-last (a group's members are consecutive, checked apart)
  const span = j => j.items ? j.items[0].i + '-' + j.items[j.items.length - 1].i : String(j.i);
  check('groups: every paragraph, up to 8, any length; a section and a translated one break a group',
        jobs.map(span).join(' ') === '0-7 8-9 10-17 18-19 20-21 23-29'
        && jobs.every(j => !j.items || j.items.every((x, k) => x.i === j.items[0].i + k)), jobs.map(span));
  api.LOG.groupBad['Paragraph number 3.'] = 'uzunluk oranı';
  api.LOG.fail = {};
  await api.startBatch('rest');
  check('groups: what checks out lands as a draft', P.finals[1] === 'TRG Paragraph number 1.' && P.drafts[2] === 'TRG Paragraph number 2.' && !P.approved[1]);
  check('groups: a paragraph that fails the check is translated on its own', P.finals[3] === 'TR Paragraph number 3.'
        && api.LOG.calls.includes('Paragraph number 3.'), api.LOG.calls);
  check('groups: the long paragraph in its group, every paragraph counted once', P.finals[13].startsWith('TRG A long')
        && api.batch().done === 29 && api.batch().total === 29 && P.finals.every(f => f !== null), api.batch());
  check('groups: 6 calls for 29 paragraphs (+1 redo), the first alone', api.LOG.calls.length === 7 && api.LOG.starts[0] === 1 && api.LOG.starts[1] === 1, api.LOG.calls.length);
  const g2 = api.LOG.groups.findIndex(g => g[0] === 8), g4 = api.LOG.groups.findIndex(g => g[0] === 23);
  check('groups: a group sees the 2 paragraphs before it with their translation (the group before landed first)',
        api.LOG.prevs[g2].join('|') === 'TRG Paragraph number 6.|TRG Paragraph number 7.'
        && api.LOG.prevs[g4].join('|') === 'TRG Paragraph number 21.|Elle.' && api.LOG.prevs[0].length === 0, [api.LOG.prevs[g2], api.LOG.prevs[g4]]);
  check('prev: not across a heading, an image skipped, a draft or an approved text',
        api.prevPairs(10).length === 0 && api.prevPairs(23).map(x => x.i).join() === '21,22' && api.prevPairs(23)[1].tgt === 'Elle.');
  check('groups: each paragraph\'s share as its cost', P.segCost[1] === 0.004);
  P = project(6); api.setP(P); api.setWin(0); api.LOG.groupDown = true; api.LOG.calls.length = 0;
  await api.startBatch('page');
  api.LOG.groupDown = false; api.LOG.group = false;
  check('groups: the whole call failing sends every paragraph on its own', P.finals.every(f => f && f.startsWith('TR ')) && api.LOG.calls.length === 7, api.LOG.calls);

  // night waves: each section's next group in the same wave; a job carries its context and the paragraphs before it
  P = project(60); for (let k = 0; k < 60; k++) if (k % 10 === 0 && k % 30 !== 0) P.segments[k] = 'Paragraph number ' + k + '.';
  api.setP(P); api.setWin(0); api.LOG.group = true;
  const w2 = api.nightWaves(api.batchTargets('rest'), 'anthropic::m', 'p_t');
  const firstOf = w => w.map(j => j.items[0].i);
  check('night: two sections of 30 -> 4 waves, each with the two sections\' next group',
        w2.length === 4 && w2.every(w => w.length === 2) && firstOf(w2[1]).join() === '8,38' && firstOf(w2[3]).join() === '24,54', w2.map(firstOf));
  check('night: a job carries its context and the 2 paragraphs before it (their translation comes on the server)',
        w2[0][0].after === P.segments[8] && w2[1][0].before === P.segments[7]
        && w2[1][0].prev.map(x => x.i).join() === '6,7' && w2[1][0].prev[0].tgt === '' && w2[0][0].prev.length === 0, w2[1][0].prev);
  api.LOG.group = false;
  check('night: the progress label', api.nightLabel({status: 'running', wave: 3, done: 420, total: 1148, cost: 2.1})
        === 'GECE ÇEVİRİSİ · dalga 3 · 420 / 1.148 ¶ · $2.10', api.nightLabel({status: 'running', wave: 3, done: 420, total: 1148, cost: 2.1}));
  api.setNight({pid: 'p_t', status: 'running'});
  check('night: a running night blocks a second batch', api.nightActive());
  api.setNight(null);

  check('night: before the first answers, no 0 / n', api.nightLabel({status: 'running', wave: 1, done: 0, total: 52, cost: 0})
        === 'GECE ÇEVİRİSİ · ilk sonuçlar bekleniyor (genelde 2–6 dk)');

  // re-translation: which paragraphs a mode takes
  P = project(12); api.setP(P); api.setWin(0);
  P.finals[1] = 'Taslak.'; P.drafts[1] = 'Taslak.';
  P.finals[2] = 'Onaylı.'; P.drafts[2] = 'Onaylı.'; P.approved[2] = true;
  P.finals[3] = 'Elle düzeltildi.'; P.drafts[3] = 'Model taslağı.';
  P.segments[4] = '![Bir görsel](fig.png)';
  check('modes: new = untranslated, drafts adds the unapproved, all adds the approved; never an image',
        api.batchTargets('page').join() === '0,5,6,7,8,9' && api.batchTargets('page', 'drafts').join() === '0,1,3,5,6,7,8,9'
        && api.batchTargets('page', 'all').join() === '0,1,2,3,5,6,7,8,9', [api.batchTargets('page', 'drafts'), api.batchTargets('page', 'all')]);
  const poss = [12, 3, 50, 4, 1, 6, 100, 9, 40, 10, 2, 1000, 1148];
  check('counts with their suffix', poss.map(api.trPoss).join(' ')
        === "12'si 3'ü 50'si 4'ü 1'i 6'sı 100'ü 9'u 40'ı 10'u 2'si 1.000'i 1.148'i", poss.map(api.trPoss).join(' '));
  api.LOG.calls.length = 0; api.LOG.fail = {};
  await api.startBatch('page', 'all');
  check('re-translate all: the approved and the hand-corrected are overwritten, as drafts',
        P.finals[2] === 'TR Paragraph number 2.' && !P.approved[2] && P.finals[3] === 'TR Paragraph number 3.' && P.drafts[3] === P.finals[3]
        && api.LOG.calls.length === 9, P.finals);
  // stopped: only the paragraphs whose call started lost their old text
  P = project(30); P.finals = P.segments.map(t => 'Eski ' + t); P.drafts = P.finals.slice(); api.setP(P); api.setWin(0);
  api.LOG.calls.length = 0; api.LOG.delay = 20;
  const redoRun = api.startBatch('rest', 'drafts');
  await new Promise(r => setTimeout(r, 30));
  api.stopBatch(); await redoRun; api.LOG.delay = 5;
  check('re-translate stopped: the rest keep their old text', P.finals.filter(f => f && f.startsWith('TR ')).length === 4
        && P.finals.filter(f => f && f.startsWith('Eski ')).length === 26, P.finals.filter(f => f && f.startsWith('Eski ')).length);

  // a selection translated together: runs next to each other, any length, up to 12 or ~3.000 output tokens
  api.LOG.group = true;
  P = project(40); for (let k = 0; k < 40; k++) if (k % 10 === 0) P.segments[k] = 'Paragraph number ' + k + '.';
  P.segments[24] = 'A long paragraph ' + 'word '.repeat(600);                // ~1.500 output tokens alone
  P.segments[25] = 'A long paragraph ' + 'word '.repeat(600);
  P.segments[26] = 'Another ' + 'word '.repeat(200);
  P.segments[31] = '![Bir görsel](fig.png)';
  P.segments[33] = '| a | b |';
  api.setP(P);
  api.setSel([35].concat(Array.from({length: 14}, (_, k) => k + 1), [20, 24, 25, 26, 33, 34]));   // 35 first: book order is the job's
  const tj = api.batchJobs(api.batchTargets('sel'), 'x', 'p_t', true);
  check('together: book order, at most 12, a gap, the token cap and a table break a run',
        tj.map(span).join(' ') === '1-12 13-14 20 24 25-26 33 34-35', tj.map(span));
  P = project(6); P.finals[2] = 'Onaylı.'; P.approved[2] = true; api.setP(P); api.setSel([1, 2, 3]);
  api.LOG.calls.length = 0; api.LOG.groups.length = 0; api.LOG.groupBad = {};
  await api.startBatch('sel', 'all');
  check('together: one call, the approved one overwritten, the selection let go',
        api.LOG.calls.length === 1 && P.finals[2] === 'TRG Paragraph number 2.' && api.getSel().length === 0, api.LOG.calls);
  P = project(6); P.finals[2] = 'Onaylı.'; P.approved[2] = true; api.setP(P); api.setSel([1, 2, 3]);
  api.LOG.calls.length = 0;
  await api.startBatch('sel', 'new');
  check('together, skip: the translated one is left, the two others go alone (not next to each other)',
        P.finals[2] === 'Onaylı.' && api.LOG.calls.join('|') === 'Paragraph number 1.|Paragraph number 3.', api.LOG.calls);

  // the model on the confirmation strip: the project's to start with, one for the whole run, the estimate follows it
  P = project(12); P.model = 'anthropic::m'; api.setP(P); api.setSel([]); api.setWin(0); api.LOG.group = true;
  api.LOG.fetches.length = 0; api.LOG.models.length = 0;
  await api.askBatch('page');
  const sel = h => (/<select class="tr-model"[\s\S]*?<\/select>/.exec(h) || [''])[0];
  const picked = h => (/<option value="([^"]+)" selected/.exec(sel(h)) || [])[1];
  let bar = api.bar();
  check('strip: the project\'s model picked, its estimate (10 paragraphs x $0.01)',
        picked(bar) === 'anthropic::m' && /tahmini \$0\.10/.test(bar) && api.LOG.fetches[0].includes('model=anthropic%3A%3Am'), bar);
  check('strip: paragraphs, model, estimate, duration in that order',
        /^<span>10 paragraf · <select[\s\S]*<\/select> · tahmini \$0\.10 · 1 dakikadan az<\/span>/.test(bar), bar);
  check('strip: current models of every provider, a legacy one only when it is the project\'s',
        sel(bar).includes('openai::g') && sel(bar).includes('anthropic::m2') && !sel(bar).includes('anthropic::old'), sel(bar));
  await api.pickBatchModel('openai::g');
  bar = api.bar();
  check('strip: another model -> its estimate', picked(bar) === 'openai::g' && /tahmini \$0\.02/.test(bar), bar);
  P.segEffort = {}; await api.startBatch('page');
  check('run: every call with the picked model', api.LOG.models.length > 0 && api.LOG.models.every(m => m === 'openai::g'), api.LOG.models);
  check('run: the project\'s own model is left as it was', P.model === 'anthropic::m');
  P = project(12); P.model = 'anthropic::m'; api.setP(P);
  await api.askBatch('section');
  check('a new strip starts from the project\'s model again', picked(api.bar()) === 'anthropic::m', api.bar());
  P = project(12); P.model = 'anthropic::old'; api.setP(P);
  await api.askBatch('page');
  check('a legacy project model is shown and picked', picked(api.bar()) === 'anthropic::old', sel(api.bar()));
  // a slow estimate for a model given up on does not draw over the newer one
  P = project(12); P.model = 'anthropic::m'; api.setP(P);
  await api.askBatch('page');
  api.LOG.slow = { 'anthropic::m2': 40 };
  const slow = api.pickBatchModel('anthropic::m2'); await api.pickBatchModel('openai::g'); await slow;
  check('strip: the last pick wins over a slower estimate', picked(api.bar()) === 'openai::g', sel(api.bar()));
  api.LOG.slow = null;
  // night mode: Anthropic models only, the picked one sent
  api.setNightPick(true); api.LOG.fetches.length = 0;
  await api.askBatch('section');
  bar = api.bar();
  check('night strip: Anthropic models only', /gece modu/.test(bar) && sel(bar).includes('anthropic::m2') && !sel(bar).includes('openai::g'), bar);
  await api.pickBatchModel('anthropic::m2');
  check('night strip: half the picked model\'s estimate (10 x $0.004 / 2)', /gece modu · tahmini \$0\.02/.test(api.bar()), api.bar());
  await api.startNight('section');
  const start = api.LOG.fetches.find(f => f.startsWith('/night/start'));
  check('night: the picked model is sent', start && JSON.parse(start.slice('/night/start '.length)).model === 'anthropic::m2', start);
  api.setNIGHT(null); api.setNightPick(false);

  console.log(failed ? 'FAILED ' + failed : 'ALL PASS');
  process.exit(failed ? 1 : 0);
})();
