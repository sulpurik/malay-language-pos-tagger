
import csv
import os
import unicodedata
import mysql.connector
from dotenv import load_dotenv

# ==================================================
# 1. CONFIGURATION
# ==================================================

BASE_DIR = os.path.dirname(os.path.abspath(__file__))

CSV_FILES = [
    "LEXICON_BAHASA_MELAYU_FINAL.csv"
]

load_dotenv(os.path.join(BASE_DIR, ".env"))

DB_CONFIG = {
    "host": os.getenv("MYSQL_HOST", "localhost"),
    "port": int(os.getenv("MYSQL_PORT", "3306")),
    "user": os.getenv("MYSQL_USER", "pos_tagger_app"),
    "password": os.getenv("MYSQL_PASSWORD", ""),
    "database": os.getenv("MYSQL_DATABASE", "malay_pos_tagger"),
}

# ==================================================
# 2. POS MAPPING
# ==================================================

POS_MAPPING = {

    # Kata nama
    "KN": "KN",
    "KNA": "KN",
    "KNAA": "KN",
    "KNTER": "KN",
    "KNK": "KNK",

    # Kata ganti nama
    "KGN": "KGN",
    "KGN1": "KGN1",
    "KGN2": "KGN2",
    "KGN3": "KGN3",
    "KGNT": "KGNT"
}


# ==================================================
# 3. NORMALIZATION
# ==================================================

def normalize_word(word):
    return unicodedata.normalize(
        "NFC", str(word).strip()
    ).casefold()


def normalize_pos(pos):
    pos = str(pos).strip().upper()
    return POS_MAPPING.get(pos, pos)


def normalize_morphology(morphology):
    return str(morphology).strip().upper()


# ==================================================
# 4. READ CSV
# ==================================================

def read_csv_files():

    entries = []
    seen_entries = set()

    total_read = 0
    duplicate_csv = 0
    needs_review = 0
    invalid = 0

    for filename in CSV_FILES:

        filepath = os.path.join(BASE_DIR, filename)

        if not os.path.exists(filepath):
            raise FileNotFoundError(
                f"CSV tidak dijumpai: {filename}"
            )

        print(f"Membaca: {filename}")

        with open(
            filepath,
            "r",
            encoding="utf-8-sig",
            newline=""
        ) as file:

            reader = csv.DictReader(file)

            required = [
                "word",
                "pos",
                "morphology",
                "source"
            ]

            if reader.fieldnames != required:
                raise ValueError(
                    f"Header CSV tidak betul: {filename}"
                )

            for row in reader:

                total_read += 1

                word = (row["word"] or "").strip()

                pos = normalize_pos(
                    row["pos"] or ""
                )

                morphology = normalize_morphology(
                    row["morphology"] or ""
                )

                source = (row["source"] or "").strip()

                if not word or not pos or not morphology:
                    invalid += 1
                    continue

                if "PERLU SEMAKAN" in morphology:
                    needs_review += 1
                    continue

                # Duplicate berdasarkan:
                # Perkataan + POS + Morfologi

                key = (
                    normalize_word(word),
                    pos,
                    morphology
                )

                if key in seen_entries:
                    duplicate_csv += 1
                    continue

                seen_entries.add(key)

                entries.append((
                    word,
                    pos,
                    morphology,
                    source or "BATCH_IMPORT"
                ))

    return (
        entries,
        total_read,
        duplicate_csv,
        needs_review,
        invalid
    )


# ==================================================
# 5. IMPORT INTO MYSQL
# ==================================================

def import_lexicon():

    connection = None
    cursor = None

    try:

        print("\nMEMBACA CSV...")

        (
            entries,
            total_read,
            duplicate_csv,
            needs_review,
            invalid
        ) = read_csv_files()

        print("CSV berjaya dibaca!")

        connection = mysql.connector.connect(**DB_CONFIG)

        cursor = connection.cursor()

        print("MySQL berjaya disambungkan!")
        print("\nMEMULAKAN IMPORT...")

        added = 0
        duplicate_db = 0

        for word, pos, morphology, source in entries:

            cursor.execute(
                """
                INSERT IGNORE INTO lexicon
                (word, pos, morphology, source)
                VALUES (%s, %s, %s, %s)
                """,
                (
                    word,
                    pos,
                    morphology,
                    source
                )
            )

            if cursor.rowcount == 1:
                added += 1
            else:
                duplicate_db += 1

        connection.commit()

        # Jumlah keseluruhan rekod

        cursor.execute(
            "SELECT COUNT(*) FROM lexicon"
        )

        total = cursor.fetchone()[0]

        # Statistik POS

        cursor.execute(
            """
            SELECT pos, COUNT(*)
            FROM lexicon
            GROUP BY pos
            ORDER BY pos
            """
        )

        pos_statistics = cursor.fetchall()

        print("\n====================================")
        print("          IMPORT BERJAYA")
        print("====================================")

        print(f"Jumlah CSV dibaca       : {total_read}")
        print(f"Duplicate antara CSV    : {duplicate_csv}")
        print(f"Duplicate dalam MySQL   : {duplicate_db}")
        print(f"Perlu semakan POS       : {needs_review}")
        print(f"Data tidak lengkap      : {invalid}")

        print("------------------------------------")

        print(f"Entri baharu            : {added}")
        print(f"Jumlah keseluruhan DB   : {total}")

        print("------------------------------------")
        print("STATISTIK POS DALAM DATABASE")

        for pos, count in pos_statistics:
            print(f"{pos:<15}: {count}")

        print("====================================")

    except Exception as error:

        if connection and connection.is_connected():
            connection.rollback()

        print("\nIMPORT GAGAL!")
        print(error)
        print("Transaksi dibatalkan.")

    finally:

        if cursor:
            cursor.close()

        if connection and connection.is_connected():
            connection.close()


# ==================================================
# 6. RUN
# ==================================================

if __name__ == "__main__":
    import_lexicon()
