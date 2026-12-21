# Kotoba AI — Development Status

**Last Updated:** 2026-12-03  
**Primary Curriculum Sources:**
- GENKI I (Third Edition): `uploads/textbooks/genki-1-3rd-edition.pdf` (392 pages, image-based scan, 40 TOC entries, private copy)
- GENKI II (JLPT N4 Kanji): `uploads/textbooks/genki-2-n4-textbook.pdf` (399 pages, image-based scan, Reading & Writing Lessons 13–23, private copy)

---

## Completed Features

### Phase 1 — Foundation & Security
- Modular monorepo structure (`/backend`, `/frontend/web`, `/frontend/mobile`, `/database/migrations`, `/scripts`, `/uploads`).
- PostgreSQL 18 + `pgvector 0.8.7` relational schema with **31 normalized tables** managed via Alembic migration `d6b08cd2b996_initial_kotoba_schema.py`.
- Full JWT authentication with bcrypt hashing, token revocation on logout, password reset token flow, user profile & learning preferences, and strict per-user data isolation.
- Rate limiting (`slowapi`), CORS, structured logging, input validation, and private-only textbook page image serving.
- Warm ivory (`#FAF7F2`), charcoal (`#1C1B19`), vermilion (`#C83E2B`) Japanese editorial design system with responsive Desktop, Tablet, and Mobile layouts.

### Phase 2 — GENKI I PDF Inspection, OCR & Verification
- Inspected supplied 392-page GENKI I Third Edition PDF: confirmed no text layer (`has_text_layer=False`), extracted 40 TOC entries and metadata.
- Built PyMuPDF rendering + native macOS Apple Vision OCR (`ja-JP` + `en-US`, compiled Swift CLI with bounding boxes & confidence scores) + Tesseract fallback + `pgvector` 384-dim embeddings.
- Indexed all 392 pages and 25 TOC lessons (Greetings, 12 Conversation & Grammar, 12 Reading & Writing).
- Executed Apple Vision OCR across **139 pages** (Greetings pp. 37–43, Lessons 1–5 pp. 44–153, R&W Lessons 1–5 pp. 304–325; avg confidence `0.805`).
- Visually audited and verified structured curriculum records for **11 GENKI I lessons** (185 vocabulary words, 16 grammar points, 8 dialogues, 135 Kana & Kanji, 6 graded exercises):
  - **Greetings (pp. 30–33)**: 18 verified greetings + expression notes.
  - **Lesson 1: New Friends (pp. 36–44)**: 2 dialogues (`K01-01/02`, `K01-03/04`), 41 vocabulary words, 3 grammar points (`X は Y です`, `Question Sentences`, `Noun₁ の Noun₂`), textbook-linked assessment + clearly labeled AI practice.
  - **Lesson 2: Shopping (pp. 56–63)**: 2 dialogues (`K02-01/02`, `K02-03/04`), 47 vocabulary words, 6 grammar points (`これ/それ/あれ/どれ`, `この/その/あの/どの+N`, `ここ/そこ/あそこ/どこ`, `だれのN`, `N も`, `N じゃないです`), textbook-linked assessment.
  - **Lesson 3: Making a Date (pp. 82–92)**: 2 dialogues (`K03-01/02`, `K03-03/04`), 34 vocabulary words, 3 grammar clusters (Verb Conjugation `ます/ません`, Particles `を/で/に/へ`, `〜ませんか` & Frequency Adverbs), textbook-linked assessment.
  - **Lesson 4: The First Date (pp. 102–111)**: Dialogues I & III (`K04-01/02`, `K04-05/06`), 25 vocabulary words & location words, 2 grammar clusters (`X があります/います`, Past Tense `でした/ました/ませんでした`), textbook-linked assessment.
  - **Lesson 5: A Trip to Okinawa (pp. 128–135)**: Dialogues I & III (`K05-01/02`, `K05-05/06`), 20 vocabulary words, 2 grammar clusters (`い/な-Adjectives Present & Past`, `好き(な)/きらい(な)`), textbook-linked assessment.
  - **Reading & Writing 1–5 (pp. 296–313)**: 46 Hiragana, 46 Katakana, and **43 GENKI I Kanji** (`一`–`時`, `日`–`半`, `山`–`飲`) with verified readings, stroke counts, and textbook vocabulary examples.
- Grounded all 4 Interactive Grammar Comparisons (`は vs が`, `これ vs この`, `に vs で`, `あります vs います`) in verified GENKI I page citations.
- Patched Next.js to `15.5.29` (resolving CVE-2025-66478) and verified `frontend/mobile` Expo TypeScript compilation (`tsc --noEmit` passed with 0 errors).
- Built Admin OCR Verification Workbench (`/admin/verification`) with side-by-side private page image viewer, editable OCR text, approve/flag controls, batch OCR reprocessing, and private GENKI I Workbook PDF import.

### Phase 3 — Learning Engine & Modules
- **Home Dashboard (`/`)**: Real user metrics, Continue Learning hero, streak, daily goal progress, weak topics, upcoming revisions, teacher recommendations, and daily study plan.
- **GENKI Library (`/library`) & Interactive Lesson Engine (`/library/[lessonId]`)**: Multi-section structured flow, section completion distinct from mastery, bookmarks, Ask AI deep-links, private page scan viewer.
- **Vocabulary Studio (`/vocabulary`)**: Browse, search, filter (lesson/difficult/bookmarked/weak), personal vocabulary lists, and all 7 learning modes (`Flashcards`, `J→E`, `E→J`, `Listening→Meaning`, `Spelling Recall`, `Sentence Completion`, `Timed Revision`) wired to SM-2+.
- **Grammar Library (`/grammar`)**: Full grammar entries with Textbook vs AI Explanation separation + Interactive Comparisons (`は vs が`, `これ vs この`, `に vs で`, `あります vs います`) with honest attribution.
- **Kanji & Kana Studio (`/kana-kanji`)**: Hiragana, Katakana, Kanji tabs, HTML5 Canvas writing pad, separate recognition & writing mastery tracking, and honest notice omitting invented stroke-order SVGs.
- **Practice Centre (`/practice`)**: Multiple choice, fill-in-the-blank, sentence tile rearrangement, translation, vocab recall, grammar apply, reading & listening comprehension; instant feedback with why/concept/similar question; honest Workbook awaiting-PDF notice.

### Phase 4 & 5 — AI Sensei, RAG, Spaced Repetition & Analytics
- **AI Sensei (`/sensei`)**: All 5 modes (`Explain`, `Ask`, `Conversation`, `Test Me`, `Correct Me`), provider-independent LLM client (`OpenAI`, `Gemini`, `Anthropic`), `pgvector` semantic textbook retrieval with lesson filter & exact page citations, prompt-injection sanitization, persistent conversation history, and honest RAG-only fallback when no cloud API key is configured.
- **Smart Revision Engine (`/revision`)**: SM-2+ spaced repetition factoring correctness, response time, repeated lapses, review history, and confidence (1–5).
- **Progress & Analytics (`/analytics`)**: Real DB-computed 7-day study chart, lesson completion vs mastery matrix, skill accuracies, weak topics, and data-driven recommendations.
- **Personal Study Planner (`/planner`)**: Customizable daily breakdown (default 60m: 10/15/15/10/10), study days, JLPT level, current lesson.

### Phase 6 — Speaking/Listening & Mobile App
- **Speaking & Listening Lab (`/speaking-listening`)**: Japanese TTS (1.0x / 0.7x slow / repeat / transcript reveal), Web Speech API Japanese microphone recognition, lexical match logging, explicit disclaimer that STT does not judge pronunciation perfection, and honest official GENKI audio status.
- **Expo React Native Mobile App (`/frontend/mobile`)**: Native 5-tab mobile app (`Home`, `GENKI`, `Flashcards`, `Sensei`, `Progress`) with `expo-speech` audio and `expo-notifications` revision reminders sharing the same backend API.

### Phase 7 — JLPT N4 Kanji Studio (`/kana-kanji/n4`)
- **Full GENKI II Reading & Writing Extraction** (see `N4_KANJI_EXTRACTION_REPORT.md`):
  - Inspected and processed the complete 399-page GENKI II textbook (`uploads/textbooks/genki-2-n4-textbook.pdf`, scanned/no text layer, printed page offset `-8`), rendering and OCR'ing all 75 Reading & Writing + TOC pages via Apple Vision (`avg_conf=0.783`) with optical pixel-density calibration distinguishing solid `▶` (On'yomi) vs hollow `▷` (Kun'yomi).
  - Extracted and imported **11 chapters (Lessons 13–23)**, **172 N4 Kanji (#146–#317)** (`169 verified`, `3 flagged` for low OCR confidence: `彼`, `目`, `犬`), **332 On/Kun readings**, **638 GENKI II vocabulary words**, **109 reading-passage example sentences**, and **11 textbook reading exercise sets**, all embedded into `pgvector`.
  - Integrated **172 / 172 verified KanjiVG (`CC BY-SA 3.0`)** SVG stroke-order datasets (`backend/app/ingestion/kanjivg_loader.py`).
- **Dedicated Database Isolation**: Added **15 dedicated N4 Kanji tables** (`kanji_courses`, `kanji_textbooks`, `kanji_textbook_pages`, `kanji_lessons`, `kanji_characters`, `kanji_readings`, `kanji_vocabulary`, `kanji_examples`, `kanji_stroke_data`, `kanji_exercises`, `kanji_quiz_attempts`, `user_kanji_progress`, `user_kanji_bookmarks`, `kanji_review_schedule`, `kanji_study_sessions`) via Alembic migration `d97de7864f0c_add_n4_kanji_studio_tables.py` so N4 progress never mixes with GENKI I N5 progress.
- **Backend API & Engines (`backend/app/api/v1/n4_kanji.py`, `backend/app/ai/kanji_sensei.py`)**: 17 authenticated endpoints covering Dashboard & Analytics, searchable/filterable Kanji Library, Interactive Kanji Cards (6 controls where `"I know this"` moves to review/practising rather than instant mastery), Geometric Stroke-Order Evaluator (tracking `writing_mastery` separately from `recognition_mastery`), 638-word Vocabulary Builder, 11 GENKI II Reading Passages, 7 Quiz Types (`A`–`G` + Mixed + Timed 60s), N4 SM-2+ Smart Revision, private GENKI II page scan viewer, personal bookmark revision lists, and 7-mode **AI Kanji Sensei** grounded via `pgvector` with GENKI II page citations.
- **Frontend Web UI (`/kana-kanji/n4`)**: Integrated into Kotoba AI's sidebar (`AppShell.tsx`) and Kana & Kanji hub (`/kana-kanji`) with animated KanjiVG stroke playback, step-by-step trace/freehand drawing canvas (mouse/touch/stylus), vocabulary drills, reading passages, quizzes, SM-2+ revision queue, and AI Kanji Sensei.
- **Verification**: `11/11` backend `pytest` tests passing (8 GENKI I N5 + 3 JLPT N4 Kanji Studio), `tsc --noEmit` + `next build` passing with 0 errors, and all live API/Web routes verified returning HTTP 200.

---

## Outstanding Work & Configuration Requirements

1. **Cloud LLM API Key (Optional Configuration)**: No `OPENAI_API_KEY`, `GEMINI_API_KEY`, or `ANTHROPIC_API_KEY` is present in the local environment yet. Set `AI_PROVIDER` and the corresponding key in `.env` to activate live LLM generation in AI Sensei & AI Kanji Sensei (textbook `pgvector` RAG retrieval and citations already work without a key).
2. **Remaining GENKI I Lessons (Lessons 6–12 & R&W 6–12)**: Indexed from the real PDF Table of Contents with exact page ranges and marked `indexed_only`. Run `scripts/ingest_genki.py --ocr-pages "154-303,326-364"` or use `/admin/verification` to OCR and visually verify those chapters.
3. **GENKI I Workbook PDF**: Not yet supplied by the user. Ready for import via `/admin/verification` (`POST /api/v1/library/admin/upload-pdf?volume_type=workbook`).
4. **Official GENKI Audio Tracks**: Awaiting user-supplied authorised audio files; browser/Expo Japanese TTS currently powers audio playback.
5. **GENKI I N5 Verified Stroke-Order SVGs**: All 172 JLPT N4 Kanji have verified KanjiVG SVG stroke animations; GENKI I N5 Kanji currently display verified stroke counts and can optionally adopt the same `kanjivg_loader.py` pipeline in a future pass.
6. **N4 Flagged OCR Review**: 3 N4 Kanji (`彼`, `目`, `犬`) are transparently flagged for manual OCR verification in `N4_KANJI_EXTRACTION_REPORT.md` and the database.
