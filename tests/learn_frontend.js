// Run: node tests/learn_frontend.js
// Learning from corrections, with the real functions pulled out of index.html (no copies): the word-level difference
// between the model's draft and the approved text, and the suggestion a change repeated in several paragraphs makes.
// Synthetic text only.
const fs = require('fs'), path = require('path');
const src = fs.readFileSync(path.join(__dirname, '..', 'index.html'), 'utf8');

function fn(name) {               // a top-level "function name(...){...}" by brace matching
  const at = src.indexOf('function ' + name + '(');
  if (at < 0) throw new Error('missing function ' + name);
  let i = src.indexOf('{', src.indexOf(')', at)), depth = 0;
  for (; i < src.length; i++) {
    if (src[i] === '{') depth++;
    else if (src[i] === '}' && --depth === 0) return src.slice(at, i + 1);
  }
  throw new Error('unbalanced ' + name);
}
const line = p => src.split('\n').find(l => l.startsWith(p));
eval([line('const SUG_MIN='), line('const EN_STOP='), fn('trLower'), fn('wordTokens'), fn('diffRuns'), fn('correctionSuggestions')].join('\n')
  + '\nObject.assign(global,{trLower,wordTokens,diffRuns,correctionSuggestions});');

let failed = 0;
function check(name, cond, extra) {
  console.log((cond ? 'PASS ' : 'FAIL ') + name + (cond ? '' : '  ' + JSON.stringify(extra)));
  if (!cond) failed++;
}

const runs = diffRuns(wordTokens('Bu pratik her gün tekrar edilir.'), wordTokens('Bu alışkanlık her gün tekrar edilir.'));
check('diff: one word replaced is one run', JSON.stringify(runs) === JSON.stringify([[['pratik'], ['alışkanlık']]]), runs);
check('tokens: an apostrophe suffix stays with its word', JSON.stringify(wordTokens("İstanbul’da kaldı.")) === JSON.stringify(['İstanbul’da', 'kaldı', '.']));

const P = {
  segments: ['The daily practice of walking.', 'Her practice began at dawn.', 'A quiet practice, the walker said.', 'Nothing here.'],
  drafts:   ['Günlük yürüme pratik.', 'Onun pratik sabah başladı.', 'Sessiz bir pratik, dedi yürüyüşçü.', 'Burada bir şey yok.'],
  finals:   ['Günlük yürüme alışkanlık.', 'Onun alışkanlık sabah başladı.', 'Sessiz bir alışkanlık, dedi yürüyüşçü.', 'Burada hiçbir şey yok.'],
  approved: [true, true, true, true], rules: '', ignoredSugs: [],
};
let s = correctionSuggestions(P);
check('suggestion: a change made in three approved paragraphs, with the English word they share',
      s.length === 1 && s[0].from === 'pratik' && s[0].to === 'alışkanlık' && s[0].segs.length === 3 && s[0].en === 'practice', s);
check('suggestion: a change made once is none', !s.some(x => x.from === 'bir'));
P.approved[2] = false; P.approved[1] = false;
check('suggestion: only approved paragraphs count (one left: none)', correctionSuggestions(P).length === 0);
P.approved[1] = true; P.approved[2] = true;
P.rules = '«pratik» yerine «alışkanlık» kullan (practice).';
check('suggestion: gone once the rule is in the rules', correctionSuggestions(P).length === 0);
P.rules = ''; P.ignoredSugs = ['pratik → alışkanlık'];
check('suggestion: gone once ignored', correctionSuggestions(P).length === 0);
P.ignoredSugs = []; P.drafts = [null, null, null, null];
check('suggestion: paragraphs written by hand (no draft) teach nothing', correctionSuggestions(P).length === 0);

// the free quality measure: approved as drafted, and how much was changed (characters), per chapter
global.segType = s => /^# /.test(s) ? {type: 'heading', level: 1} : {type: 'para'};
eval([fn('charDist'), fn('qualityMetrics')].join('\n') + '\nObject.assign(global,{charDist,qualityMetrics});');
check('edit distance: one letter changed is 1, nothing changed 0', charDist('kitap', 'katap') === 1 && charDist('aynı', 'aynı') === 0);
const Q = {
  segments: ['# One', 'a', 'b', '# Two', 'c', 'd'],
  drafts:   [null, 'Bir cümle.', 'İki cümle.', null, 'Üç cümle.', 'Dört.'],
  finals:   ['# Bir', 'Bir cümle.', 'İki cümleler.', '# İki', 'Üç cümle.', 'Dört.'],
  approved: [true, true, true, true, true, false],
};
const m = qualityMetrics(Q);
check('metrics: approved paragraphs with a draft count; headings and unapproved ones do not', m.total.n === 3, m.total);
check('metrics: the share approved as drafted', Math.abs(m.total.unedited_rate - 2 / 3) < 1e-9, m.total);
check('metrics: per chapter, by level-1 heading', m.chapters.map(c => c.title + ':' + c.n).join() === 'One:2,Two:1', m.chapters);
check('metrics: the average edit is distance over length', Math.abs(m.chapters[0].edit_avg - (0 + 3 / 13) / 2) < 1e-9, m.chapters[0]);

console.log(failed ? 'FAILED ' + failed : 'ALL PASS');
process.exit(failed ? 1 : 0);
