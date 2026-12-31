import os
import re
import time
import json
import csv
import hashlib
import threading

import mysql.connector
from mysql.connector import Error
from dotenv import load_dotenv
from groq import Groq


# =====================================================
# 1. CONFIGURATION
# =====================================================

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
load_dotenv(os.path.join(BASE_DIR, ".env"))

API_KEY = os.getenv("GROQ_API_KEY")

if not API_KEY:
    raise ValueError("GROQ_API_KEY tidak dijumpai dalam .env")

client = Groq(api_key=API_KEY)

MODEL = "openai/gpt-oss-20b"

BATCH_SIZE = 20
MAX_RETRIES = 2
MAX_COMPLETION_TOKENS = 2048

# Versi baharu untuk mengelakkan cache lama digunakan.
PROMPT_VERSION = "v8"

TAGGING_LOCK = threading.Lock()


# =====================================================
# 2. MYSQL CONFIGURATION
# =====================================================

MYSQL_CONFIG = {
    "host": os.getenv("MYSQL_HOST", "localhost"),
    "port": int(os.getenv("MYSQL_PORT", "3306")),
    "user": os.getenv("MYSQL_USER", ""),
    "password": os.getenv("MYSQL_PASSWORD", ""),
    "database": os.getenv("MYSQL_DATABASE", "malay_pos_tagger"),
    "connection_timeout": 5,
}


def get_db_connection():

    if not MYSQL_CONFIG["user"]:
        raise RuntimeError(
            "MYSQL_USER tidak ditetapkan dalam .env"
        )

    return mysql.connector.connect(**MYSQL_CONFIG)


# =====================================================
# 3. VALID POS TAGS
# =====================================================

BASE_VALID_POS = {
    "KATA NAMA",
    "KATA NAMA KHAS",
    "KATA KERJA",
    "KATA ADJEKTIF",
    "KATA ADVERBA",
    "KATA GANTI NAMA DIRI PERTAMA",
    "KATA GANTI NAMA DIRI KEDUA",
    "KATA GANTI NAMA DIRI KETIGA",
    "KATA GANTI NAMA TUNJUK",
    "KATA GANTI NAMA TANYA",
    "KATA SENDI NAMA",
    "KATA HUBUNG",
    "KATA BILANGAN",
    "KATA PENJODOH BILANGAN",
    "KATA PENENTU",
    "KATA BANTU",
    "KATA PEMERI",
    "KATA NAFI",
    "KATA PENGUAT",
    "KATA PEMBENAR",
    "KATA SERU",
    "KATA TANYA",
    "KATA PERINTAH",
    "TANDA BACA",
    "KATA GANDA",
}

VALID_POS = set(BASE_VALID_POS)

VALID_MORPHOLOGY = {
    "KATA TUNGGAL",
    "KATA TERBITAN",
    "KATA GANDA",
    "KATA MAJMUK",
    "TIADA",
}


# =====================================================
# 3A. CSV LEXICON CONFIGURATION
# =====================================================

# Letakkan fail CSV dalam folder yang sama dengan groq_pos.py.


CSV_LEXICON_PATH = os.path.join(
    BASE_DIR,
    "LEXICON_BAHASA_MELAYU_FINAL_DIKEMAS_KINI_CLEAN.csv"
)



# Pemetaan kod POS kepada kategori penuh untuk pemprosesan dalaman.
CSV_POS_ALIASES = {
    "KN": "KATA NAMA",
    "KNK": "KATA NAMA KHAS",
    "KK": "KATA KERJA",
    "KA": "KATA ADJEKTIF",
    "KADV": "KATA ADVERBA",

    "KGN": "KATA GANTI NAMA DIRI KETIGA",

    "KS": "KATA SENDI NAMA",
    "KH": "KATA HUBUNG",
    "KBIL": "KATA BILANGAN",
    "KB": "KATA PENJODOH BILANGAN",

    "KPEN": "KATA PENENTU",
    "KPEM": "KATA PEMERI",
    "KNAF": "KATA NAFI",
    "KP": "KATA PENGUAT",

    "TB": "TANDA BACA",
}


CSV_MORPH_ALIASES = {
    "KT": "KATA TUNGGAL",
    "KTER": "KATA TERBITAN",
    "KG_PENUH": "KATA GANDA",
    "KG_BERENTAK": "KATA GANDA",
}


_csv_lexicon_cache = {}
_csv_lexicon_mtime = None
_csv_lexicon_lock = threading.Lock()


def normalize_lexicon_pos(value):

    value = str(value or "").strip().upper()

    value = CSV_POS_ALIASES.get(value, value)

    if value in VALID_POS:
        return value

    return None


def normalize_lexicon_morphology(
    value,
    normalized_pos=None
):

    value = str(value or "").strip().upper()

    value = CSV_MORPH_ALIASES.get(value, value)

    if (
        normalized_pos == "TANDA BACA"
        and value.startswith("TB_")
    ):
        value = "TIADA"

    if value in VALID_MORPHOLOGY:
        return value

    return None


def load_csv_lexicon():
    """
    Membaca fail CSV sebagai kamus tambahan.

    Fail akan dibaca semula apabila kandungannya berubah.

    Kolum CSV yang diperlukan:
    word, pos, morphology
    """

    global _csv_lexicon_cache
    global _csv_lexicon_mtime

    if not os.path.exists(CSV_LEXICON_PATH):

        print(
            "CSV lexicon tidak dijumpai:",
            CSV_LEXICON_PATH
        )

        return {}

    try:

        current_mtime = os.path.getmtime(
            CSV_LEXICON_PATH
        )

        with _csv_lexicon_lock:

            if (
                _csv_lexicon_mtime == current_mtime
                and _csv_lexicon_cache
            ):

                return _csv_lexicon_cache

            lexicon = {}

            with open(
                CSV_LEXICON_PATH,
                "r",
                encoding="utf-8-sig",
                newline=""
            ) as csv_file:

                reader = csv.DictReader(csv_file)

                required_columns = {
                    "word",
                    "pos",
                    "morphology"
                }

                actual_columns = {
                    str(column or "").strip().lower()
                    for column in (reader.fieldnames or [])
                }

                if not required_columns.issubset(
                    actual_columns
                ):

                    raise ValueError(
                        "CSV mesti mempunyai kolum "
                        "word, pos dan morphology."
                    )

                for row in reader:

                    normalized_row = {
                        str(key or "").strip().lower(): value
                        for key, value in row.items()
                    }

                    word = str(
                        normalized_row.get("word", "")
                    ).strip().lower()

                    if not word:
                        continue

                    pos = normalize_lexicon_pos(
                        normalized_row.get("pos")
                    )

                    morphology = normalize_lexicon_morphology(
                        normalized_row.get("morphology"),
                        pos
                    )

                    if not pos or not morphology:
                        continue

                    lexicon.setdefault(
                        word,
                        set()
                    ).add(
                        (pos, morphology)
                    )

            _csv_lexicon_cache = lexicon

            _csv_lexicon_mtime = current_mtime

            print(
                f"CSV lexicon dimuatkan: "
                f"{len(lexicon)} perkataan."
            )

            return _csv_lexicon_cache

    except (
        OSError,
        csv.Error,
        ValueError
    ) as error:

        print(
            "Ralat membaca CSV lexicon:",
            error
        )

        return {}


# =====================================================
# 3B. LOAD DATABASE POS TAGS
# =====================================================

def load_database_pos_tags():
    """
    Kekalkan senarai POS yang dibenarkan oleh sistem.
    Kategori luar seperti LAIN tidak diterima.
    """

    connection = None
    cursor = None

    try:

        connection = get_db_connection()
        cursor = connection.cursor()

        cursor.execute("""
            SELECT DISTINCT TRIM(pos)
            FROM lexicon
            WHERE pos IS NOT NULL
              AND TRIM(pos) <> ''
        """)

        database_tags = {
            str(row[0]).strip().upper()
            for row in cursor.fetchall()
            if row[0]
        }

        VALID_POS.clear()
        VALID_POS.update(BASE_VALID_POS)

        invalid_tags = database_tags - BASE_VALID_POS

        if invalid_tags:

            print(
                "Kategori POS database yang tidak dibenarkan:",
                sorted(invalid_tags)
            )

        print(
            "Kategori POS sah dimuatkan:",
            len(VALID_POS)
        )

        return True

    except Error as error:

        VALID_POS.clear()
        VALID_POS.update(BASE_VALID_POS)

        print(
            "Ralat memuatkan kategori POS:",
            error
        )

        return False

    finally:

        if cursor is not None:
            cursor.close()

        if (
            connection is not None
            and connection.is_connected()
        ):
            connection.close()


# =====================================================
# 4. TOKENIZATION
# =====================================================

def tokenize(text):
    """
    Memecahkan teks kepada token.
    Susunan perkataan dikekalkan.
    """

    if not text:
        return []

    pattern = r"[^\W_]+(?:[-'’][^\W_]+)*|[^\w\s]"

    return re.findall(
        pattern,
        text,
        flags=re.UNICODE
    )


# =====================================================
# 5. KATA GANDA - POS OVERRIDE
# =====================================================

KATA_GANDA_KHUSUS = {

    # Kata ganda penuh
    "masing-masing",
    "kanak-kanak",
    "buku-buku",
    "rumah-rumah",
    "anak-anak",
    "orang-orang",
    "budak-budak",
    "pelajar-pelajar",
    "murid-murid",
    "guru-guru",
    "kawan-kawan",
    "rakan-rakan",
    "bunga-bunga",
    "pokok-pokok",
    "buah-buah",
    "daun-daun",
    "batu-batu",
    "kereta-kereta",
    "motosikal-motosikal",
    "meja-meja",
    "kerusi-kerusi",
    "bilik-bilik",
    "sekolah-sekolah",
    "universiti-universiti",
    "kampung-kampung",
    "negeri-negeri",
    "negara-negara",
    "jalan-jalan",
    "soalan-soalan",
    "jawapan-jawapan",
    "perkataan-perkataan",
    "ayat-ayat",
    "cerita-cerita",
    "gambar-gambar",
    "surat-surat",
    "fail-fail",
    "dokumen-dokumen",
    "komputer-komputer",
    "telefon-telefon",
    "makanan-makanan",
    "minuman-minuman",
    "baju-baju",
    "kasut-kasut",
    "awan-awan",
    "bintang-bintang",
    "gunung-gunung",
    "sungai-sungai",
    "pulau-pulau",
    "hari-hari",
    "malam-malam",
    "pagi-pagi",
    "petang-petang",
    "minggu-minggu",
    "bulan-bulan",
    "tahun-tahun",
    "jenis-jenis",
    "bentuk-bentuk",
    "warna-warna",
    "perkara-perkara",
    "masalah-masalah",
    "aktiviti-aktiviti",
    "program-program",
    "lampu-lampu",
    "pinggan-pinggan",
    "cawan-cawan",
    "kuih-kuih",
    "rakan-rakannya",
    "kawan-kawannya",

    # Kata ganda separa
    "lelaki",
    "tetamu",
    "pepohon",
    "dedaun",
    "jejari",
    "bebawang",
    "kekunci",
    "rerambut",
    "lelangit",
    "gegendang",
    "tetangga",
    "sesiku",
    "dedalu",

    # Kata ganda berentak
    "sayur-mayur",
    "lauk-pauk",
    "kuih-muih",
    "warna-warni",
    "berwarna-warni",
    "gotong-royong",
    "ulang-alik",
    "mundar-mandir",
    "lintang-pukang",
    "tunggang-langgang",
    "porak-peranda",
    "compang-camping",
    "kusut-masai",
    "hiruk-pikuk",
    "hingar-bingar",
    "simpang-siur",
    "anak-pinak",
    "saudara-mara",
    "gunung-ganang",
    "bukit-bukau",
    "bolak-balik",
    "kucar-kacir",
    "cerai-berai",
    "gopoh-gapah",
    "saki-baki",
    "ramah-tamah",
    "kacau-bilau",
    "riuh-rendah",
    "gelap-gelita",
    "terang-benderang",
    "lemah-longlai",
    "remuk-redam",
    "desas-desus",
    "selok-belok",

    # Kata ganda berimbuhan
    "berjalan-jalan",
    "berlari-lari",
    "bermain-main",
    "berpusing-pusing",
    "berulang-ulang",
    "berbisik-bisik",
    "berbual-bual",
    "bercakap-cakap",
    "melambai-lambai",
    "tergigil-gigil",
    "terkial-kial",
    "terhuyung-hayang",
    "bersalam-salaman",
    "tolong-menolong",
    "bantu-membantu",
    "kejar-mengejar",
    "pukul-memukul",
    "tanya-menanya",
    "sayang-menyayangi",
    "berpura-pura",
    "berangan-angan",
    "tergesa-gesa",
    "beramai-ramai",
    "bersungguh-sungguh",
    "bersama-sama",
    "buah-buahan",
    "berkejar-kejaran",
    "bersorak-sorak",
}


def apply_kata_ganda_rules(results):
    """
    Tetapkan POS KATA GANDA bagi perkataan
    yang dikenal pasti sebagai kata ganda.
    """

    for item in results:

        word = str(
            item.get("word", "")
        ).lower().strip()

        if not word:
            continue

        if word in KATA_GANDA_KHUSUS:

            item["pos"] = "KATA GANDA"

            continue

        if re.fullmatch(
            r"([^\W_]+)-\1",
            word,
            flags=re.UNICODE
        ):

            item["pos"] = "KATA GANDA"

    return results


# =====================================================
# 6. SPLIT LONG TEXT
# =====================================================

def split_long_text(
    text,
    batch_size=BATCH_SIZE
):

    tokens = tokenize(text)

    return [
        tokens[i:i + batch_size]
        for i in range(0, len(tokens), batch_size)
    ]


# =====================================================
# 7. CSV + MYSQL LEXICON LOOKUP
# =====================================================

def lookup_lexicon(tokens):
    """
    Semak CSV dan MySQL sebagai sumber kamus.

    1. CSV dibaca sebagai kamus tambahan.
    2. MySQL lexicon dikekalkan.
    3. Padanan tunggal digunakan.
    4. Tiada padanan atau padanan bercanggah dihantar kepada Groq.
    """

    results = [None] * len(tokens)

    unresolved_indices = []

    # Tanda baca tidak memerlukan carian kamus.
    for index, word in enumerate(tokens):

        if re.fullmatch(
            r"[^\w\s]",
            word,
            flags=re.UNICODE
        ):

            results[index] = {
                "word": word,
                "pos": "TANDA BACA",
                "morphology": "TIADA"
            }

    words_to_search = {
        word.lower()
        for index, word in enumerate(tokens)
        if results[index] is None
    }

    if not words_to_search:
        return results, unresolved_indices

    lexicon_map = {}

    # -------------------------------------------------
    # SUMBER 1: CSV LEXICON
    # -------------------------------------------------

    csv_lexicon = load_csv_lexicon()

    for word in words_to_search:

        for pair in csv_lexicon.get(word, set()):

            lexicon_map.setdefault(
                word,
                set()
            ).add(pair)

    # -------------------------------------------------
    # SUMBER 2: MYSQL LEXICON
    # -------------------------------------------------

    connection = None
    cursor = None

    try:

        connection = get_db_connection()
        cursor = connection.cursor()

        placeholders = ", ".join(
            ["%s"] * len(words_to_search)
        )

        query = f"""
            SELECT word, pos, morphology
            FROM lexicon
            WHERE LOWER(word) IN ({placeholders})
        """

        cursor.execute(
            query,
            tuple(words_to_search)
        )

        rows = cursor.fetchall()

        for word, pos, morphology in rows:

            if not word:
                continue

            normalized_word = str(
                word
            ).strip().lower()

            normalized_pos = normalize_lexicon_pos(
                pos
            )

            normalized_morph = normalize_lexicon_morphology(
                morphology,
                normalized_pos
            )

            if not normalized_pos or not normalized_morph:
                continue

            lexicon_map.setdefault(
                normalized_word,
                set()
            ).add(
                (normalized_pos, normalized_morph)
            )

    except Error as error:

        print(
            "MySQL lexicon tidak dapat diakses:",
            error
        )

    finally:

        if cursor is not None:
            cursor.close()

        if (
            connection is not None
            and connection.is_connected()
        ):
            connection.close()

    # -------------------------------------------------
    # GABUNGKAN KEPUTUSAN KAMUS
    # -------------------------------------------------

    for index, word in enumerate(tokens):

        if results[index] is not None:
            continue

        matches = lexicon_map.get(
            word.lower(),
            set()
        )

        if len(matches) == 1:

            pos, morphology = next(iter(matches))

            results[index] = {
                "word": word,
                "pos": pos,
                "morphology": morphology
            }

        else:

            unresolved_indices.append(index)

    known_count = (
        len(tokens) - len(unresolved_indices)
    )

    print(
        f"Kamus CSV + MySQL mengenal pasti "
        f"{known_count} daripada {len(tokens)} token."
    )

    print(
        f"Token yang memerlukan Groq: "
        f"{len(unresolved_indices)}"
    )

    return results, unresolved_indices


# =====================================================
# 8. RULE-BASED CORRECTIONS
# =====================================================

def apply_rule_corrections(results):

    first_person = {
        "saya", "aku", "kami", "kita"
    }

    second_person = {
        "awak", "kamu", "anda", "engkau", "kau"
    }

    third_person = {
        "dia", "beliau", "mereka"
    }

    demonstrative_pronouns = {
        "ini", "itu"
    }

    verb_prefixes = (
        "me", "mem", "men", "meng", "meny",
        "ber", "ter", "di", "diper",
        "memper", "belajar", "beker"
    )

    verb_suffixes = ("kan", "i")

    for item in results:

        word = item["word"]
        lower_word = word.lower()
        pos = item["pos"]

        if re.fullmatch(
            r"[^\w\s]",
            word,
            flags=re.UNICODE
        ):

            item["pos"] = "TANDA BACA"
            item["morphology"] = "TIADA"

            continue

        if lower_word in first_person:

            item["pos"] = (
                "KATA GANTI NAMA DIRI PERTAMA"
            )

            item["morphology"] = "KATA TUNGGAL"

            continue

        if lower_word in second_person:

            item["pos"] = (
                "KATA GANTI NAMA DIRI KEDUA"
            )

            item["morphology"] = "KATA TUNGGAL"

            continue

        if lower_word in third_person:

            item["pos"] = (
                "KATA GANTI NAMA DIRI KETIGA"
            )

            item["morphology"] = "KATA TUNGGAL"

            continue

        if lower_word in demonstrative_pronouns:

            item["pos"] = "KATA GANTI NAMA TUNJUK"

            item["morphology"] = "KATA TUNGGAL"

            continue

        if pos == "KATA KERJA":

            has_prefix = any(
                lower_word.startswith(prefix)
                for prefix in verb_prefixes
            )

            has_suffix = any(
                lower_word.endswith(suffix)
                and len(lower_word) > len(suffix) + 2
                for suffix in verb_suffixes
            )

            if has_prefix or has_suffix:

                item["morphology"] = "KATA TERBITAN"

            else:

                item["morphology"] = "KATA TUNGGAL"

    return results


# =====================================================
# 9. GROQ PROMPT
# =====================================================

def create_prompt(
    tokens,
    unresolved_indices,
    database_results
):
    """
    Groq menerima keseluruhan konteks ayat,
    tetapi hanya melabel token yang belum selesai.
    """

    token_lines = []

    for index, word in enumerate(tokens):

        database_result = database_results[index]

        if database_result is None:

            status = "PERLU DITAG"

        else:

            status = (
                f"DATABASE: {database_result['pos']} | "
                f"{database_result['morphology']}"
            )

        token_lines.append(
            f"{index + 1}\t{word}\t{status}"
        )

    token_text = "\n".join(token_lines)

    unresolved_numbers = ", ".join(
        str(index + 1)
        for index in unresolved_indices
    )

    pos_list = "\n".join(sorted(VALID_POS))

    morphology_list = "\n".join(
        sorted(VALID_MORPHOLOGY)
    )

    return f"""
Anda ialah penganalisis linguistik Bahasa Melayu.

TUGAS:
Tentukan POS dan morfologi bagi token yang ditandakan
sebagai PERLU DITAG sahaja.

KONTEKS:
Gunakan keseluruhan ayat untuk memahami fungsi perkataan.

TOKEN YANG PERLU DITAG:
{unresolved_numbers}

LABEL POS YANG DIBENARKAN:
{pos_list}

LABEL MORFOLOGI YANG DIBENARKAN:
{morphology_list}

PERATURAN:

1. Hanya keluarkan keputusan untuk nombor token
   yang disenaraikan dalam TOKEN YANG PERLU DITAG.

2. Jangan ubah keputusan yang sudah ditentukan DATABASE.

3. Jangan tambah, buang atau susun semula nombor token.

4. Gunakan konteks ayat untuk menentukan kelas kata.

5. Nama orang, tempat dan organisasi boleh menjadi
   KATA NAMA KHAS berdasarkan konteks.

6. Kata kerja tanpa imbuhan menggunakan KATA TUNGGAL.

7. Kata kerja berimbuhan menggunakan KATA TERBITAN.

8. Tanda baca menggunakan TANDA BACA dan TIADA.

9. Jangan gunakan UNKNOWN atau cipta label baharu.

10. Setiap token yang diminta mesti mempunyai satu POS
    dan satu morfologi.

11. Kata ganda mesti menggunakan label KATA GANDA.

12. Perkataan "suka" dalam ayat
    "Saya suka makan nasi" ditetapkan sebagai KATA ADJEKTIF.

FORMAT OUTPUT:
NOMBOR<TAB>POS<TAB>MORFOLOGI

Gunakan TAB sebenar.
Jangan keluarkan penerangan atau markdown.

CONTOH:
3\tKATA KERJA\tKATA TUNGGAL
5\tKATA NAMA\tKATA TUNGGAL

SENARAI TOKEN DAN STATUS DATABASE:
{token_text}
"""


# =====================================================
# 10. PARSE GROQ OUTPUT
# =====================================================

def parse_output(
    content,
    tokens,
    expected_indices
):

    if not content or not expected_indices:
        return {}

    content = content.replace("<TAB>", "\t")

    content = re.sub(
        r"```(?:text|tsv)?",
        "",
        content,
        flags=re.IGNORECASE
    ).replace("```", "")

    parsed = {}

    for raw_line in content.splitlines():

        line = raw_line.strip()

        if not line:
            continue

        if "\t" in line:

            parts = [
                part.strip()
                for part in line.split("\t")
            ]

        elif "|" in line:

            parts = [
                part.strip()
                for part in line.split("|")
            ]

        else:

            continue

        if len(parts) != 3:
            continue

        if not parts[0].isdigit():
            continue

        number = int(parts[0])
        index = number - 1

        if index not in expected_indices:
            continue

        pos = parts[1].upper()
        morphology = parts[2].upper()

        if pos not in VALID_POS:
            continue

        if morphology not in VALID_MORPHOLOGY:
            continue

        parsed[index] = {
            "word": tokens[index],
            "pos": pos,
            "morphology": morphology
        }

    return parsed


# =====================================================
# 11. MYSQL CACHE
# =====================================================

def normalize_cache_text(text):

    return re.sub(
        r"\s+",
        " ",
        text
    ).strip()


def make_cache_key(text):

    cache_text = normalize_cache_text(text)

    raw_key = (
        f"{MODEL}|{PROMPT_VERSION}|{cache_text}"
    )

    return hashlib.sha256(
        raw_key.encode("utf-8")
    ).hexdigest()


def get_cached_result(text):

    connection = None
    cursor = None

    try:

        connection = get_db_connection()
        cursor = connection.cursor()

        key = make_cache_key(text)

        cursor.execute("""
            SELECT result_json
            FROM tagging_cache
            WHERE cache_key = %s
              AND model = %s
              AND prompt_version = %s
            LIMIT 1
        """, (
            key,
            MODEL,
            PROMPT_VERSION
        ))

        row = cursor.fetchone()

        if not row:
            return None

        results = json.loads(row[0])

        if not isinstance(results, list):
            return None

        expected_tokens = tokenize(text)

        cached_tokens = [
            item.get("word")
            for item in results
        ]

        if cached_tokens != expected_tokens:
            return None

        if any(
            item.get("pos") not in VALID_POS
            or item.get("morphology") not in VALID_MORPHOLOGY
            for item in results
        ):

            return None

        print("Cache MySQL: hasil ditemui.")

        return results

    except (
        Error,
        ValueError,
        TypeError,
        KeyError
    ) as error:

        print(
            "Cache MySQL tidak tersedia:",
            error
        )

        return None

    finally:

        if cursor is not None:
            cursor.close()

        if (
            connection is not None
            and connection.is_connected()
        ):
            connection.close()


def save_cached_result(text, results):

    connection = None
    cursor = None

    try:

        connection = get_db_connection()
        cursor = connection.cursor()

        key = make_cache_key(text)

        result_json = json.dumps(
            results,
            ensure_ascii=False
        )

        cursor.execute("""
            INSERT INTO tagging_cache
                (cache_key, input_text, model,
                 prompt_version, result_json)
            VALUES (%s, %s, %s, %s, %s)
            ON DUPLICATE KEY UPDATE
                result_json = VALUES(result_json),
                input_text = VALUES(input_text)
        """, (
            key,
            text,
            MODEL,
            PROMPT_VERSION,
            result_json
        ))

        connection.commit()

        print(
            "Cache MySQL: hasil berjaya disimpan."
        )

    except Error as error:

        print(
            "Hasil tidak dapat disimpan ke cache:",
            error
        )

    finally:

        if cursor is not None:
            cursor.close()

        if (
            connection is not None
            and connection.is_connected()
        ):
            connection.close()


# =====================================================
# 12. GROQ RATE LIMIT
# =====================================================

class DailyQuotaExceededError(RuntimeError):
    pass


class RateLimitExceededError(RuntimeError):
    pass


def is_daily_quota_error(message):

    message = message.lower()

    indicators = (
        "tokens per day",
        "token per day",
        "tokens/day",
        "token/day",
        "daily token",
        "daily limit",
        "tpd limit"
    )

    return any(
        indicator in message
        for indicator in indicators
    )


def wait_for_rate_limit(
    error,
    attempt
):

    message = str(error)

    match = re.search(
        r"try again in\s+([\d.]+)\s*s",
        message,
        flags=re.IGNORECASE
    )

    if match:

        seconds = min(
            float(match.group(1)) + 1,
            60
        )

    else:

        seconds = min(
            attempt * 5,
            30
        )

    print(
        f"Had sementara Groq dicapai. "
        f"Menunggu {seconds:.1f} saat..."
    )

    time.sleep(seconds)


# =====================================================
# 13. GROQ TAGGING FOR UNKNOWN / AMBIGUOUS TOKENS
# =====================================================

def tag_unknown_batch(
    tokens,
    unresolved_indices,
    database_results
):

    last_error = "Output tidak sah."

    for attempt in range(
        1,
        MAX_RETRIES + 1
    ):

        print(
            f"Groq fallback: cubaan "
            f"{attempt}/{MAX_RETRIES} "
            f"untuk {len(unresolved_indices)} token."
        )

        try:

            prompt = create_prompt(
                tokens,
                unresolved_indices,
                database_results
            )

            response = client.chat.completions.create(
                model=MODEL,
                messages=[
                    {
                        "role": "user",
                        "content": prompt
                    }
                ],
                temperature=0,
                max_completion_tokens=MAX_COMPLETION_TOKENS,
                reasoning_effort="low",
                include_reasoning=False
            )

            choice = response.choices[0]

            content = choice.message.content or ""

            parsed = parse_output(
                content,
                tokens,
                unresolved_indices
            )

            if len(parsed) == len(unresolved_indices):

                return parsed

            last_error = (
                f"Output Groq tidak lengkap: "
                f"{len(parsed)} daripada "
                f"{len(unresolved_indices)} token. "
                f"Finish reason: {choice.finish_reason}"
            )

            print(last_error)

            print(
                "Output Groq:",
                repr(content[:500])
            )

        except Exception as error:

            last_error = str(error)

            print(
                "Ralat Groq:",
                last_error
            )

            if is_daily_quota_error(last_error):

                raise DailyQuotaExceededError(
                    "Kuota harian Groq telah habis. "
                    "Terdapat perkataan yang belum dapat ditag "
                    "oleh database."
                ) from error

            is_rate_limit = (
                "429" in last_error
                or "rate_limit" in last_error.lower()
            )

            if is_rate_limit:

                if attempt < MAX_RETRIES:

                    wait_for_rate_limit(
                        error,
                        attempt
                    )

                    continue

                raise RateLimitExceededError(
                    "Had penggunaan sementara Groq dicapai: "
                    + last_error
                ) from error

        if attempt < MAX_RETRIES:

            time.sleep(attempt)

    raise RuntimeError(
        "Groq gagal memberikan keputusan lengkap: "
        + last_error
    )


# =====================================================
# 14. AUTOMATIC BATCH RECOVERY
# =====================================================

def tag_unknown_with_recovery(
    tokens,
    unresolved_indices,
    database_results
):
    """
    Jika output Groq tidak lengkap, pecahkan senarai
    token yang belum selesai kepada batch lebih kecil.
    """

    try:

        return tag_unknown_batch(
            tokens,
            unresolved_indices,
            database_results
        )

    except (
        DailyQuotaExceededError,
        RateLimitExceededError
    ):

        raise

    except RuntimeError:

        if len(unresolved_indices) <= 1:
            raise

        midpoint = len(unresolved_indices) // 2

        left_indices = unresolved_indices[:midpoint]

        right_indices = unresolved_indices[midpoint:]

        print(
            "Groq batch gagal. Pecahkan kepada "
            f"{len(left_indices)} dan "
            f"{len(right_indices)} token."
        )

        left_results = tag_unknown_with_recovery(
            tokens,
            left_indices,
            database_results
        )

        right_results = tag_unknown_with_recovery(
            tokens,
            right_indices,
            database_results
        )

        left_results.update(right_results)

        return left_results


# =====================================================
# 15. MAIN TAGGING FUNCTION
# =====================================================

def tag_text(text):
    """
    Aliran utama:

    1. Tokenization
    2. Semak cache
    3. Semak CSV dan MySQL
    4. Groq untuk token yang belum selesai sahaja
    5. Gabungkan keputusan
    6. Pembetulan kata ganda
    7. Simpan cache
    """

    if not isinstance(text, str) or not text.strip():

        raise ValueError(
            "Teks untuk tagging kosong."
        )

    tokens = tokenize(text)

    if not tokens:

        raise ValueError(
            "Tiada teks untuk diproses."
        )

    with TAGGING_LOCK:

        # Muatkan kategori POS daripada MySQL.
        load_database_pos_tags()

        # Semak cache terlebih dahulu.
        cached = get_cached_result(text)

        if cached is not None:

            print(
                "Menggunakan hasil tagging daripada cache."
            )

            cached = apply_kata_ganda_rules(cached)

            save_cached_result(
                text,
                cached
            )

            return cached

        # LANGKAH 1: CSV + MYSQL LEXICON
        database_results, unresolved_indices = lookup_lexicon(
            tokens
        )

        # LANGKAH 2: GROQ FALLBACK
        if unresolved_indices:

            print(
                f"Menghantar {len(unresolved_indices)} "
                f"token kepada Groq sahaja."
            )

            batches = [
                unresolved_indices[i:i + BATCH_SIZE]
                for i in range(
                    0,
                    len(unresolved_indices),
                    BATCH_SIZE
                )
            ]

            groq_results = {}

            for batch_number, batch in enumerate(
                batches,
                start=1
            ):

                print(
                    f"Groq fallback batch "
                    f"{batch_number}/{len(batches)}..."
                )

                batch_results = tag_unknown_with_recovery(
                    tokens,
                    batch,
                    database_results
                )

                groq_results.update(batch_results)

            # Masukkan keputusan Groq ke kedudukan asal.
            for index, result in groq_results.items():

                database_results[index] = result

        # Pastikan semua token mempunyai keputusan.
        missing = [
            tokens[index]
            for index, result in enumerate(database_results)
            if result is None
        ]

        if missing:

            raise RuntimeError(
                "Terdapat token yang belum mempunyai label: "
                + ", ".join(missing[:20])
            )

        # Gabungkan keputusan mengikut susunan asal.
        final_results = [
            result
            for result in database_results
        ]

        # Rule-based correction untuk keputusan Groq sahaja.
        if unresolved_indices:

            groq_only_results = [
                final_results[index]
                for index in unresolved_indices
            ]

            corrected_groq_results = apply_rule_corrections(
                groq_only_results
            )

            for index, result in zip(
                unresolved_indices,
                corrected_groq_results
            ):

                final_results[index] = result

        # PEMBETULAN KATA GANDA
        final_results = apply_kata_ganda_rules(
            final_results
        )

        # Simpan keputusan lengkap dalam cache.
        save_cached_result(
            text,
            final_results
        )

        database_count = (
            len(tokens) - len(unresolved_indices)
        )

        print("======================================")
        print("POS TAGGING SELESAI")
        print("Jumlah token:", len(tokens))
        print("Daripada CSV + MySQL:", database_count)
        print("Daripada Groq:", len(unresolved_indices))
        print("======================================")

        return final_results