# Backlog

Agreed, not built yet. Short items; add new ones here, remove them when they ship.

## Importer

- **Heading hierarchy the body does not show** (Characters: parts and the groups under them one style; only the
  contents tell them apart): left to the AI pass's heading-list call, no rule is written for it. The branch
  baslik-seviye (not committed, kept locally) holds the Sazima 25/25 and Trauma 14/14 gains; it was not taken
  because the clean holdout h7 fell from 24/24 to 20/24.
- **Heading call (Haiku), shelved**: on the tuning books it fixes Sazima and Trauma, but on the clean holdout
  criterion 2 stays at 89/119 → 89/119, no gain. First a label on its own line ("Walk N", "CHAPTER 1") must join
  its heading (the evidence is dog: called "not a heading", it fell from 24/24 to 15/24); then one holdout
  measurement. Trial scripts and numbers: ~/palimpsest-spike/ai-utu/.
- **Front matter: one unit per dedication page**: the dedication blocks of one page as one unit (today NEI's is a
  paragraph, an epigraph and a paragraph), one role, its line breaks kept.
- **Index out of the text like the contents**: found by structure (alphabetical entries, lists of page numbers),
  kept as skipped with the pending import, restorable from the review screen (today it is one untranslated
  placeholder segment).
- **Tuning set: endnotes grouped under part and chapter headings**: no tuning book has them; when one comes, it
  joins the set.
- **Tables without rules** (e.g. Characters, appendix A) are read as text today.
- **Figures as files**: export images instead of placeholders; vector diagrams too.
- **Far Calls**: a paragraph indent drawn as a leading space is not seen as a new paragraph.
- **The 2 wrongly kept line-end hyphens** (in-authenticity, pseudo-dementia): ask them as a review-screen question.
- **OCR engine for scanned PDFs**: Apple Vision first, then Tesseract, behind an engine-independent interface.
- **AI role suggestion** for doubtful blocks, shown as the first answer on the review screen.
- **Sazima praise page**: the second line of a book title ("and Depression") is read as a heading.
- **Epigraph/verse edge cases**: a prose wrap where only one line reaches the right edge keeps its hard break; prose
  mistaken for verse (Characters' cataloguing page) keeps its line breaks.

- **Marker reader, two edge cases** (tests marked xfail): a two-line statement set at body size in a font of its own is
  flagged "stil-farkli" (indent-right); in a run of chapters opening with an epigraph, one attribution in a heading
  style is not taken as the attribution.
- **Sazima: a tinted box is not detected** (its background is not a grey path), so the 💬 items inside it become list
  items instead of box text (Marker reader).
- **Marker --use_llm (Haiku) on table pages only**: chosen by the triage; with OCR off Marker gives tables no cells.

## Editor / UI

- **Review screen, "örnekleri gör":** when "Kitapta aynı görünen N yere de uygula" has a large N (Sazima: 103 block
  quotes), a link on the question card listing those places' pages with small previews of the first few. The box is
  checked by default, so nobody should change 103 places without seeing them.
- **Merge selection colour** clashes with the rail's "buradasın" red.
- **Tables**: the search highlight disappears; a line break inside a cell turns into a space.
- **Export from the project list**: the format choices the workspace has.
- **Review screen, API errors on "Onayla ve başla"** (next round, small): a 401 shows one Turkish line instead of the raw
  error ("Anthropic anahtarı geçersiz. Anahtarı güncelle") with a link that opens the key window without leaving the
  screen; once the key is saved, the setup is tried again on the same screen. Other API errors (quota, network) get a
  short Turkish line too.
- **Truncation check in /translate_simple**: a cut-off answer is not caught.
- **Part role inside a project**: "Kısım" (and "Dipnot", "Son not") are review-screen roles only; the editor's role
  menu has no note role (it would need a callout to tie the note to) and no part role (it would need {.kisim} /
  {.bolum} on the book's headings).
- **Glossary filter speed**: about 660 ms on a long book.
- **Search bar and rail overflow** on narrow windows.

## Translation (opened when the user needs it)

Principle: a rule only for certain jobs; anything that needs interpretation goes to the model; no check ever changes
the text by itself.

- **Consistency read** (Haiku, at the end of a chapter): a list of suggestions, each with its evidence (the places
  in the text), for the translator to accept or not.
- **Model-assisted find and replace** across the book.
- **Translation in batches** (several paragraphs in one call).
- **Night mode**: the batch translation through the provider's batch API, at half price, results by morning.

## Export

- **Contents field in Word** (Pandoc --toc or a Word TOC field), built from the translated headings.
- **Endnotes in Word**: notes as Word endnotes, not footnotes, when the book has them.

## Distribution

- **start.bat** has not run on a real Windows machine yet.

## Long term (not planned, a note)

- **A publishing-house kitchen (SaaS)**: many users with roles (manager, translator, editor, proofreader) and a
  progress bar per role.
