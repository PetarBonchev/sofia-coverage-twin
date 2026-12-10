---
name: bg-writing
description: How to write natural, human-sounding Bulgarian academic prose (essays, reports, homework) and how to co-write it with the user in chat. Use whenever drafting, editing or reviewing Bulgarian text, or when co-writing a text step by step.
---

# Bulgarian coursework writing

Goal: the text reads as written by a careful Bulgarian author, not as AI or translated English.
Readers skim, but they notice anything that sounds off, invented or wrong. Plain and correct beats impressive.

The guidance comes in four layers, from firm to illustrative:
1. Default patterns: apply them unless the context clearly calls for something else.
2. Goals: what good text achieves; they need judgement, sentence by sentence.
3. Mechanical checks: scripts that catch what the first two layers missed.
4. Examples (`examples.md`): before -> after pairs that show the taste. Read them before writing.

## 1. Default patterns
- List items are full sentences with a verb. Avoid items that open with a verbless label ("Хранилище. PostgreSQL пази...").
- A paragraph does not open with a back-reference (Това, Той, Така...).
- Vary the words for a recurring thing the way a normal document does (двойникът, моделът, системата), as long as
  the reader can't take the new word for a different thing. Keep the same word only where a switch would be
  ambiguous, e.g. two names for one thing in the same sentence or the next one, or a word that already means
  something else in the text.
- When the text uses its own name for something (e.g. "бели петна" for the places no team reaches in time), first
  describe the thing in plain words, then give the name ("Такива места наричаме бели петна."), and only then use
  the name alone. The same goes for people and organisations the reader doesn't know: say who they are the first
  time they appear ("диспечерите в центъра, който приема сигналите...").
- Technical names: in a technical document, terms common in the field (HTTP, JSON, Python, Docker) need no
  explanation, and names that explain themselves (OpenStreetMap, GeoJSON) don't either. Any other tool, library or
  standard gets a few words on what it is at its first mention in prose, e.g. "PostgreSQL с разширението PostGIS",
  "библиотеката за оптимизация PuLP", or OGC as the organisation that sets the standards for spatial data. A table
  doesn't count as an introduction. Leave out codes and identifiers below the document's level of detail (EPSG
  codes, UTM zone numbers, solver names): stop at what the reader needs ("проекцията UTM, в която разстоянията се
  смятат в метри").
- No staged transitions, announcing sentences, empty clauses or hedges the claim doesn't need.
- Say what is, instead of "не X, а Y" when Y alone carries the point.
- Plain words over jargon, anglicisms and official-sounding verbs; verbs over noun-adjective constructions.
- Impersonal, neutral voice. Few parentheses. No bold or italic in running text.
- No [n] citation markers. A key study is named in the text; a source list only if the task asks for one.
- Short assignments (1-2 pages): plain paragraphs split by meaning, no headings, numbering, tables or labelled
  items unless the task asks. Required parts (e.g. functional and non-functional requirements) are named in the prose.
  Header: title, topic and the team on one line.
- Longer technical documents (plans, documentation): short headings, and a table or a diagram where it replaces a
  paragraph of enumeration. Diagrams are simple boxes and arrows with short names, made in draw.io; details go in the text.

## 2. Goals

### Readable in one pass
The reader reads each sentence once. Nobody should need a second read to understand a sentence or to find what a
word refers to. This matters more than any single wording choice: a text with correct words can still read as
generated if the reader has to search for references.
- Every "това/той/тя/те/тези/им/там" points into the same or the directly preceding sentence. If it points
  further back, repeat the noun or move the sentences together.
- No forward references: a term, actor or place is explained at its first use, not later.
- The definite article at a word's first appearance ("Диспечерите", "Неявното знание") tells the reader they
  already know the thing. Introduce it first, or use the indefinite form.
- When editing, recheck the whole chain: removing an introduction leaves its later uses hanging.
- If a sentence needs a second read, rewrite it shorter.

### Natural Bulgarian
- Translate by meaning: for a sentence that feels off, find the idea and say it the way a Bulgarian says it in that
  situation, not word for word. "Днес" for "at present" sounds off; "днес" contrasting with the past is natural.
- Say the concrete thing: who does what, to whom, compared with what.
- Don't over-polish: a few natural repeats are fine; a flawless text reads as AI. Avoid the same root twice in one
  sentence and repeated content; elsewhere, choose between repeating a word and a synonym by what reads naturally.

### Content and logic
- Unverifiable -> vague but true. Don't name people, partners or details that can't be checked; the lecturer knows
  the field and will notice a wrong detail.
- Summarize instead of listing specifics; long lists of names or figures look fabricated.
- No unproven causation. Say when a link runs both ways.
- Few numbers: one or two that carry the argument, verified, rough ones marked "около"/"близо". Use the number that
  matches the claim and compare like with like.
- Sources are recent (last couple of years) and on the exact topic.
- No repetition across paragraphs. Link instead ("Въпреки тези ползи...").
- Re-read the title or task after each section and reframe any section that drifted.
- Weave course concepts into the argument instead of appending them.
- Paragraphs are connected, fact-based statements (problem -> cause -> fix), not choppy standalone lines.

## 3. Mechanical checks
Run after drafting, from this folder. All accept .md/.txt/.docx (rare_words and repeats also .odt). They analyse
running prose only; tables, lists, headings and captions are skipped with a count (`--include list,table` adds them).
P numbers count prose paragraphs.
- `python -X utf8 check.py <file>`: mechanical tells (see `RULES` in the file), repeated stems in a sentence,
  repeated paragraph openings. Add a regex only for a pattern that is mechanical and has come up more than once.
- `python -X utf8 rare_words.py <file>`: rare words (beyond the 99% most frequent, from `bg_freq.txt`) with first
  position, a list of uncommon words (95-99%), rare-word density, words definite at first use, and hard sentences
  (> 35 words or 2+ rare words). Approved prose: density 19-26 per 1000, 1-9% hard sentences. Technical documents run higher.
- `python -X utf8 repeats.py <file> --ignore екип,база`: words and phrases repeated within about one sentence.
  Pass the topic's key terms to `--ignore`; fix close repeats of ordinary words.

Hits are hints. Judge each one, fix the real ones, and don't ask the user about false positives:
- Well-known names and abbreviations (НСИ, OpenStreetMap, Docker) stay unexplained unless they are the focus.
- Jargon or an anglicism with a plain equivalent is replaced. Check the uncommon list for these too.
- Several rare words in one sentence: split it or move some to where they are introduced.
The thresholds were calibrated on approved texts (D2, upr HW1-3, upr coursework); recalibrate as more come in.

## 4. Examples
`examples.md` holds real corrections, before -> after -> reason, grouped by the pattern or goal they illustrate.
They show the taste, not a substitution table: an "after" was right in its sentence, and the same word can be fine
elsewhere. Learn the reason, don't reuse the sentences.

## Working with the user

### Two ways of working
- Co-writing (default when there is time): skeleton once, then one section and one question per turn. The user
  supplies the position and approves each section. Some courses disqualify fully AI-generated work, so this keeps
  the user the author.
- Full draft (the user asks for it, e.g. near a deadline): write the whole text, apply everything here, run the
  checks, then hand it over for review. Expect a round of corrections.

### Chat
- Chat in English. Bulgarian only when pasting sections, never with a translation.
- Short replies that answer the exact question. Hint at extras, don't write them out.
- Explain background concretely and briefly when asked (money, people, places, one number).
- The user's view is the content, even a skeptical one. Build the thesis on it.
- A wording the user suggests ("something like...") is a direction. Weigh it against the guidance here: keep its
  structure where it works, improve it where it doesn't, and say briefly why when departing from it.

### When the user edits the text
The user often reworks the file in place (docx/odt) and leaves comments in `<...>` tags.
1. Extract the text and diff it against the last version, sentence by sentence.
2. Adopt the changes as the new base. Answer each `<comment>` by fixing the text and explaining the intent briefly.
3. Proofread the edits (commas, agreement, logic, typos), fix the errors and say so.
4. Record a change in `examples.md` when it shows something new about the taste, written as a clean, general
   reason; if the reason isn't clear, ask with the before/after and a guess. A change that shows a pattern which
   always holds goes into section 1 instead.

### Essay shape that worked (~1 page)
Thesis from the user's view -> context with verified numbers and a comparison -> the second part of the question with a
local, familiar example and a course concept -> obstacles and fixes -> short conclusion back to the thesis.
