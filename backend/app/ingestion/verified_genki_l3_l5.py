"""
Visually audited, textbook-verified GENKI I Third Edition records for:
  - Lesson 3: Making a Date (デートの約束, Book pp. 82-101 / PDF pp. 90-109)
  - Lesson 4: The First Date (初めてのデート, Book pp. 102-127 / PDF pp. 110-135)
  - Lesson 5: A Trip to Okinawa (沖縄旅行, Book pp. 128-145 / PDF pp. 136-153)
  - Reading & Writing Lesson 4: Mary's Weekend Kanji 016-029 (Book pp. 308-309 / PDF pp. 316-317)
  - Reading & Writing Lesson 5: Travel Kanji 030-043 (Book pp. 312-313 / PDF pp. 320-321)
"""
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.ingestion.verified_genki_loader import (
    _add_sections,
    _add_verified_content,
    _clear_lesson_structured,
    _mark_pages_verified,
    _upsert_kanji,
)
from app.models.curriculum import AudioAsset, Dialogue, GrammarPoint, Vocabulary
from app.models.practice import Exercise, ExerciseQuestion
from app.models.textbook import Lesson, TextbookFile


GENKI_L4_KANJI = [
    ("日", "に / にち / にっ", "び / ひ / か", "day; sun", 4, 316, "308", [
        {"word": "日本", "reading": "にほん", "meaning": "Japan"},
        {"word": "日曜日", "reading": "にちようび", "meaning": "Sunday"},
        {"word": "毎日", "reading": "まいにち", "meaning": "every day"},
        {"word": "日記", "reading": "にっき", "meaning": "diary"},
    ]),
    ("本", "ほん", "もと", "book; basis", 5, 316, "308", [
        {"word": "本", "reading": "ほん", "meaning": "book"},
        {"word": "日本", "reading": "にほん", "meaning": "Japan"},
        {"word": "日本語", "reading": "にほんご", "meaning": "Japanese language"},
        {"word": "山本さん", "reading": "やまもとさん", "meaning": "Mr./Ms. Yamamoto"},
    ]),
    ("人", "じん / にん", "ひと", "person", 2, 316, "308", [
        {"word": "日本人", "reading": "にほんじん", "meaning": "Japanese people"},
        {"word": "一人で", "reading": "ひとりで", "meaning": "alone"},
        {"word": "この人", "reading": "このひと", "meaning": "this person"},
        {"word": "三人", "reading": "さんにん", "meaning": "three people"},
    ]),
    ("月", "げつ / がつ", "つき", "moon; month", 4, 316, "308", [
        {"word": "月曜日", "reading": "げつようび", "meaning": "Monday"},
        {"word": "一月", "reading": "いちがつ", "meaning": "January"},
        {"word": "月", "reading": "つき", "meaning": "moon"},
        {"word": "今月", "reading": "こんげつ", "meaning": "this month"},
    ]),
    ("火", "か", "ひ / び", "fire", 4, 316, "308", [
        {"word": "火曜日", "reading": "かようび", "meaning": "Tuesday"},
        {"word": "火", "reading": "ひ", "meaning": "fire"},
        {"word": "火山", "reading": "かざん", "meaning": "volcano"},
        {"word": "花火", "reading": "はなび", "meaning": "fireworks"},
    ]),
    ("水", "すい", "みず", "water", 4, 316, "308", [
        {"word": "水曜日", "reading": "すいようび", "meaning": "Wednesday"},
        {"word": "水", "reading": "みず", "meaning": "water"},
        {"word": "水泳", "reading": "すいえい", "meaning": "swimming"},
        {"word": "水着", "reading": "みずぎ", "meaning": "bathing suit"},
    ]),
    ("木", "もく", "き", "tree", 4, 316, "308", [
        {"word": "木曜日", "reading": "もくようび", "meaning": "Thursday"},
        {"word": "木", "reading": "き", "meaning": "tree"},
        {"word": "木村さん", "reading": "きむらさん", "meaning": "Mr./Ms. Kimura"},
    ]),
    ("金", "きん", "かね", "gold; money", 8, 316, "308", [
        {"word": "金曜日", "reading": "きんようび", "meaning": "Friday"},
        {"word": "お金", "reading": "おかね", "meaning": "money"},
        {"word": "料金", "reading": "りょうきん", "meaning": "charge"},
        {"word": "お金持ち", "reading": "おかねもち", "meaning": "rich person"},
    ]),
    ("土", "ど / と", "つち", "soil", 3, 317, "309", [
        {"word": "土曜日", "reading": "どようび", "meaning": "Saturday"},
        {"word": "土", "reading": "つち", "meaning": "soil"},
        {"word": "土地", "reading": "とち", "meaning": "land"},
    ]),
    ("曜", "よう", None, "weekday", 18, 317, "309", [
        {"word": "日曜日", "reading": "にちようび", "meaning": "Sunday"},
        {"word": "曜日", "reading": "ようび", "meaning": "day of the week"},
    ]),
    ("上", "じょう", "うえ / のぼ", "up", 3, 317, "309", [
        {"word": "上", "reading": "うえ", "meaning": "top; above"},
        {"word": "上手な", "reading": "じょうずな", "meaning": "good at"},
        {"word": "屋上", "reading": "おくじょう", "meaning": "rooftop"},
        {"word": "上る", "reading": "のぼる", "meaning": "to go up"},
    ]),
    ("下", "か", "した / くだ", "down", 3, 317, "309", [
        {"word": "下", "reading": "した", "meaning": "under"},
        {"word": "地下鉄", "reading": "ちかてつ", "meaning": "subway"},
        {"word": "下手な", "reading": "へたな", "meaning": "poor at"},
        {"word": "下さい", "reading": "ください", "meaning": "Please give/do..."},
    ]),
    ("中", "ちゅう / じゅう", "なか", "middle", 4, 317, "309", [
        {"word": "中", "reading": "なか", "meaning": "inside"},
        {"word": "中国", "reading": "ちゅうごく", "meaning": "China"},
        {"word": "中学", "reading": "ちゅうがく", "meaning": "junior high school"},
        {"word": "一年中", "reading": "いちねんじゅう", "meaning": "all year around"},
    ]),
    ("半", "はん", None, "half", 5, 317, "309", [
        {"word": "三時半", "reading": "さんじはん", "meaning": "half past three"},
        {"word": "半分", "reading": "はんぶん", "meaning": "half"},
        {"word": "半年", "reading": "はんとし", "meaning": "half a year"},
        {"word": "半額", "reading": "はんがく", "meaning": "half price"},
    ]),
]

GENKI_L5_KANJI = [
    ("山", "さん", "やま", "mountain", 3, 320, "312", [
        {"word": "山", "reading": "やま", "meaning": "mountain"},
        {"word": "山川さん", "reading": "やまかわさん", "meaning": "Mr./Ms. Yamakawa"},
        {"word": "富士山", "reading": "ふじさん", "meaning": "Mt. Fuji"},
    ]),
    ("川", None, "かわ / がわ", "river", 3, 320, "312", [
        {"word": "川", "reading": "かわ", "meaning": "river"},
        {"word": "山川さん", "reading": "やまかわさん", "meaning": "Mr./Ms. Yamakawa"},
        {"word": "小川さん", "reading": "おがわさん", "meaning": "Mr./Ms. Ogawa"},
    ]),
    ("元", "げん / がん", "もと", "origin", 4, 320, "312", [
        {"word": "元気な", "reading": "げんきな", "meaning": "fine"},
        {"word": "元日", "reading": "がんじつ", "meaning": "the first day of the year"},
        {"word": "地元", "reading": "じもと", "meaning": "local"},
    ]),
    ("気", "き", None, "spirit", 6, 320, "312", [
        {"word": "元気な", "reading": "げんきな", "meaning": "fine"},
        {"word": "天気", "reading": "てんき", "meaning": "weather"},
        {"word": "電気", "reading": "でんき", "meaning": "electricity"},
        {"word": "気持ち", "reading": "きもち", "meaning": "feeling"},
    ]),
    ("天", "てん", None, "heaven", 4, 320, "312", [
        {"word": "天気", "reading": "てんき", "meaning": "weather"},
        {"word": "天国", "reading": "てんごく", "meaning": "heaven"},
        {"word": "天皇", "reading": "てんのう", "meaning": "Japanese emperor"},
        {"word": "天才", "reading": "てんさい", "meaning": "genius"},
    ]),
    ("私", "し", "わたし", "I; private", 7, 320, "312", [
        {"word": "私", "reading": "わたし", "meaning": "I"},
        {"word": "私立大学", "reading": "しりつだいがく", "meaning": "private university"},
    ]),
    ("今", "こん", "いま", "now", 4, 320, "312", [
        {"word": "今", "reading": "いま", "meaning": "now"},
        {"word": "今日", "reading": "きょう", "meaning": "today"},
        {"word": "今晩", "reading": "こんばん", "meaning": "tonight"},
        {"word": "今月", "reading": "こんげつ", "meaning": "this month"},
    ]),
    ("田", None, "た / だ", "rice field", 5, 320, "312", [
        {"word": "田中さん", "reading": "たなかさん", "meaning": "Mr./Ms. Tanaka"},
        {"word": "山田さん", "reading": "やまださん", "meaning": "Mr./Ms. Yamada"},
        {"word": "田んぼ", "reading": "たんぼ", "meaning": "rice field"},
    ]),
    ("女", "じょ", "おんな", "woman", 3, 321, "313", [
        {"word": "女の人", "reading": "おんなのひと", "meaning": "woman"},
        {"word": "女性", "reading": "じょせい", "meaning": "woman"},
        {"word": "女の子", "reading": "おんなのこ", "meaning": "girl"},
    ]),
    ("男", "だん", "おとこ", "man", 7, 321, "313", [
        {"word": "男の人", "reading": "おとこのひと", "meaning": "man"},
        {"word": "男性", "reading": "だんせい", "meaning": "man"},
        {"word": "男の子", "reading": "おとこのこ", "meaning": "boy"},
    ]),
    ("見", "けん", "み", "to see", 7, 321, "313", [
        {"word": "見る", "reading": "みる", "meaning": "to see"},
        {"word": "見物", "reading": "けんぶつ", "meaning": "sightseeing"},
        {"word": "花見", "reading": "はなみ", "meaning": "flower viewing"},
        {"word": "意見", "reading": "いけん", "meaning": "opinion"},
    ]),
    ("行", "こう / ぎょう", "い", "to go", 6, 321, "313", [
        {"word": "行く", "reading": "いく", "meaning": "to go"},
        {"word": "銀行", "reading": "ぎんこう", "meaning": "bank"},
        {"word": "旅行", "reading": "りょこう", "meaning": "travel"},
    ]),
    ("食", "しょく", "た", "to eat", 9, 321, "313", [
        {"word": "食べる", "reading": "たべる", "meaning": "to eat"},
        {"word": "食べ物", "reading": "たべもの", "meaning": "food"},
        {"word": "食堂", "reading": "しょくどう", "meaning": "cafeteria"},
        {"word": "食事", "reading": "しょくじ", "meaning": "meal"},
    ]),
    ("飲", "いん", "の", "to drink", 12, 321, "313", [
        {"word": "飲む", "reading": "のみます / のむ", "meaning": "to drink"},
        {"word": "飲み物", "reading": "のみもの", "meaning": "drink"},
        {"word": "飲酒運転", "reading": "いんしゅうんてん", "meaning": "drunken driving"},
    ]),
]


def load_verified_lessons_3_to_5(db: Session) -> dict:
    tb_file = db.scalar(select(TextbookFile).order_by(TextbookFile.created_at.desc()))
    source_file_id = tb_file.id if tb_file else None

    def get_lesson(num: int, track: str) -> Lesson | None:
        return db.scalar(select(Lesson).where(Lesson.lesson_number == num, Lesson.track == track))

    l3 = get_lesson(3, "conversation_grammar")
    l4 = get_lesson(4, "conversation_grammar")
    l5 = get_lesson(5, "conversation_grammar")
    rw4 = get_lesson(4, "reading_writing")
    rw5 = get_lesson(5, "reading_writing")

    summary = {"lessons_verified": 0, "vocabulary": 0, "grammar": 0, "dialogues": 0, "kanji": 0, "exercises": 0}

    # --- LESSON 3: MAKING A DATE (Book pp. 82-101 / PDF pp. 90-109) ---
    if l3:
        l3.title_jp = "デートの約束"
        l3.overview = "Talk about daily activities, conjugate ru-verbs, u-verbs, and irregular verbs into polite present tense, use particles を/で/に/へ, and extend or politely refuse invitations with ～ませんか (GENKI I pp. 82–101)."
        l3.learning_objectives = [
            "Talk about daily activities (GENKI I p. 82)",
            "Extend, accept and refuse invitations with ～ませんか (GENKI I pp. 82, 90)",
            "Conjugate ru-verbs, u-verbs, and irregular verbs (ます / ません) (GENKI I pp. 86–88)",
            "Use core action particles を (direct object), で (place of action), に (goal/time), and へ (GENKI I pp. 88–90)",
        ]
        l3.verification_status = "verified"
        _clear_lesson_structured(db, l3.id)

        _add_sections(db, l3.id, [
            ("overview", "Lesson Introduction & Objectives", "第3課 デートの約束", 1, 90, 90, 82, 82, "Learning goals from GENKI I p. 82."),
            ("dialogue", "Dialogue I & II", "会話", 2, 90, 91, 82, 83, "Takeshi invites Mary to a movie; Mary leaves for Kyoto on Sunday morning."),
            ("vocabulary", "Vocabulary", "単語", 3, 92, 93, 84, 85, "Entertainment, Foods/Drinks, Places, Time, U-verbs, Ru-verbs, Irregular verbs, Adverbs."),
            ("grammar", "Grammar Points 1–6", "文法", 4, 94, 100, 86, 92, "Verb Conjugation, Present Tense, Particles を/で/に/へ, Time References, ～ませんか, Frequency Adverbs."),
            ("practice", "Lesson 3 Practice & Assessment", "練習", 5, 101, 109, 93, 101, "Textbook-linked drills on verb conjugation and particles."),
        ])

        db.add(Dialogue(
            lesson_id=l3.id, part_label="I", title="Making Plans for the Weekend",
            context_en="Mary and Takeshi are talking about weekend routines and making movie plans.",
            audio_track_ref="K03-01/02", pdf_page_number=90, book_page_label="82", verification_status="verified",
            lines=[
                {"speaker": "たけし", "speaker_en": "Takeshi", "jp": "メアリーさん、週末はたいてい何をしますか。", "reading": "めありいさん、しゅうまつはたいていなにをしますか。", "romaji": "Mearii san, shuumatsu wa taitee nani o shimasu ka.", "en": "Mary, what do you usually do on the weekend?"},
                {"speaker": "メアリー", "speaker_en": "Mary", "jp": "そうですね。たいていうちで勉強します。でも、ときどき映画を見ます。", "reading": "そうですね。たいていうちでべんきょうします。でも、ときどきえいがをみます。", "romaji": "Soo desu ne. Taitee uchi de benkyoo shimasu. Demo, tokidoki eega o mimasu.", "en": "Let's see. I usually study at home. But I sometimes see movies."},
                {"speaker": "たけし", "speaker_en": "Takeshi", "jp": "そうですか……。じゃあ、土曜日に映画を見ませんか。", "reading": "そうですか……。じゃあ、どようびにえいがをみませんか。", "romaji": "Soo desu ka... Jaa, doyoobi ni eega o mimasen ka.", "en": "I see... Then, would you like to see a movie on Saturday?"},
                {"speaker": "メアリー", "speaker_en": "Mary", "jp": "土曜日はちょっと……。", "reading": "どようびはちょっと……。", "romaji": "Doyoobi wa chotto...", "en": "Saturday is not a good day. (lit., Saturday is a little bit [inconvenient]...)"},
                {"speaker": "たけし", "speaker_en": "Takeshi", "jp": "じゃあ、日曜日はどうですか。", "reading": "じゃあ、にちようびはどうですか。", "romaji": "Jaa, nichiyoobi wa doo desu ka.", "en": "Then, how about Sunday?"},
                {"speaker": "メアリー", "speaker_en": "Mary", "jp": "いいですね。", "reading": "いいですね。", "romaji": "Ii desu ne.", "en": "That's fine."},
            ],
        ))
        db.add(Dialogue(
            lesson_id=l3.id, part_label="II", title="Sunday Morning at the Host Family's",
            context_en="On Sunday morning, Mary tells her host mother she is going to Kyoto.",
            audio_track_ref="K03-03/04", pdf_page_number=90, book_page_label="82", verification_status="verified",
            lines=[
                {"speaker": "メアリー", "speaker_en": "Mary", "jp": "おはようございます。", "reading": "おはようございます。", "romaji": "Ohayoo gozaimasu.", "en": "Good morning."},
                {"speaker": "お母さん", "speaker_en": "Host mother", "jp": "おはよう。早いですね。", "reading": "おはよう。はやいですね。", "romaji": "Ohayoo. Hayai desu ne.", "en": "Good morning. You are early, aren't you?"},
                {"speaker": "メアリー", "speaker_en": "Mary", "jp": "ええ、今日は京都に行きます。京都で映画を見ます。", "reading": "ええ、きょうはきょうとにいきます。きょうとでえいがをみます。", "romaji": "Ee, kyoo wa Kyooto ni ikimasu. Kyooto de eega o mimasu.", "en": "Yes, I'm going to Kyoto today. I will see a movie in Kyoto."},
                {"speaker": "お母さん", "speaker_en": "Host mother", "jp": "いいですね。何時ごろ帰りますか。", "reading": "いいですね。なんじごろかえりますか。", "romaji": "Ii desu ne. Nanji goro kaerimasu ka.", "en": "Good. Around what time will you come back?"},
                {"speaker": "メアリー", "speaker_en": "Mary", "jp": "九時ごろです。", "reading": "くじごろです。", "romaji": "Kuji goro desu.", "en": "Around nine."},
                {"speaker": "お母さん", "speaker_en": "Host mother", "jp": "晩ご飯は？", "reading": "ばんごはんは？", "romaji": "Bangohan wa?", "en": "How about dinner?"},
                {"speaker": "メアリー", "speaker_en": "Mary", "jp": "食べません。", "reading": "たべません。", "romaji": "Tabemasen.", "en": "I will not eat."},
            ],
        ))
        summary["dialogues"] += 2
        db.add(AudioAsset(
            lesson_id=l3.id, track_code="K03-01/02", title="Lesson 3 Dialogue I — Making Plans for the Weekend",
            source_type="awaiting_official_audio",
            transcript_jp="メアリーさん、週末はたいてい何をしますか。たいていうちで勉強します。でも、ときどき映画を見ます。",
            transcript_en="Mary, what do you usually do on the weekend? I usually study at home. But I sometimes see movies.",
        ))

        l3_vocab = [
            ("えいが", "えいが", "映画", "eega", "movie", "noun", "Entertainment", True, "ときどき映画を見ます。", "I sometimes see movies.", 92, "84"),
            ("おんがく", "おんがく", "音楽", "ongaku", "music", "noun", "Entertainment", False, "音楽を聞きます。", "I listen to music.", 92, "84"),
            ("ざっし", "ざっし", "雑誌", "zasshi", "magazine", "noun", "Entertainment", False, None, None, 92, "84"),
            ("スポーツ", "すぽおつ", None, "supootsu", "sports", "noun", "Entertainment", False, None, None, 92, "84"),
            ("デート", "でえと", None, "deeto", "date (romantic)", "noun", "Entertainment", False, None, None, 92, "84"),
            ("テニス", "てにす", None, "tenisu", "tennis", "noun", "Entertainment", False, "テニスをしませんか。", "Will you play tennis with me?", 92, "84"),
            ("テレビ", "てれび", None, "terebi", "TV", "noun", "Entertainment", False, "私はよくテレビを見ます。", "I often watch TV.", 92, "84"),
            ("コーヒー", "こおひい", None, "koohii", "coffee", "noun", "Foods & Drinks", False, "コーヒーを飲みます。", "I drink coffee.", 92, "84"),
            ("おちゃ", "おちゃ", "お茶", "ocha", "green tea", "noun", "Foods & Drinks", False, None, None, 92, "84"),
            ("みず", "みず", "水", "mizu", "water", "noun", "Foods & Drinks", False, None, None, 92, "84"),
            ("あさごはん", "あさごはん", "朝ご飯", "asagohan", "breakfast", "noun", "Foods & Drinks", False, "メアリーさんはときどき朝ご飯を食べません。", "Mary sometimes doesn't eat breakfast.", 92, "84"),
            ("ひるごはん", "ひるごはん", "昼ご飯", "hirugohan", "lunch", "noun", "Foods & Drinks", False, "うちで昼ご飯を食べます。", "I will eat lunch at home.", 92, "84"),
            ("ばんごはん", "ばんごはん", "晩ご飯", "bangohan", "dinner", "noun", "Foods & Drinks", True, "晩ご飯は？食べません。", "How about dinner? I will not eat.", 92, "84"),
            ("うち", "うち", "家", "uchi", "home; house; my place", "noun", "Places", True, "うちに帰ります。", "I will return home.", 92, "84"),
            ("がっこう", "がっこう", "学校", "gakkoo", "school", "noun", "Places", False, "今日学校に行きません。", "I will not go to school today.", 92, "84"),
            ("カフェ", "かふぇ", None, "kafe", "cafe", "noun", "Places", False, None, None, 92, "84"),
            ("あした", "あした", "明日", "ashita", "tomorrow", "noun", "Time", False, "私はあした京都に行きます。", "I will go to Kyoto tomorrow.", 92, "84"),
            ("きょう", "きょう", "今日", "kyoo", "today", "noun", "Time", True, "今日は京都に行きます。", "I'm going to Kyoto today.", 92, "84"),
            ("まいにち", "まいにち", "毎日", "mainichi", "every day", "noun", "Time", False, None, None, 92, "84"),
            ("しゅうまつ", "しゅうまつ", "週末", "shuumatsu", "weekend", "noun", "Time", True, "週末はたいてい何をしますか。", "What do you usually do on the weekend?", 92, "84"),
            ("どようび", "どようび", "土曜日", "doyoobi", "Saturday", "noun", "Time", True, "土曜日に映画を見ませんか。", "Would you like to see a movie on Saturday?", 92, "84"),
            ("にちようび", "にちようび", "日曜日", "nichiyoobi", "Sunday", "noun", "Time", True, "日曜日に京都に行きます。", "I will go to Kyoto on Sunday.", 93, "85"),
            ("いく", "いく", "行く", "iku", "to go (destination に/へ)", "u-verb", "U-verbs", True, "今日は京都に行きます。", "I'm going to Kyoto today.", 93, "85"),
            ("かえる", "かえる", "帰る", "kaeru", "to go back; to return", "u-verb", "U-verbs", True, "何時ごろ帰りますか。", "Around what time will you come back?", 93, "85"),
            ("きく", "きく", "聞く", "kiku", "to listen; to hear (～を)", "u-verb", "U-verbs", False, "音楽を聞きます。", "I listen to music.", 93, "85"),
            ("のむ", "のむ", "飲む", "nomu", "to drink (～を)", "u-verb", "U-verbs", False, "コーヒーを飲みます。", "I drink coffee.", 93, "85"),
            ("はなす", "はなす", "話す", "hanasu", "to speak; to talk", "u-verb", "U-verbs", False, None, None, 93, "85"),
            ("よむ", "よむ", "読む", "yomu", "to read (～を)", "u-verb", "U-verbs", False, "図書館で本を読みます。", "I will read books in the library.", 93, "85"),
            ("おきる", "おきる", "起きる", "okiru", "to get up", "ru-verb", "Ru-verbs", False, "十時四十五分に起きます。", "I get up at 10:45.", 93, "85"),
            ("たべる", "たべる", "食べる", "taberu", "to eat (～を)", "ru-verb", "Ru-verbs", False, "うちで昼ご飯を食べます。", "I will eat lunch at home.", 93, "85"),
            ("ねる", "ねる", "寝る", "neru", "to sleep; to go to sleep", "ru-verb", "Ru-verbs", False, "十一時に寝ます。", "I will go to bed at eleven.", 93, "85"),
            ("みる", "みる", "見る", "miru", "to see; to watch (～を)", "ru-verb", "Ru-verbs", True, "京都で映画を見ます。", "I will see a movie in Kyoto.", 93, "85"),
            ("くる", "くる", "来る", "kuru", "to come (destination に/へ)", "irregular", "Irregular Verbs", False, "あした来ます。", "I will come tomorrow.", 93, "85"),
            ("べんきょうする", "べんきょうする", "勉強する", "benkyoo suru", "to study (～を)", "irregular", "Irregular Verbs", True, "たいていうちで勉強します。", "I usually study at home.", 93, "85"),
            ("あまり (+ negative)", "あまり", None, "amari", "not much", "adverb", "Adverbs", False, "たけしさんはあまり勉強しません。", "Takeshi does not study much.", 93, "85"),
            ("ぜんぜん (+ negative)", "ぜんぜん", "全然", "zenzen", "not at all", "adverb", "Adverbs", False, "私はぜんぜんテレビを見ません。", "I do not watch TV at all.", 93, "85"),
            ("たいてい", "たいてい", None, "taitee", "usually", "adverb", "Adverbs", True, None, None, 93, "85"),
            ("ときどき", "ときどき", "時々", "tokidoki", "sometimes", "adverb", "Adverbs", True, "私はときどき図書館に行きます。", "I sometimes go to a library.", 93, "85"),
            ("よく", "よく", None, "yoku", "often; much", "adverb", "Adverbs", False, "私はよくテレビを見ます。", "I often watch TV.", 93, "85"),
        ]
        for w, kana, kj, rom, en, pos, cat, in_dlg, ex_jp, ex_en, pdf_p, bk_p in l3_vocab:
            db.add(Vocabulary(
                lesson_id=l3.id, japanese_word=w, kana_reading=kana, kanji_form=kj, romaji=rom,
                english_meaning=en, part_of_speech=pos, category=cat, appears_in_dialogue=in_dlg,
                example_sentence_jp=ex_jp, example_sentence_en=ex_en, example_origin="textbook",
                difficulty=2, pdf_page_number=pdf_p, book_page_label=bk_p, ocr_confidence=0.95, verification_status="verified",
            ))
            summary["vocabulary"] += 1

        g3_1 = GrammarPoint(
            lesson_id=l3.id, grammar_number="1", pattern="Verb Conjugation (ます / ません)",
            meaning="Polite present/future affirmative & negative for ru-verbs, u-verbs, and irregular verbs",
            formation="Ru-verbs: drop る + ます/ません | U-verbs: change final u→i + ます/ません | する→します, 来る→きます",
            usage_notes="GENKI I (pp. 86–88): Japanese verbs fall into three groups: ru-verbs (食べる→食べます), u-verbs (飲む→飲みます, 帰る→帰ります — note 帰る is an u-verb despite ending in eru!), and irregular verbs (する→します, くる→きます). The polite present tense describes both habitual actions and future plans.",
            ai_simplified_explanation="[AI Explanation] Always memorize verbs ending in -eru/-iru alongside their ます-form so you never confuse u-verbs like 帰る (帰ります) with ru-verbs like 食べる (食べます).",
            textbook_examples=[
                {"jp": "私はよくテレビを見ます。", "reading": "わたしはよくてれびをみます。", "romaji": "Watashi wa yoku terebi o mimasu.", "en": "I often watch TV.", "book_page": "88"},
                {"jp": "私はあした京都に行きます。", "reading": "わたしはあしたきょうとにいきます。", "romaji": "Watashi wa ashita Kyooto ni ikimasu.", "en": "I will go to Kyoto tomorrow.", "book_page": "88"},
                {"jp": "ソラさんは今日うちに帰りません。", "reading": "そらさんはきょううちにかえりません。", "romaji": "Sora san wa kyoo uchi ni kaerimasen.", "en": "Sora will not return home today.", "book_page": "88"},
            ],
            common_mistakes=[
                {"mistake": "うちに帰ます。", "correction": "うちに帰ります。", "explanation": "帰る (kaeru) is an u-verb, not a ru-verb, so the r is retained (GENKI I p. 87).", "origin": "textbook"},
            ],
            related_patterns=["Past Tense of Verbs (ました / ませんでした)"],
            pdf_page_start=94, pdf_page_end=96, book_page_start="86", book_page_end="88", ocr_confidence=0.85, verification_status="verified",
        )
        g3_2 = GrammarPoint(
            lesson_id=l3.id, grammar_number="3", pattern="Particles を, で, に, へ",
            meaning="Direct object (を), place of action (で), goal of movement / specific time (に), direction (へ)",
            formation="[Object] を [Verb] | [Place] で [Action Verb] | [Destination] に/へ 行く/来る/帰る | [Time] に [Verb]",
            usage_notes="GENKI I (pp. 88–90): を marks direct objects; で marks the place where an action occurs (図書館で本を読みます); に marks (1) the goal of movement for 行く/来る/帰る (今日学校に行きません) and (2) specific times/days of week (日曜日に, 十一時に); へ (pronounced 'e') can replace に for movement goals, never for time.",
            ai_simplified_explanation="[AI Explanation] Remember the GENKI p. 89 contrast: で = where the action happens (京都で映画を見ます), while に = where you are heading toward (京都に行きます) or when something happens.",
            textbook_examples=[
                {"jp": "図書館で本を読みます。", "reading": "としょかんでほんをよみます。", "romaji": "Toshokan de hon o yomimasu.", "en": "I will read books in the library.", "book_page": "89"},
                {"jp": "今日学校に行きません。", "reading": "きょうがっこうにいきません。", "romaji": "Kyoo gakkoo ni ikimasen.", "en": "I will not go to school today.", "book_page": "89"},
                {"jp": "日曜日に京都に行きます。", "reading": "にちようびにきょうとにいきます。", "romaji": "Nichiyoobi ni Kyooto ni ikimasu.", "en": "I will go to Kyoto on Sunday.", "book_page": "89"},
                {"jp": "うちへ帰ります。", "reading": "うちへかえります。", "romaji": "Uchi e kaerimasu.", "en": "I will return home.", "book_page": "89"},
            ],
            common_mistakes=[
                {"mistake": "あしたに京都に行きます。", "correction": "あした京都に行きます。", "explanation": "Do NOT use に with relative time expressions like きょう/あした, intervals like 毎日, or いつ (GENKI I p. 90).", "origin": "textbook"},
            ],
            related_patterns=["に vs で", "X があります / います"],
            comparison_group="ni_vs_de",
            pdf_page_start=96, pdf_page_end=98, book_page_start="88", book_page_end="90", ocr_confidence=0.89, verification_status="verified",
        )
        g3_3 = GrammarPoint(
            lesson_id=l3.id, grammar_number="5", pattern="～ませんか (Invitations) & Frequency Adverbs",
            meaning="Polite invitation ('Won't you...?') and adverbs あまり / ぜんぜん + negative",
            formation="[Verb Stem] + ませんか。 | あまり / ぜんぜん + [Verb] + ません。",
            usage_notes="GENKI I (pp. 90–91): Use negative question ～ませんか to extend invitations (昼ご飯を食べませんか — affirmative ～ますか is only a factual question). Adverbs あまり (not much) and ぜんぜん (not at all) must always end with negative ～ません.",
            ai_simplified_explanation="[AI Explanation] To decline politely in Japanese like Mary in Lesson 3 Dialogue I, say 「土曜日はちょっと……」 ('Saturday is a little bit [inconvenient]...') without saying a harsh 'no'.",
            textbook_examples=[
                {"jp": "昼ご飯を食べませんか。", "reading": "ひるごはんをたべませんか。", "romaji": "Hirugohan o tabemasen ka.", "en": "What do you say to having lunch with me?", "book_page": "90"},
                {"jp": "私はぜんぜんテレビを見ません。", "reading": "わたしはぜんぜんてれびをみません。", "romaji": "Watashi wa zenzen terebi o mimasen.", "en": "I do not watch TV at all.", "book_page": "91"},
                {"jp": "たけしさんはあまり勉強しません。", "reading": "たけしさんはあまりべんきょうしません。", "romaji": "Takeshi san wa amari benkyoo shimasen.", "en": "Takeshi does not study much.", "book_page": "91"},
            ],
            common_mistakes=[],
            related_patterns=["Verb Conjugation (ます / ません)"],
            pdf_page_start=98, pdf_page_end=99, book_page_start="90", book_page_end="91", ocr_confidence=0.88, verification_status="verified",
        )
        db.add_all([g3_1, g3_2, g3_3])
        db.flush()
        summary["grammar"] += 3

        for gp, pnum, bp in [(g3_1, 95, "86-88"), (g3_2, 97, "88-90"), (g3_3, 98, "90-91")]:
            _add_verified_content(db, l3.id, source_file_id, "textbook", "grammar_summary", f"GENKI I Lesson 3 Grammar: {gp.pattern} (pp. {bp})", gp.usage_notes, gp.pattern, pnum, bp)

        ex3 = Exercise(
            lesson_id=l3.id, title="Lesson 3 Verbs & Particles Check (Textbook-Linked)",
            description="Grounded directly in GENKI I Lesson 3 (pp. 86–91).",
            exercise_category="grammar", source_origin="textbook_linked",
            book_page_label="86-91", pdf_page_number=97, difficulty=2, is_assessment=True, verification_status="verified",
        )
        db.add(ex3)
        db.flush()
        db.add_all([
            ExerciseQuestion(
                exercise_id=ex3.id, order_index=1, question_type="multiple_choice",
                prompt="Which particle marks the place of action in 'I read books in the library' (GENKI I p. 89)?",
                prompt_jp="図書館 ___ 本を読みます。",
                options=["で", "に", "を", "へ"],
                correct_answer="で",
                explanation="The particle で indicates where the action described by the verb takes place (GENKI I p. 89).",
                concept_tag="L3: Particle で vs に", grammar_point_id=g3_2.id, book_page_label="89",
            ),
            ExerciseQuestion(
                exercise_id=ex3.id, order_index=2, question_type="multiple_choice",
                prompt="Choose the correct polite present form of 帰る (u-verb, GENKI I p. 87):",
                prompt_jp="九時ごろうちに ___。",
                options=["帰ります", "帰ます", "帰るます", "帰みます"],
                correct_answer="帰ります",
                explanation="帰る (kaeru) is an u-verb, so its base final consonant 'r' is kept: 帰ります (GENKI I p. 87).",
                concept_tag="L3: U-verb Conjugation", grammar_point_id=g3_1.id, book_page_label="87",
            ),
            ExerciseQuestion(
                exercise_id=ex3.id, order_index=3, question_type="fill_blank",
                prompt="Complete the negative frequency sentence: 'I do not watch TV at all.' (GENKI I p. 91)",
                prompt_jp="私はぜんぜんテレビを見___。",
                options=["ません", "ます", "ませんか", "です"],
                correct_answer="ません",
                explanation="ぜんぜん and あまり always conclude with a negative verb form ～ません (GENKI I p. 91).",
                concept_tag="L3: Negative Frequency Adverbs", grammar_point_id=g3_3.id, book_page_label="91",
            ),
        ])
        summary["exercises"] += 1
        _mark_pages_verified(db, l3.id, range(90, 101))
        summary["lessons_verified"] += 1

    # --- LESSON 4: THE FIRST DATE (Book pp. 102-127 / PDF pp. 110-135) ---
    if l4:
        l4.title_jp = "初めてのデート"
        l4.overview = "Describe where people and things are with あります / います and location words, talk about past events with でした and ました / ませんでした, and expand particle も (GENKI I pp. 102–127)."
        l4.learning_objectives = [
            "Ask and describe where things/people are using あります / います and location words (GENKI I pp. 102, 107–109)",
            "Talk about things that happened in the past (でした / じゃなかったです, ました / ませんでした) (GENKI I pp. 102, 110)",
            "Use particle も with は/が/を (→も) and に/で (→にも/でも) (GENKI I p. 111)",
        ]
        l4.verification_status = "verified"
        _clear_lesson_structured(db, l4.id)

        _add_sections(db, l4.id, [
            ("overview", "Lesson Introduction & Objectives", "第4課 初めてのデート", 1, 110, 110, 102, 102, "Learning goals from GENKI I p. 102."),
            ("dialogue", "Dialogues I–III", "会話", 2, 110, 111, 102, 103, "Mary asks for McDonald's, reports Takeshi didn't show up, and Takeshi calls from Mos Burger."),
            ("vocabulary", "Vocabulary & Location Words", "単語", 3, 112, 114, 104, 106, "People/Things, Places, Days of Week, Verbs ある/いる/撮る/待つ, and Location Words."),
            ("grammar", "Grammar Points 1–5", "文法", 4, 115, 119, 107, 111, "あります/います, Location Descriptions, Past Tense of です & Verbs, Particle も."),
            ("practice", "Lesson 4 Practice & Assessment", "練習", 5, 120, 135, 112, 127, "Textbook-linked drills on existence verbs and past tense."),
        ])

        db.add(Dialogue(
            lesson_id=l4.id, part_label="I", title="Finding McDonald's Downtown",
            context_en="Mary goes downtown and asks a stranger for directions to McDonald's.",
            audio_track_ref="K04-01/02", pdf_page_number=110, book_page_label="102", verification_status="verified",
            lines=[
                {"speaker": "メアリー", "speaker_en": "Mary", "jp": "すみません。マクドナルドはどこですか。", "reading": "すみません。まくどなるどはどこですか。", "romaji": "Sumimasen. Makudonarudo wa doko desu ka.", "en": "Excuse me. Where is McDonald's?"},
                {"speaker": "知らない人", "speaker_en": "Stranger", "jp": "あそこにホテルがありますね。マクドナルドはあのホテルの前ですよ。", "reading": "あそこにほてるがありますね。まくどなるどはあのほてるのまえですよ。", "romaji": "Asoko ni hoteru ga arimasu ne. Makudonarudo wa ano hoteru no mae desu yo.", "en": "There is a hotel over there. McDonald's is in front of the hotel."},
                {"speaker": "メアリー", "speaker_en": "Mary", "jp": "ありがとうございます。", "reading": "ありがとうございます。", "romaji": "Arigatoo gozaimasu.", "en": "Thank you very much."},
            ],
        ))
        db.add(Dialogue(
            lesson_id=l4.id, part_label="III", title="Takeshi Calls Mary at Night",
            context_en="Takeshi calls Mary and discovers they waited at different burger shops.",
            audio_track_ref="K04-05/06", pdf_page_number=111, book_page_label="103", verification_status="verified",
            lines=[
                {"speaker": "たけし", "speaker_en": "Takeshi", "jp": "もしもし、メアリーさん。", "reading": "もしもし、めありいさん。", "romaji": "Moshimoshi, Mearii san.", "en": "Hello, Mary."},
                {"speaker": "メアリー", "speaker_en": "Mary", "jp": "あっ、たけしさん。今日来ませんでしたね。", "reading": "あっ、たけしさん。きょうきませんでしたね。", "romaji": "A, Takeshi san. Kyoo kimasen deshita ne.", "en": "Oh, Takeshi. You didn't come today, did you?"},
                {"speaker": "たけし", "speaker_en": "Takeshi", "jp": "行きましたよ。モスバーガーの前で一時間待ちました。", "reading": "いきましたよ。もすばあがあのまえでいちじかんまちました。", "romaji": "Ikimashita yo. Mosubaagaa no mae de ichijikan machimashita.", "en": "I went there. I waited for one hour in front of the Mos Burger place."},
                {"speaker": "メアリー", "speaker_en": "Mary", "jp": "モスバーガーじゃないですよ。マクドナルドですよ。", "reading": "もすばあがじゃないですよ。まくどなるどですよ。", "romaji": "Mosubaagaa ja nai desu yo. Makudonarudo desu yo.", "en": "Not Mos Burger. McDonald's!"},
                {"speaker": "たけし", "speaker_en": "Takeshi", "jp": "マクドナルド……ごめんなさい！", "reading": "まくどなるど……ごめんなさい！", "romaji": "Makudonarudo... Gomen nasai!", "en": "McDonald's... I'm sorry!"},
            ],
        ))
        summary["dialogues"] += 2
        db.add(AudioAsset(
            lesson_id=l4.id, track_code="K04-01/02", title="Lesson 4 Dialogue I — Finding McDonald's",
            source_type="awaiting_official_audio",
            transcript_jp="すみません。マクドナルドはどこですか。あそこにホテルがありますね。マクドナルドはあのホテルの前ですよ。",
            transcript_en="Excuse me. Where is McDonald's? There is a hotel over there. McDonald's is in front of that hotel.",
        ))

        l4_vocab = [
            ("アルバイト", "あるばいと", None, "arubaito", "part-time job (バイト)", "noun", "Activities", False, None, None, 112, "104"),
            ("かいもの", "かいもの", "買い物", "kaimono", "shopping", "noun", "Activities", False, None, None, 112, "104"),
            ("いぬ", "いぬ", "犬", "inu", "dog", "noun", "People & Things", False, None, None, 112, "104"),
            ("ねこ", "ねこ", "猫", "neko", "cat", "noun", "People & Things", False, None, None, 112, "104"),
            ("ひと", "ひと", "人", "hito", "person", "noun", "People & Things", True, "人がたくさんいましたか。", "Were there a lot of people?", 112, "104"),
            ("しゃしん", "しゃしん", "写真", "shashin", "picture; photograph", "noun", "People & Things", True, "お寺で写真をたくさん撮りました。", "I took many pictures at the temple.", 112, "104"),
            ("おてら", "おてら", "お寺", "otera", "temple", "noun", "Places", True, "一人で本屋とお寺に行きました。", "I went to a bookstore and a temple alone.", 112, "104"),
            ("こうえん", "こうえん", "公園", "kooen", "park", "noun", "Places", True, "公園にも行きました。", "I also went to a park.", 112, "104"),
            ("ほんや", "ほんや", "本屋", "honya", "bookstore", "noun", "Places", True, None, None, 112, "104"),
            ("びょういん", "びょういん", "病院", "byooin", "hospital", "noun", "Places", False, "レストランはスーパーと病院の間です。", "The restaurant is between the supermarket and the hospital.", 112, "104"),
            ("きのう", "きのう", "昨日", "kinoo", "yesterday", "noun", "Time", False, "私はきのう京都に行きました。", "I went to Kyoto yesterday.", 113, "105"),
            ("せんしゅう", "せんしゅう", "先週", "senshuu", "last week", "noun", "Time", False, "私は先週京都に行きました。", "I went to Kyoto last week.", 113, "105"),
            ("あう", "あう", "会う", "au", "to meet; to see (person に)", "u-verb", "U-verbs", False, None, None, 113, "105"),
            ("ある", "ある", None, "aru", "there is... (place に thing が)", "u-verb", "U-verbs", True, "あそこにマクドナルドがあります。", "There's a McDonald's over there.", 113, "105"),
            ("かう", "かう", "買う", "kau", "to buy (～を)", "u-verb", "U-verbs", False, "メアリーさんは靴を買いました。", "Mary bought shoes.", 113, "105"),
            ("かく", "かく", "書く", "kaku", "to write", "u-verb", "U-verbs", False, None, None, 113, "105"),
            ("とる", "とる", "撮る", "toru", "to take a picture (～を)", "u-verb", "U-verbs", True, "お寺で写真をたくさん撮りました。", "I took many pictures at the temple.", 113, "105"),
            ("まつ", "まつ", "待つ", "matsu", "to wait (～を)", "u-verb", "U-verbs", True, "モスバーガーの前で一時間待ちました。", "I waited for one hour in front of Mos Burger.", 113, "105"),
            ("いる", "いる", None, "iru", "(a person) is in... (place に person が)", "ru-verb", "Ru-verbs", True, "あそこに留学生がいます。", "There's an international student over there.", 113, "105"),
            ("まえ", "まえ", "前", "mae", "front (～の)", "noun", "Location Words", True, "マクドナルドはあのホテルの前ですよ。", "McDonald's is in front of that hotel.", 114, "106"),
            ("うしろ", "うしろ", "後ろ", "ushiro", "back (～の)", "noun", "Location Words", False, None, None, 114, "106"),
            ("なか", "なか", "中", "naka", "inside (～の)", "noun", "Location Words", False, None, None, 114, "106"),
            ("うえ", "うえ", "上", "ue", "on; above (～の)", "noun", "Location Words", False, None, None, 114, "106"),
            ("した", "した", "下", "shita", "under (～の)", "noun", "Location Words", False, "傘はテーブルの下です。", "The umbrella is under the table.", 114, "106"),
            ("となり", "となり", "隣", "tonari", "next to (～の)", "noun", "Location Words", False, "銀行は図書館のとなりです。", "The bank is next to the library.", 114, "106"),
            ("あいだ", "あいだ", "間", "aida", "between (A と B の)", "noun", "Location Words", False, "レストランはスーパーと病院の間です。", "The restaurant is between the supermarket and the hospital.", 114, "106"),
        ]
        for w, kana, kj, rom, en, pos, cat, in_dlg, ex_jp, ex_en, pdf_p, bk_p in l4_vocab:
            db.add(Vocabulary(
                lesson_id=l4.id, japanese_word=w, kana_reading=kana, kanji_form=kj, romaji=rom,
                english_meaning=en, part_of_speech=pos, category=cat, appears_in_dialogue=in_dlg,
                example_sentence_jp=ex_jp, example_sentence_en=ex_en, example_origin="textbook",
                difficulty=2, pdf_page_number=pdf_p, book_page_label=bk_p, ocr_confidence=0.95, verification_status="verified",
            ))
            summary["vocabulary"] += 1

        g4_1 = GrammarPoint(
            lesson_id=l4.id, grammar_number="1", pattern="X があります / います",
            meaning="There is/are X (inanimate: あります, animate: います)",
            formation="[Place] に [Non-living Thing / Event] が あります | [Place] に [Person / Animal] が います",
            usage_notes="GENKI I (pp. 107–108): Use あります for non-living things, possession (テレビがありません), and scheduled events (火曜日にテストがあります — events take で for location: 京都でお祭りがあります). Use います for people and living, moving things (あそこに留学生がいます). The place takes に and the thing/person presented takes が.",
            ai_simplified_explanation="[AI Explanation] Notice GENKI I p. 108 contrasts existence vs identity: あそこに留学生がいます ('There is an international student over there') vs メアリーさんは留学生です ('Mary is an international student').",
            textbook_examples=[
                {"jp": "あそこにマクドナルドがあります。", "reading": "あそこにまくどなるどがあります。", "romaji": "Asoko ni Makudonarudo ga arimasu.", "en": "There's a McDonald's over there.", "book_page": "107"},
                {"jp": "あそこに留学生がいます。", "reading": "あそこにりゅうがくせいがいます。", "romaji": "Asoko ni ryuugakusee ga imasu.", "en": "There's an international student over there.", "book_page": "108"},
                {"jp": "火曜日にテストがあります。", "reading": "かようびにてすとがあります。", "romaji": "Kayoobi ni tesuto ga arimasu.", "en": "There will be an exam on Tuesday.", "book_page": "107"},
                {"jp": "日本人の友だちがいます。", "reading": "にほんじんのともだちがいます。", "romaji": "Nihonjin no tomodachi ga imasu.", "en": "I have a Japanese friend.", "book_page": "108"},
            ],
            common_mistakes=[
                {"mistake": "あそこに留学生があります。", "correction": "あそこに留学生がいます。", "explanation": "People and animals require います, not あります (GENKI I pp. 107–108).", "origin": "textbook"},
            ],
            related_patterns=["あります vs います", "に vs で"],
            comparison_group="arimasu_vs_imasu",
            pdf_page_start=115, pdf_page_end=116, book_page_start="107", book_page_end="108", ocr_confidence=0.90, verification_status="verified",
        )
        g4_2 = GrammarPoint(
            lesson_id=l4.id, grammar_number="3-4", pattern="Past Tense of です & Verbs (でした / ました)",
            meaning="Polite past tense affirmative & negative for nouns and verbs",
            formation="Nouns: ～でした / ～じゃなかったです | Verbs: ～ました / ～ませんでした",
            usage_notes="GENKI I (p. 110): Replace です with でした (past affirmative) or じゃなかったです (past negative). For verbs, change ～ます to ～ました (past affirmative) and ～ません to ～ませんでした (past negative).",
            ai_simplified_explanation="[AI Explanation] Once you know the polite ～ます stem from Lesson 3, switching to past tense is completely uniform across every verb group: just swap ます→ました and ません→ませんでした!",
            textbook_examples=[
                {"jp": "山下先生はさくら大学の学生でした。", "reading": "やましたせんせいはさくらだいがくのがくせいでした。", "romaji": "Yamashita sensee wa Sakura daigaku no gakusee deshita.", "en": "Mr. Yamashita was a student at Sakura University.", "book_page": "110"},
                {"jp": "メアリーさんは九時ごろうちに帰りました。", "reading": "めありいさんはくじごろうちにかえりました。", "romaji": "Mearii san wa kuji goro uchi ni kaerimashita.", "en": "Mary returned home at about nine.", "book_page": "110"},
                {"jp": "私はきのう日本語を勉強しませんでした。", "reading": "わたしはきのうにほんごをべんきょうしませんでした。", "romaji": "Watashi wa kinoo nihongo o benkyoo shimasen deshita.", "en": "I did not study Japanese yesterday.", "book_page": "110"},
            ],
            common_mistakes=[],
            related_patterns=["Verb Conjugation (ます / ません)"],
            pdf_page_start=118, pdf_page_end=118, book_page_start="110", book_page_end="110", ocr_confidence=0.90, verification_status="verified",
        )
        g4_3 = GrammarPoint(
            lesson_id=l4.id, grammar_number="5", pattern="Particle も with Verbs (も / にも / でも)",
            meaning="Replacing は/が/を with も, and appending も after に/で",
            formation="は / が / を → も | に / で → にも / でも",
            usage_notes="GENKI I (p. 111): Particle も replaces は, が, and を completely, but stays AFTER particles like に and で (大阪にも行きました; カフェでも本を読みました).",
            ai_simplified_explanation="[AI Explanation] Never say はも or をも—drop は/が/を when using も, but keep に and で to make にも and でも.",
            textbook_examples=[
                {"jp": "大阪にも行きました。", "reading": "おおさかにもいきました。", "romaji": "Oosaka ni mo ikimashita.", "en": "I went to Osaka, too.", "book_page": "111"},
                {"jp": "カフェでも本を読みました。", "reading": "かふぇでもほんをよみました。", "romaji": "Kafe de mo hon o yomimashita.", "en": "He read a book at a cafe, too.", "book_page": "111"},
            ],
            common_mistakes=[],
            related_patterns=["Noun も"],
            pdf_page_start=119, pdf_page_end=119, book_page_start="111", book_page_end="111", ocr_confidence=0.85, verification_status="verified",
        )
        db.add_all([g4_1, g4_2, g4_3])
        db.flush()
        summary["grammar"] += 3

        for gp, pnum, bp in [(g4_1, 115, "107-108"), (g4_2, 118, "110"), (g4_3, 119, "111")]:
            ex_txt = " ".join(f"{e['jp']} ({e.get('romaji', '')}: {e['en']})" for e in (gp.textbook_examples or []))
            _add_verified_content(db, l4.id, source_file_id, "textbook", "grammar_summary", f"GENKI I Lesson 4 Grammar: {gp.pattern} (pp. {bp})", f"{gp.usage_notes} Examples: {ex_txt}", gp.pattern, pnum, bp)

        ex4 = Exercise(
            lesson_id=l4.id, title="Lesson 4 Existence & Past Tense Check (Textbook-Linked)",
            description="Grounded directly in GENKI I Lesson 4 (pp. 107–111).",
            exercise_category="grammar", source_origin="textbook_linked",
            book_page_label="107-111", pdf_page_number=115, difficulty=2, is_assessment=True, verification_status="verified",
        )
        db.add(ex4)
        db.flush()
        db.add_all([
            ExerciseQuestion(
                exercise_id=ex4.id, order_index=1, question_type="multiple_choice",
                prompt="Choose the correct existence verb for a person: 'There is an international student over there.' (GENKI I p. 108)",
                prompt_jp="あそこに留学生が ___。",
                options=["います", "あります", "です", "します"],
                correct_answer="います",
                explanation="Use います for people and living, moving things; use あります for non-living things (GENKI I pp. 107–108).",
                concept_tag="L4: あります vs います", grammar_point_id=g4_1.id, book_page_label="108",
            ),
            ExerciseQuestion(
                exercise_id=ex4.id, order_index=2, question_type="multiple_choice",
                prompt="Complete the past negative sentence: 'I did not study Japanese yesterday.' (GENKI I p. 110)",
                prompt_jp="私はきのう日本語を勉強 ___。",
                options=["しませんでした", "しません", "しました", "じゃなかったです"],
                correct_answer="しませんでした",
                explanation="Polite past negative verb form ends in ～ませんでした (GENKI I p. 110).",
                concept_tag="L4: Past Tense Verbs", grammar_point_id=g4_2.id, book_page_label="110",
            ),
        ])
        summary["exercises"] += 1
        _mark_pages_verified(db, l4.id, range(110, 120))
        summary["lessons_verified"] += 1

    # --- LESSON 5: A TRIP TO OKINAWA (Book pp. 128-145 / PDF pp. 136-153) ---
    if l5:
        l5.title_jp = "沖縄旅行"
        l5.overview = "Describe people, places, and travel experiences using い-adjectives and な-adjectives (present, past, and noun modification) and express likes and dislikes with 好き(な) / きらい(な) (GENKI I pp. 128–145)."
        l5.learning_objectives = [
            "Talk about travel and describe people and things with い- and な-adjectives (GENKI I pp. 128, 132–134)",
            "Conjugate い-adjectives (including irregular いい) and な-adjectives in present and past tense (GENKI I pp. 132–134)",
            "Modify nouns with い-adjectives and な-adjectives (GENKI I p. 134)",
            "Talk about likes and dislikes with X は Y が 好き / きらい です (GENKI I p. 135)",
        ]
        l5.verification_status = "verified"
        _clear_lesson_structured(db, l5.id)

        _add_sections(db, l5.id, [
            ("overview", "Lesson Introduction & Objectives", "第5課 沖縄旅行", 1, 136, 136, 128, 128, "Learning goals from GENKI I p. 128."),
            ("dialogue", "Dialogues I & III", "会話", 2, 136, 137, 128, 129, "Robert and Ken in Okinawa; Robert gives Takeshi a souvenir back at school."),
            ("vocabulary", "Vocabulary", "単語", 3, 138, 139, 130, 131, "Travel nouns, い-adjectives, な-adjectives, verbs, and degree adverbs."),
            ("grammar", "Grammar Points 1–4", "文法", 4, 140, 143, 132, 135, "Adjectives (Present, Past, Noun Modification) and 好き(な)/きらい(な)."),
            ("practice", "Lesson 5 Practice & Assessment", "練習", 5, 144, 153, 136, 145, "Textbook-linked drills on Japanese adjectives."),
        ])

        db.add(Dialogue(
            lesson_id=l5.id, part_label="I", title="Vacationing in Okinawa",
            context_en="Robert and Ken enjoy the sea in Okinawa and talk about surfing.",
            audio_track_ref="K05-01/02", pdf_page_number=136, book_page_label="128", verification_status="verified",
            lines=[
                {"speaker": "ロバート", "speaker_en": "Robert", "jp": "いい天気ですね。", "reading": "いいてんきですね。", "romaji": "Ii tenki desu ne.", "en": "Nice weather."},
                {"speaker": "けん", "speaker_en": "Ken", "jp": "そうですね。でも、ちょっと暑いですね。", "reading": "そうですね。でも、ちょっとあついですね。", "romaji": "Soo desu ne. Demo, chotto atsui desu ne.", "en": "Yes. But it is a little hot."},
                {"speaker": "ロバート", "speaker_en": "Robert", "jp": "ええ。わあ、きれいな海！", "reading": "ええ。わあ、きれいなうみ！", "romaji": "Ee. Waa, kiree na umi!", "en": "Yes. Wow, beautiful sea!"},
                {"speaker": "けん", "speaker_en": "Ken", "jp": "ロバートさんはどんなスポーツが好きですか。", "reading": "ろばあとさんはどんなすぽおつがすきですか。", "romaji": "Robaato san wa donna supootsu ga suki desu ka.", "en": "What kind of sports do you like, Robert?"},
                {"speaker": "ロバート", "speaker_en": "Robert", "jp": "サーフィンが好きです。あした一緒にやりましょうか。", "reading": "さあふぃんがすきです。あしたいっしょにやりましょうか。", "romaji": "Saafin ga suki desu. Ashita issho ni yarimashoo ka.", "en": "I like surfing. Shall we do it together tomorrow?"},
            ],
        ))
        summary["dialogues"] += 1

        l5_vocab = [
            ("たべもの", "たべもの", "食べ物", "tabemono", "food", "noun", "Nouns", False, None, None, 138, "130"),
            ("のみもの", "のみもの", "飲み物", "nomimono", "drink", "noun", "Nouns", False, None, None, 138, "130"),
            ("りょこう", "りょこう", "旅行", "ryokoo", "travel", "noun", "Nouns", True, "旅行は楽しかったですか。", "Did you enjoy the trip?", 138, "130"),
            ("うみ", "うみ", "海", "umi", "sea", "noun", "Nouns", True, "沖縄の海はとてもきれいです。", "The sea is very beautiful in Okinawa.", 138, "130"),
            ("てんき", "てんき", "天気", "tenki", "weather", "noun", "Nouns", True, "いい天気ですね。", "Nice weather.", 138, "130"),
            ("おみやげ", "おみやげ", "お土産", "omiyage", "souvenir", "noun", "Nouns", True, "これ、おみやげです。", "Here is a souvenir for you.", 138, "130"),
            ("あたらしい", "あたらしい", "新しい", "atarashii", "new", "i-adjective", "い-adjectives", False, None, None, 138, "130"),
            ("あつい", "あつい", "暑い", "atsui", "hot (weather)", "i-adjective", "い-adjectives", True, "この部屋はちょっと暑いです。", "This room is a little hot.", 138, "130"),
            ("さむい", "さむい", "寒い", "samui", "cold (weather)", "i-adjective", "い-adjectives", False, "さむくないです。", "It is not cold.", 138, "130"),
            ("おもしろい", "おもしろい", "面白い", "omoshiroi", "interesting; funny", "i-adjective", "い-adjectives", False, "その本はおもしろいですか。", "Is that book interesting?", 138, "130"),
            ("むずかしい", "むずかしい", "難しい", "muzukashii", "difficult", "i-adjective", "い-adjectives", True, "テストは難しかったですか。", "Was the exam difficult?", 138, "130"),
            ("たのしい", "たのしい", "楽しい", "tanoshii", "fun", "i-adjective", "い-adjectives", True, "旅行は楽しかったですか。", "Was the trip fun?", 139, "131"),
            ("すき(な)", "すき", "好き", "suki (na)", "fond of; to like (～が)", "na-adjective", "な-adjectives", True, "ロバートさんは日本語のクラスが好きです。", "Robert likes his Japanese classes.", 139, "131"),
            ("きらい(な)", "きらい", "嫌い", "kirai (na)", "to dislike (～が)", "na-adjective", "な-adjectives", False, "山下先生は魚がきらいです。", "Professor Yamashita dislikes fish.", 139, "131"),
            ("きれい(な)", "きれい", None, "kiree (na)", "beautiful; clean", "na-adjective", "な-adjectives", True, "沖縄の海はすごくきれいでしたよ。", "The sea was very beautiful in Okinawa.", 139, "131"),
            ("げんき(な)", "げんき", "元気", "genki (na)", "healthy; energetic", "na-adjective", "な-adjectives", False, "元気です。", "She is healthy.", 139, "131"),
            ("にぎやか(な)", "にぎやか", None, "nigiyaka (na)", "lively", "na-adjective", "な-adjectives", False, "ここはとてもにぎやかな町です。", "This is a very vibrant city.", 139, "131"),
            ("ひま(な)", "ひま", "暇", "hima (na)", "not busy; free (time)", "na-adjective", "な-adjectives", False, "今日、ひまですか。", "Are you free today?", 139, "131"),
            ("およぐ", "およぐ", "泳ぐ", "oyogu", "to swim", "u-verb", "U-verbs", True, "泳ぎましょう。", "Let's swim.", 139, "131"),
            ("でかける", "でかける", "出かける", "dekakeru", "to go out", "ru-verb", "Ru-verbs", False, None, None, 139, "131"),
        ]
        for w, kana, kj, rom, en, pos, cat, in_dlg, ex_jp, ex_en, pdf_p, bk_p in l5_vocab:
            db.add(Vocabulary(
                lesson_id=l5.id, japanese_word=w, kana_reading=kana, kanji_form=kj, romaji=rom,
                english_meaning=en, part_of_speech=pos, category=cat, appears_in_dialogue=in_dlg,
                example_sentence_jp=ex_jp, example_sentence_en=ex_en, example_origin="textbook",
                difficulty=2, pdf_page_number=pdf_p, book_page_label=bk_p, ocr_confidence=0.95, verification_status="verified",
            ))
            summary["vocabulary"] += 1

        g5_1 = GrammarPoint(
            lesson_id=l5.id, grammar_number="1-2", pattern="い-Adjectives & な-Adjectives (Present & Past)",
            meaning="Conjugating both Japanese adjective classes across present/past affirmative & negative",
            formation="い-adj: ～いです / ～くないです / ～かったです / ～くなかったです (いい→よくない/よかった) | な-adj: ～です / ～じゃないです / ～でした / ～じゃなかったです",
            usage_notes="GENKI I (pp. 132–134): い-adjectives replace final い with くないです (present neg), かったです (past aff), and くなかったです (past neg). いい is irregular (よくないです, よかったです). な-adjectives conjugate just like nouns (元気じゃないです, 元気でした). Watch out: きれい(な) ends in い sound but is a な-adjective!",
            ai_simplified_explanation="[AI Explanation] Never mix noun/な-adjective endings onto い-adjectives: GENKI I explicitly warns against ✕さむいじゃないです and ✕さむいでした.",
            textbook_examples=[
                {"jp": "さむくないです。", "reading": "さむくないです。", "romaji": "Samukunai desu.", "en": "It is not cold.", "book_page": "132"},
                {"jp": "テストは難しかったですか。", "reading": "てすとはむずかしかったですか。", "romaji": "Tesuto wa muzukashikatta desu ka.", "en": "Was the exam difficult?", "book_page": "134"},
                {"jp": "その町はにぎやかじゃなかったです。", "reading": "そのまちはにぎやかじゃなかったです。", "romaji": "Sono machi wa nigiyaka ja nakatta desu.", "en": "No, the town was not lively.", "book_page": "134"},
            ],
            common_mistakes=[
                {"mistake": "さむいじゃないです / さむいでした", "correction": "さむくないです / さむかったです", "explanation": "い-adjectives use くないです and かったです (GENKI I pp. 132–133).", "origin": "textbook"},
            ],
            related_patterns=["好き(な) / きらい(な)"],
            pdf_page_start=140, pdf_page_end=142, book_page_start="132", book_page_end="134", ocr_confidence=0.90, verification_status="verified",
        )
        g5_2 = GrammarPoint(
            lesson_id=l5.id, grammar_number="4", pattern="X は Y が 好き(な) / きらい(な) です",
            meaning="X likes / dislikes Y",
            formation="[Person X] は [Object Y] が 好き / 大好き / きらい / 大きらい です",
            usage_notes="GENKI I (p. 135): Use が (not を) to mark the object of 好き(な) and きらい(な). Intensify with 大好き (love) and 大きらい (hate). Neutral: 好きでもきらいでもないです.",
            ai_simplified_explanation="[AI Explanation] Even though English says 'like' as a verb, 好き is a な-adjective in Japanese—which is why it takes が instead of を and takes な before a noun (好きな本).",
            textbook_examples=[
                {"jp": "ロバートさんは日本語のクラスが好きです。", "reading": "ろばあとさんはにほんごのくらすがすきです。", "romaji": "Robaato san wa nihongo no kurasu ga suki desu.", "en": "Robert likes his Japanese classes.", "book_page": "135"},
                {"jp": "たけしさんはコーヒーが大好きです。", "reading": "たけしさんはこおひいがだいすきです。", "romaji": "Takeshi san wa koohii ga daisuki desu.", "en": "Takeshi likes coffee a lot.", "book_page": "135"},
            ],
            common_mistakes=[],
            related_patterns=["い-Adjectives & な-Adjectives (Present & Past)"],
            pdf_page_start=143, pdf_page_end=143, book_page_start="135", book_page_end="135", ocr_confidence=0.83, verification_status="verified",
        )
        db.add_all([g5_1, g5_2])
        db.flush()
        summary["grammar"] += 2
        for gp, pnum, bp in [(g5_1, 140, "132-134"), (g5_2, 143, "135")]:
            _add_verified_content(db, l5.id, source_file_id, "textbook", "grammar_summary", f"GENKI I Lesson 5 Grammar: {gp.pattern} (pp. {bp})", gp.usage_notes, gp.pattern, pnum, bp)

        ex5 = Exercise(
            lesson_id=l5.id, title="Lesson 5 Adjectives & Likes Check (Textbook-Linked)",
            description="Grounded directly in GENKI I Lesson 5 (pp. 132–135).",
            exercise_category="grammar", source_origin="textbook_linked",
            book_page_label="132-135", pdf_page_number=140, difficulty=2, is_assessment=True, verification_status="verified",
        )
        db.add(ex5)
        db.flush()
        db.add_all([
            ExerciseQuestion(
                exercise_id=ex5.id, order_index=1, question_type="multiple_choice",
                prompt="Choose the past affirmative of いい (good, irregular い-adjective, GENKI I p. 134):",
                prompt_jp="旅行は ___ です。",
                options=["よかった", "いかった", "いいでした", "よかったです"],
                correct_answer="よかった",
                accepted_answers=["よかったです"],
                explanation="いい changes its first syllable to よ in all conjugated forms: よかったです (GENKI I p. 134).",
                concept_tag="L5: Irregular Adjective いい", grammar_point_id=g5_1.id, book_page_label="134",
            ),
            ExerciseQuestion(
                exercise_id=ex5.id, order_index=2, question_type="multiple_choice",
                prompt="Which particle precedes 好きです in 'Robert likes his Japanese classes' (GENKI I p. 135)?",
                prompt_jp="ロバートさんは日本語のクラス ___ 好きです。",
                options=["が", "を", "に", "で"],
                correct_answer="が",
                explanation="好き(な) and きらい(な) take the particle が for the object of affection (GENKI I p. 135).",
                concept_tag="L5: Particle が with 好き", grammar_point_id=g5_2.id, book_page_label="135",
            ),
        ])
        summary["exercises"] += 1
        _mark_pages_verified(db, l5.id, range(136, 144))
        summary["lessons_verified"] += 1

    # --- R&W LESSONS 4 & 5 KANJI (016-043) ---
    if rw4:
        rw4.title_jp = "メアリーさんのしゅうまつ"
        rw4.overview = "14 verified GENKI I Kanji (日 through 半, 016–029) from Reading & Writing Lesson 4 (pp. 308–311)."
        rw4.verification_status = "verified"
        _mark_pages_verified(db, rw4.id, range(316, 320))
    if rw5:
        rw5.title_jp = "りょこう"
        rw5.overview = "14 verified GENKI I Kanji (山 through 飲, 030–043) from Reading & Writing Lesson 5 (pp. 312–315)."
        rw5.verification_status = "verified"
        _mark_pages_verified(db, rw5.id, range(320, 324))

    for ch, on, kun, meaning, strokes, pdf_p, bk_p, examples in GENKI_L4_KANJI:
        _upsert_kanji(db, character=ch, script_type="kanji", onyomi=on, kunyomi=kun, meaning=meaning,
                      stroke_count=strokes, vocabulary_examples=examples, lesson_id=rw4.id if rw4 else None,
                      pdf_page_number=pdf_p, book_page_label=bk_p)
        summary["kanji"] += 1

    for ch, on, kun, meaning, strokes, pdf_p, bk_p, examples in GENKI_L5_KANJI:
        _upsert_kanji(db, character=ch, script_type="kanji", onyomi=on, kunyomi=kun, meaning=meaning,
                      stroke_count=strokes, vocabulary_examples=examples, lesson_id=rw5.id if rw5 else None,
                      pdf_page_number=pdf_p, book_page_label=bk_p)
        summary["kanji"] += 1

    db.commit()
    return summary
