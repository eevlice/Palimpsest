# Palimpsest

Local, single-user book translation tool. Flask backend + one vanilla-JS file frontend. The user writes in Turkish; reply to them in Turkish. Code, comments and commit messages are in English.

## Layout
- server.py: Flask routes (port 5001 is hardcoded), segmentation, setup pass, /translate_simple
- segtypes.py: segment type (heading/footnote/paragraph) derived from the source markdown, marker/ref stripping for the model, footnote ⟦n⟧ placeholders, footnote reorder at import. index.html's segType() mirrors it; tests/ checks both against one fixture.
- pdf_import.py: PDF → markdown in stages, all tuned numbers in THRESHOLDS; stages, roles, thresholds, known limits and how to run the karne: docs/pdf_import.md. analyse() (heavy, pickles) + render(state, decisions) (light; no decisions = byte-identical output).
- review.py: the review screen's questions after a PDF import (from what the importer already knows) and answers → decisions. Flow: /import (free) → review screen (#check in index.html; state in projects/_pending/) → /setup (paid). User decisions are noted in segMeta flags as "kullanici:...".
- marker_reader.py: Marker (marker-pdf) as the PDF layout reader, always in a process of its own (its surya model servers are ended after each run), layout cached per PDF under ~/.palimpsest/cache/marker; models in ~/.palimpsest/models, downloaded once by the launchers (`marker_reader.py --models`, ~150 MB).
- providers.py: Anthropic/OpenAI/Google calls, model catalog + prices, cost_level (1-5, log scale across ALL models)
- keys.py (Fernet-encrypted keys), prefs.py, spending.py (JSONL log): all store under ~/.palimpsest/
- index.html: entire UI (CSS + JS inline). Served from disk on every request, so UI edits need no restart.
- Python changes DO need a server restart.
- start.command / start.bat: launchers (git pull --ff-only on launch if .git exists). They run the server from the repo's .venv (made with Python 3.10+ if missing) and pip install -r requirements.txt whenever its SHA-256 differs from .venv/requirements.sha256; a new dependency only needs a line in requirements.txt.
- Releases: CHANGELOG.md (the "Yayınlanmamış" section becomes "X.Y.Z — date") + an annotated git tag vX.Y.Z, pushed. Versions: semver, MINOR for new features, PATCH for fixes. The only install path is the repo (ZIP or git clone) + start.command/start.bat; Homebrew distribution was dropped after 1.1.0.
- scripts/check_book_text.py + scripts/hooks/pre-commit: stops a commit whose files share 6 words in a row with a test book (tuning and holdout books under ~/palimpsest-spike/karne*, read only locally; warns and passes without them; a book it cannot read stops the commit). The hook runs the project's .venv Python (pypdfium2), else python3.13. Enable once per clone: `git config core.hooksPath scripts/hooks`. By hand: `python3 scripts/check_book_text.py FILE...`.
  Exceptions only by exact path in scripts/book_text_allowlist.txt, one per line with its reason (no globs); only for text that must stay verbatim (a licence).

## Data (protect it)
- Books: ~/.palimpsest/projects/*.json (legacy ./projects/ is migrated once at startup). These are the user's real work.
- Testlerde ve fixture'larda yalnızca sentetik metin; kitap metni asla. (Synthetic text only in tests and fixtures; never book text. The pre-commit check enforces it.)
- Açtığın/içe aktardığın her PDF önce hook listesinde olmalı (~/palimpsest-spike/karne/books/<ad>/ ya da karne-holdout/books/; hook bu klasörleri kendisi okur, ayrı bir liste yok). Testlerde gerçek kitaptan tek sözcük dizisi bile yok; bir hatayı yeniden üretmek için kalıbı sentetik metinle kur. (Every PDF you open or import goes into a hook folder first; the dog text in 65fbbdf got in because dog was read before it was there.)
- Holdout (~/palimpsest-spike/karne-holdout): ölçülür, asla incelenmez ya da ona göre ayarlanmaz. Holdout'ta gerileme görürsen raporla; nedenini holdout'u yoklayarak arama (yalnız sayı basan denemeler dahil). Nedeni ayar kitaplarında ya da sentetik testte ara; bulamazsan dur ve sor. h4 "kirli": içindekiler turunda bir hatanın yeri onun sayılarıyla bulundu; karne tablolarında işaretli, genelleşme kanıtı sayılmaz.
- NEVER read-modify-write real projects or call paid APIs while testing without asking. For isolated tests run a copy of the app with HOME pointed at a temp dir and a different port.
- Project JSON has no schema validation. Frontend normalizeProject() backfills missing fields, so old files must keep loading.

## Gotchas learned the hard way
- Model refs are "provider::model_id". Models without thinking_style:"adaptive" use the old budget_tokens path, which 400s on Opus 5/4.8/4.7 and is deprecated on Sonnet 4.6. Tag every new Claude model in providers.py.
- Anthropic cache is 1h TTL; cache_write prices in providers.py are 2x input to match. Keep them in sync if TTL changes.
- Segmentation splits on blank lines only. Text without them becomes one giant segment (known limitation, user decided not to change it).
- Glossary terms (P.terms, "src = tgt" lines) are matched on the SOURCE side only, word-boundary gated (short terms like "IP" must not match "skipped"). parseTerms() strips wrapping backticks/quotes the model adds.
- The translation box is a contenteditable div (plaintext-only), not a textarea, so an *italic* run shows in italics;
  wireEdit() gives it a .value that reads and writes the markdown. The translation side still uses a tag icon
  instead of word marks (the box is edited as text; marks inside it would be edited with it).
- CSS alignment: glossary rows use flex:1 1 0 for src/tgt plus a fixed-width .glist-actions zone. The add row and entry rows must share the same padding/gap or dividers drift.

## Working agreements
- Verify every UI change in a real browser (screenshot + console errors) before calling it done.
- Ask before: commit, push, restarting the user's running server, spending API money, touching real projects.
- Brief'te olmayan ekleme ya da kural değişikliği commit'ten ÖNCE sorulur; bir eşiği tutturmak için yapılan değişiklik ayrıca belirtilir.
- Commit messages explain WHY. Never commit .claude/.
- UI taste: quiet and distraction-proof. Paper/serif look, monospace uppercase labels, small line icons, no filled loud highlights, no extra buttons when position can say it. Prefer removing text over adding it.
- Do not add features, abstractions or config that were not asked for.
- Do not add Co-Authored-By trailers to commit messages.
- Backlog (agreed, not built): docs/backlog.md. Add new items there, remove them when they ship.
