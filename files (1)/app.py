"""
SafeChat Room - Flask Chat Application
Fitur: Auto-filter konten toxic menggunakan Hash Table (Set) + String Matching
+ Leet-Speak Detection (4nj1ng, b4b1, @nj!ng, dsb.)
"""

from flask import Flask, render_template, request, jsonify, session
from datetime import datetime
import uuid
import re
import os

app = Flask(__name__)
app.secret_key = "safechat-secret-2024"

# ============================================================
# LEET-SPEAK NORMALIZER
# Mapping karakter pengganti angka/simbol → huruf asli
# ============================================================

# Peta konversi: karakter leet → huruf normal
LEET_MAP = {
    '4': 'a',
    '@': 'a',
    'â': 'a',
    '3': 'e',
    '€': 'e',
    '1': 'i',
    '!': 'i',
    '|': 'i',
    '0': 'o',
    'ø': 'o',
    '5': 's',
    '$': 's',
    '7': 't',
    '+': 't',
    '6': 'g',
    '9': 'g',
    '8': 'b',
    '2': 'z',
    'z': 'z',
}

def normalize_leet(text: str) -> str:
    """
    Normalisasi leet-speak: ganti angka/simbol dengan huruf aslinya.
    Contoh: '4nj1ng' → 'anjing', 'b4b1' → 'babi', '@su' → 'asu'
    """
    result = []
    for ch in text.lower():
        result.append(LEET_MAP.get(ch, ch))
    return ''.join(result)


def build_leet_pattern(word: str) -> str:
    """
    Bangun pola regex yang cocok dengan kata asli maupun semua
    variasi leet-speak-nya.

    Contoh untuk 'anjing':
      a → [a4@]
      n → [n]
      j → [j]
      i → [i1!|]
      n → [n]
      g → [g69]
    Pattern: [a4@][n][j][i1!|][n][g69]
    """
    # Peta karakter → semua kemungkinan representasi leet-nya
    CHAR_TO_LEET = {
        'a': '[a4@]',
        'b': '[b8]',
        'c': '[c]',
        'd': '[d]',
        'e': '[e3€]',
        'f': '[f]',
        'g': '[g69]',
        'h': '[h]',
        'i': '[i1!|]',
        'j': '[j]',
        'k': '[k]',
        'l': '[l1|]',
        'm': '[m]',
        'n': '[n]',
        'o': '[o0ø]',
        'p': '[p]',
        'q': '[q]',
        'r': '[r]',
        's': '[s5$]',
        't': '[t7+]',
        'u': '[u]',
        'v': '[v]',
        'w': '[w]',
        'x': '[x]',
        'y': '[y]',
        'z': '[z2]',
    }
    pattern_parts = []
    for ch in word.lower():
        pattern_parts.append(CHAR_TO_LEET.get(ch, re.escape(ch)))
    return ''.join(pattern_parts)


# ============================================================
# STRUKTUR DATA: HASH TABLE (Python Set) + Leet-Speak Engine
# ============================================================

class ToxicFilterHashTable:
    """
    Hash Table berbasis Python Set untuk menyimpan & mencari kata toxic.
    Ditambah Leet-Speak Detection untuk menangkap variasi seperti:
    4njing, b4b1, @nj!ng, g0bl0k, 1d10t, k0nt0l, dsb.

    Dua lapis pengecekan:
    1. Hash Table O(1) — cocok untuk kata asli & kata ternormalisasi
    2. Regex Pattern — cocok untuk variasi hybrid mixed-leet
    """

    def __init__(self):
        # Hash Table utama — kata-kata toxic (huruf kecil, sudah dinormalisasi)
        self._hash_table: set = set()
        # Cache pattern regex per kata (untuk matching leet-speak hybrid)
        self._leet_patterns: list = []
        # Statistik
        self.total_filtered = 0
        self.total_messages = 0
        self._load_badwords()

    def _load_badwords(self):
        """
        Muat 600+ kamus kata kasar ke dalam Hash Table.
        Sumber: Bahasa Indonesia umum, slang/gaul, bahasa daerah (Jawa, Sunda,
        Batak, Minang, Madura, Bugis, Bali, Betawi, Manado, Ambon, NTT, Dayak),
        bahasa Inggris, ujaran kebencian, ancaman, dan leet-speak eksplisit.
        Setiap kata otomatis dibuatkan pola regex leet-speak-nya.
        """

        # ── BAHASA INDONESIA UMUM ─────────────────────────────────────────
        indo_umum = {
            "anjing", "bajingan", "brengsek", "bangsat", "keparat",
            "sialan", "bedebah", "celaka", "setan", "iblis",
            "babi", "monyet", "goblok", "idiot", "tolol",
            "dungu", "bodoh", "bloon", "oon", "pekok",
            "kampret", "jahanam", "laknat", "terkutuk", "dongo",
            "kurangajar", "berengsek", "bejat", "cabul",
            "mesum", "biadab", "barbar", "primitif",
            "pengecut", "penghianat", "pengkhianat", "penipu", "pembohong",
            "munafik", "hipokrit", "licik", "curang", "culas",
            "jahat", "zalim", "keji", "hina", "nista",
            "jijik", "menjijikkan", "kotor", "jorok",
            "najis", "busuk", "bangkai", "sampah",
            "tai", "taik", "tahi", "kotoran", "berak",
            "kentut", "pesing", "bau", "amis", "anyir",
            "gila", "edan", "sinting", "sarap", "sakit jiwa",
            "bodong", "norak", "kampungan", "sontoloyo",
            "pecundang", "kaleng", "receh", "tempek",
        }

        # ── SLANG / GAUL INDONESIA ────────────────────────────────────────
        indo_slang = {
            "anjir", "anjrit", "anjg", "anying", "jing",
            "kontol", "memek", "pepek", "tempik",
            "jancok", "jancuk", "janc", "jncok", "ncok",
            "asu", "asuw", "asem", "asuuu",
            "brenx", "brngsek", "bajind", "bgst",
            "bego", "bgoo", "geblek", "gblk",
            "kampang", "kamvret", "kmpr",
            "bacot", "bacod", "bacott",
            "bokep", "ngentot", "entot", "entod", "entotin", "ngentod",
            "pelacur", "lacur", "sundal", "sundel", "lonte",
            "jablay", "jablai", "murahan", "jalang",
            "kepinding", "kprt",
            "mampus", "mampos", "matilah", "matilo",
            "bangke", "bngsad",
            "siaalan", "naas", "cilaka",
            "dodol", "dongok",
            "tengik", "gile", "gilaaa",
            "edaan", "idan", "edann",
            "nyebelin", "nyusahin", "ngeselin",
            "toket", "susu", "pantat", "bokong",
            "jembut", "jembud",
            "peler", "pelir",
        }

        # ── BAHASA JAWA ───────────────────────────────────────────────────
        bahasa_jawa = {
            "jancok", "jancuk", "dancok", "dancuk", "cok", "cuk",
            "matamu", "matane", "matakne",
            "asuuu", "asuu",
            "jangkrik", "jangrik",
            "kunyuk", "konyuk", "konyok",
            "bajingan", "bajing",
            "celeng",
            "gendeng", "gendheng",
            "mbokne", "mbokmu", "emakmu",
            "cocote", "cocot", "cangkeme", "cangkem", "cangkemu",
            "bathang", "bangkene",
            "reget", "reged",
            "nggatheli", "gatheli",
            "mbegegeg",
            "susumu", "susune",
            "ndasmu", "ndas", "sirahmu",
            "raimu", "raiku", "raine",
            "sompret", "sempret", "somprak",
            "gemblung", "gemblong",
            "kebluk", "keblak",
            "jembut", "kontole", "kontolmu",
            "memeke", "memekmu",
            "jangkong", "jongos",
            "brengsek sampeyan", "asu tenan",
            "ndasmu pedhot", "gatheli tenan",
            "kampang", "kampret",
            "dajal", "iblis",
            "pethek", "pethel",
        }

        # ── BAHASA SUNDA ──────────────────────────────────────────────────
        bahasa_sunda = {
            "sia", "maneh", "siah",
            "belegug", "belegeug", "belegog",
            "beungeut", "beungeutna",
            "gelo", "geelo",
            "gableg", "gapleh", "gableh",
            "songong", "snong",
            "bedegong", "bedegug",
            "kunyuk",
            "lonteh",
            "goblog", "goblok",
            "burayak", "burayakna",
            "somplak",
            "bejad maneh",
            "tai anjing",
            "jiga tai",
            "sampah maneh",
            "edan maneh",
            "jiga setan",
            "jalang maneh",
            "mamang",
            "ceungceum",
            "geulis teuing soteh",
            "buncireun",
            "toying",
            "heunteu bener",
        }

        # ── BAHASA BATAK (Toba, Karo, Mandailing) ────────────────────────
        bahasa_batak = {
            "begu", "beguu",
            "parlopuk",
            "porkas",
            "naporsea",
            "bahal",
            "bodil",
            "sijalang", "jalang",
            "halak na roa", "roa ho",
            "parbada",
            "na roa",
            "hata naburuk",
            "siburuk",
            "ngolu naso ungkap",
            "dasar begu",
            "buse",
            "marroha na horas",
            "begu kampung",
            "bodat",
            "totong",
            "narittik",
            "bujang",
            "cekcek",
            "lopek",
            "oto",
            "bittot",
            "joko",
        }

        # ── BAHASA MINANGKABAU ────────────────────────────────────────────
        bahasa_minang = {
            "ang babi", "babi ang",
            "kurang aja ang",
            "bacin",
            "bangsat ang",
            "paliak",
            "palak",
            "setan ang", "iblis ang",
            "manciang",
            "jaan kurenah", "kurenah",
            "paniang",
            "angku bodoh",
            "talua busuak",
            "mambusuk",
            "lacur ang", "jalang ang",
            "manga",
            "dasar manga",
            "paliang",
            "kabau",
            "tapuak",
            "panaiak",
        }

        # ── BAHASA MADURA ─────────────────────────────────────────────────
        bahasa_madura = {
            "jaran",
            "beddhe",
            "lanat",
            "ebhilis",
            "bangal",
            "celleng",
            "bodho",
            "gebhek", "gebheg",
            "pala'an",
            "manyang",
            "tai sapi", "tai kuda",
            "bule",
            "baba'an",
            "kakeh",
            "mala'at",
            "cek bodho",
            "aeng taeh",
        }

        # ── BAHASA BUGIS / MAKASSAR ───────────────────────────────────────
        bahasa_bugis = {
            "baka",
            "pakboro",
            "dasi",
            "napole",
            "cedde",
            "sattangi",
            "ripasau",
            "bodoh ko",
            "nakko iko bodoh",
            "bajingan ko",
            "iblis ko", "setan ko",
            "mappakasiri",
            "macoa",
            "buta",
            "kutu",
            "nagarreki",
            "de gaga arenna",
        }

        # ── BAHASA BALI ───────────────────────────────────────────────────
        bahasa_bali = {
            "cicing",
            "jlema corah", "corah",
            "jelema ala", "ala",
            "keneh corah",
            "cai jlema ala",
            "bangkene",
            "belog",
            "goblok cai",
            "dasar belog",
            "tai cai",
            "endep",
            "prajani corah",
            "lacur cai",
            "jele",
            "sial cai",
            "mati keto",
            "cai setan",
            "I belog",
        }

        # ── BAHASA BETAWI ─────────────────────────────────────────────────
        bahasa_betawi = {
            "lo gila", "elo gila",
            "dasar bego lo", "lo bego",
            "muke lo",
            "kagak bener lo",
            "gue sumpahi",
            "brengsek lo",
            "bonyok lo", "sialan lo",
            "mampus lo", "mati lo",
            "edan lo", "gila lo",
            "tolol lo",
            "buta lo",
            "dungu lo",
            "biangkerok", "biang kerok",
            "kampungan lo",
            "norak lo",
            "sontoloyo",
            "goblog lo",
            "ngapain lo",
            "lo tai",
        }

        # ── BAHASA MANADO / SULAWESI UTARA ────────────────────────────────
        bahasa_manado = {
            "babo",
            "palui",
            "bangsat ko",
            "gila ko", "edan ko",
            "bodoh ko", "goblog ko",
            "ngana gila", "ngana bodoh",
            "anjing ko", "babi ko",
            "tai ko",
            "jalang ko",
            "cabul ko",
            "mati ko", "mampus ko",
        }

        # ── BAHASA AMBON / MALUKU ─────────────────────────────────────────
        bahasa_ambon = {
            "puki", "pukimak",
            "babi ale", "ale babi",
            "palsu ale",
            "gila ale", "ale gila",
            "bodoh ale",
            "setan ale", "iblis ale",
            "bangsat ale",
            "anjing ale",
            "tai ale",
            "mati ale", "mampus ale",
            "cuki", "cukimai", "cuki mai",
            "ale bajingan",
        }

        # ── BAHASA NTT / FLORES / TIMOR ───────────────────────────────────
        bahasa_ntt = {
            "bui",
            "nitu",
            "mati loe",
            "tai babi",
            "bangsat loe",
            "setan loe",
            "kotor loe",
            "loe anjing",
            "bodoh sekali loe",
            "dasar loe",
            "sampah loe",
            "loe tai",
        }

        # ── BAHASA DAYAK ──────────────────────────────────────────────────
        bahasa_dayak = {
            "pundung",
            "buta kau",
            "gila kau",
            "bodoh kau",
            "tai kau",
            "anjing kau",
            "babi kau",
            "setan kau",
            "mati kau",
            "mampus kau",
            "bangsat kau",
            "lacur kau",
            "jalang kau",
            "busuk kau",
            "sampah kau",
        }

        # ── BAHASA INGGRIS ────────────────────────────────────────────────
        bahasa_inggris = {
            "damn", "hell", "crap", "dang", "darn",
            "stupid", "idiot", "moron", "dumb", "fool",
            "jerk", "loser", "dumbass", "jackass", "asshole",
            "bastard", "bitch", "coward", "liar", "cheat",
            "scum", "trash", "garbage", "pig", "rat",
            "freak", "weirdo", "creep",
            "fuck", "fucked", "fucker", "fucking", "fck", "fuk",
            "fvck",
            "shit", "shitty", "bullshit",
            "ass", "arse", "arsehole",
            "cock", "cunt", "dick", "prick",
            "pussy", "whore", "slut", "hoe",
            "retard", "retarded",
            "faggot", "fag",
            "motherfucker", "motherf",
            "sonofabitch",
            "nigga", "nigger",
            "piss", "pissed",
            "bimbo", "slob", "sleaze",
            "scumbag", "dirtbag", "douchebag",
        }

        # ── UJARAN KEBENCIAN / DISKRIMINASI ───────────────────────────────
        ujaran_kebencian = {
            "kafir hina", "kafir laknat",
            "musyrik",
            "sesat kamu", "sesat lo",
            "cina babi", "cina anjing", "cina kotor",
            "india kotor",
            "negro kotor",
            "teroris",
            "dasar teroris",
        }

        # ── ANCAMAN & KEKERASAN ───────────────────────────────────────────
        ancaman = {
            "kubunuh", "gue bunuh", "aku bunuh", "saya bunuh",
            "kuhajar", "gue hajar", "aku hajar",
            "kugebuk", "gue gebuk",
            "kubakar", "gue bakar", "aku bakar",
            "kubacok", "gue bacok",
            "habisi kamu", "habiskan kamu",
            "musnahkan kamu",
            "matiin kamu", "mati kamu",
            "tak bunuh", "tak hajar",
            "tak bacok", "tak sikat",
        }

        # ── LEET-SPEAK EKSPLISIT (variasi yang sering muncul) ─────────────
        leet_explicit = {
            "4njing", "4nj1ng", "4njir", "4nj1r",
            "b4b1", "b4bi", "bab1",
            "k0ntol", "k0nt0l", "kont0l",
            "m3m3k", "m3mek", "mem3k",
            "j4ncok", "j4nc0k", "janc0k",
            "4su", "@su", "a5u",
            "g0bl0k", "g0blok", "gobl0k",
            "1d10t", "1diot", "idi0t",
            "t0lol", "tol0l",
            "b4jingan", "bajing4n",
            "s3tan", "set4n",
            "ibl1s", "1blis",
            "bang5at", "bangsa7",
            "s1alan", "sia1an",
            "t41", "ta1", "ta1k",
            "b3go", "beg0",
            "dung0",
            "p3lacur", "p3l4cur",
            "l0nte", "lont3",
            "jal4ng", "j4lang",
            "c4bul", "cab0l",
            "m3sum", "mes0m",
            "b1adab", "bi4dab",
            "ngent0t", "ng3ntot",
            "ent0t", "3ntot",
            "f4ck", "fck", "f0ck",
            "sh1t", "sh!t", "5hit",
            "b1tch", "b!tch",
            "4sshole", "4ss",
            "d1ck", "d!ck",
            "c0ck",
            "puk1", "puk!",
            "cuk1", "cuk!",
            "k0tor", "kot0r",
            "bus0k", "bu5uk",
            "j1jik", "j!j!k",
            "s4mpah", "5ampah",
            "t0lol", "t0l0l",
            "dung00", "dung0",
            "gbl0k", "g3bl3k",
            "brengs3k", "br3ngsek",
            "p3ngecut",
            "p3nipu",
            "mun4fik",
            "p3lacur",
            "p3lir", "p3ler",
        }

        # Gabungkan semua kamus
        all_words = (
            indo_umum | indo_slang
            | bahasa_jawa | bahasa_sunda
            | bahasa_batak | bahasa_minang | bahasa_madura
            | bahasa_bugis | bahasa_bali | bahasa_betawi
            | bahasa_manado | bahasa_ambon | bahasa_ntt | bahasa_dayak
            | bahasa_inggris
            | ujaran_kebencian | ancaman
            | leet_explicit
        )

        for word in all_words:
            self._add_to_table(word.lower())

    def _add_to_table(self, word: str):
        """Tambah kata ke Hash Table dan daftarkan pattern leet-nya"""
        w = word.strip().lower()
        if not w:
            return
        self._hash_table.add(w)
        # Tambahkan juga versi ternormalisasi (bila berbeda)
        normalized = normalize_leet(w)
        if normalized != w:
            self._hash_table.add(normalized)
        # Bangun regex pattern untuk variasi leet hybrid
        pattern_str = build_leet_pattern(normalized if normalized else w)
        try:
            compiled = re.compile(r'^' + pattern_str + r'$', re.IGNORECASE)
            # Simpan dengan kata asli sebagai referensi panjang sensor
            self._leet_patterns.append((compiled, w))
        except re.error:
            pass  # skip bila pattern gagal dikompilasi

    def add_word(self, word: str) -> bool:
        """Tambah kata ke Hash Table - O(1)"""
        w = word.strip().lower()
        if w and w not in self._hash_table:
            self._add_to_table(w)
            return True
        return False

    def remove_word(self, word: str) -> bool:
        """Hapus kata dari Hash Table - O(1)"""
        w = word.strip().lower()
        if w in self._hash_table:
            self._hash_table.discard(w)
            normalized = normalize_leet(w)
            self._hash_table.discard(normalized)
            # Hapus pattern regex yang terkait
            self._leet_patterns = [
                (p, ref) for p, ref in self._leet_patterns if ref != w
            ]
            return True
        return False

    def is_toxic(self, token: str) -> bool:
        """
        Cek apakah token toxic menggunakan tiga lapis:

        Lapis 1 — Hash Table O(1): cek kata asli
        Lapis 2 — Hash Table O(1): cek setelah normalisasi leet
        Lapis 3 — Regex Pattern  : cek variasi hybrid leet (4nJ!ng, dsb.)
        """
        cleaned = re.sub(r'[^a-z0-9@!|$+]', '', token.lower())

        # Lapis 1: cek langsung di hash table
        if cleaned in self._hash_table or token.lower() in self._hash_table:
            return True

        # Lapis 2: normalisasi leet lalu cek hash table
        normalized = normalize_leet(cleaned)
        if normalized in self._hash_table:
            return True

        # Lapis 3: cek dengan semua pola regex leet
        for pattern, _ in self._leet_patterns:
            if pattern.match(cleaned):
                return True

        return False

    def filter_message(self, text: str) -> dict:
        """
        Proses utama: Tokenisasi + String Matching + Leet-Speak Detection.

        Algoritma:
        1. Tokenisasi: pecah kalimat menjadi token kata + spasi/tanda baca
        2. Untuk tiap token:
           a. Cek Hash Table langsung           → O(1)
           b. Normalisasi leet → cek Hash Table → O(1)
           c. Cek pola regex leet hybrid        → O(P) P=jumlah pattern
        3. Jika toxic → ganti dengan asterisk
        4. Gabungkan kembali token menjadi kalimat

        Returns dict:
          - filtered_text   : teks yang sudah disaring
          - is_filtered     : apakah ada kata yang disaring
          - toxic_count     : jumlah kata toxic
          - tokens_checked  : total token diperiksa
          - leet_detected   : apakah ada leet-speak yang tertangkap
        """
        self.total_messages += 1

        # Step 1: Tokenisasi
        tokens = re.findall(r'\S+|\s+', text)

        filtered_tokens = []
        toxic_count = 0
        leet_detected = False
        word_tokens = [t for t in tokens if t.strip()]
        tokens_checked = len(word_tokens)

        for token in tokens:
            if not token.strip():
                filtered_tokens.append(token)
                continue

            # Bersihkan tanda baca di tepi token
            stripped = token.strip(".,!?;:'\"()[]{}—-")
            prefix_len = len(token) - len(token.lstrip(".,!?;:'\"()[]{}—-"))
            suffix_len = len(token) - len(token.rstrip(".,!?;:'\"()[]{}—-"))
            prefix = token[:prefix_len]
            suffix = token[len(token) - suffix_len:] if suffix_len else ""

            if not stripped:
                filtered_tokens.append(token)
                continue

            if self.is_toxic(stripped):
                # Deteksi apakah ini leet-speak (ada angka/simbol)
                has_leet_chars = bool(re.search(r'[0-9@!|$+]', stripped))
                if has_leet_chars:
                    leet_detected = True

                # Sensor: ganti isi dengan bintang, pertahankan prefix/suffix tanda baca
                censored = prefix + ("*" * len(stripped)) + suffix
                filtered_tokens.append(censored)
                toxic_count += 1
                self.total_filtered += 1
            else:
                filtered_tokens.append(token)

        filtered_text = "".join(filtered_tokens)
        is_filtered = toxic_count > 0

        return {
            "filtered_text": filtered_text,
            "is_filtered": is_filtered,
            "toxic_count": toxic_count,
            "tokens_checked": tokens_checked,
            "leet_detected": leet_detected,
        }

    def get_stats(self) -> dict:
        return {
            "total_words_in_table": len(self._hash_table),
            "total_messages_processed": self.total_messages,
            "total_words_filtered": self.total_filtered,
            "total_leet_patterns": len(self._leet_patterns),
        }

    def get_word_count(self) -> int:
        return len(self._hash_table)


# ============================================================
# INISIALISASI GLOBAL
# ============================================================

toxic_filter = ToxicFilterHashTable()

chat_messages: list = []
MAX_MESSAGES = 200

AVATAR_COLORS = [
    "#6366f1", "#8b5cf6", "#ec4899", "#f59e0b",
    "#10b981", "#3b82f6", "#ef4444", "#06b6d4",
]

def get_avatar_color(username: str) -> str:
    idx = sum(ord(c) for c in username) % len(AVATAR_COLORS)
    return AVATAR_COLORS[idx]


# ============================================================
# ROUTES
# ============================================================

@app.route("/")
def index():
    if "user_id" not in session:
        session["user_id"] = str(uuid.uuid4())[:8]
    return render_template("index.html")


@app.route("/api/join", methods=["POST"])
def join_chat():
    data = request.get_json()
    username = data.get("username", "").strip()
    if not username or len(username) > 20:
        return jsonify({"success": False, "error": "Username tidak valid (maks 20 karakter)"}), 400

    check = toxic_filter.filter_message(username)
    if check["is_filtered"]:
        return jsonify({"success": False, "error": "Username mengandung kata yang tidak pantas"}), 400

    session["username"] = username
    session["avatar_color"] = get_avatar_color(username)

    system_msg = _make_system_message(f"🟢 {username} bergabung ke ruangan")
    chat_messages.append(system_msg)
    _trim_messages()

    return jsonify({
        "success": True,
        "username": username,
        "avatar_color": session["avatar_color"],
        "user_id": session["user_id"],
    })


@app.route("/api/send", methods=["POST"])
def send_message():
    if "username" not in session:
        return jsonify({"success": False, "error": "Belum bergabung"}), 401

    data = request.get_json()
    text = data.get("text", "").strip()

    if not text:
        return jsonify({"success": False, "error": "Pesan kosong"}), 400
    if len(text) > 500:
        return jsonify({"success": False, "error": "Pesan terlalu panjang (maks 500 karakter)"}), 400

    # === CORE: Filter toxic + Leet-Speak Detection ===
    filter_result = toxic_filter.filter_message(text)

    msg = {
        "id": str(uuid.uuid4())[:12],
        "type": "user",
        "username": session["username"],
        "avatar_color": session["avatar_color"],
        "text": filter_result["filtered_text"],
        "timestamp": datetime.now().strftime("%H:%M"),
        "is_filtered": filter_result["is_filtered"],
        "toxic_count": filter_result["toxic_count"],
        "tokens_checked": filter_result["tokens_checked"],
        "leet_detected": filter_result["leet_detected"],
    }

    chat_messages.append(msg)
    _trim_messages()

    return jsonify({"success": True, "message": msg})


@app.route("/api/messages")
def get_messages():
    after_id = request.args.get("after_id", None)
    if after_id is None:
        msgs = chat_messages[-50:]
    else:
        idx = next((i for i, m in enumerate(chat_messages) if m.get("id") == after_id), None)
        if idx is None:
            msgs = chat_messages[-20:]
        else:
            msgs = chat_messages[idx + 1:]
    return jsonify({"messages": msgs})


@app.route("/api/stats")
def get_stats():
    stats = toxic_filter.get_stats()
    stats["total_messages_in_room"] = len(chat_messages)
    return jsonify(stats)


@app.route("/api/admin/add-word", methods=["POST"])
def admin_add_word():
    data = request.get_json()
    word = data.get("word", "").strip()
    if toxic_filter.add_word(word):
        return jsonify({"success": True, "message": f"Kata '{word}' + semua variasi leet-nya ditambahkan"})
    return jsonify({"success": False, "message": "Kata sudah ada atau tidak valid"})


@app.route("/api/admin/remove-word", methods=["POST"])
def admin_remove_word():
    data = request.get_json()
    word = data.get("word", "").strip()
    if toxic_filter.remove_word(word):
        return jsonify({"success": True, "message": f"Kata '{word}' dihapus dari Hash Table"})
    return jsonify({"success": False, "message": "Kata tidak ditemukan"})


@app.route("/api/leave", methods=["POST"])
def leave_chat():
    if "username" in session:
        username = session["username"]
        system_msg = _make_system_message(f"🔴 {username} meninggalkan ruangan")
        chat_messages.append(system_msg)
        _trim_messages()
        session.clear()
    return jsonify({"success": True})


# ============================================================
# HELPERS
# ============================================================

def _make_system_message(text: str) -> dict:
    return {
        "id": str(uuid.uuid4())[:12],
        "type": "system",
        "text": text,
        "timestamp": datetime.now().strftime("%H:%M"),
    }

def _trim_messages():
    global chat_messages
    if len(chat_messages) > MAX_MESSAGES:
        chat_messages = chat_messages[-MAX_MESSAGES:]


if __name__ == "__main__":
    print("=" * 60)
    print("  SafeChat Room — Auto Toxic Filter via Hash Table")
    print(f"  Kamus badwords dimuat: {toxic_filter.get_word_count()} kata")
    print(f"  Pola leet-speak: {len(toxic_filter._leet_patterns)} pattern regex")
    print("  Buka: http://127.0.0.1:5000")
    print("=" * 60)
    app.run(debug=True, port=5000)
