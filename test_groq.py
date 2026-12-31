import os
from dotenv import load_dotenv
from groq import Groq


# =========================================================
# 1. LOAD API KEY
# =========================================================

load_dotenv()

api_key = os.getenv("GROQ_API_KEY")

if not api_key:
    print("ERROR: GROQ_API_KEY tidak dijumpai dalam .env")
    exit()

client = Groq(api_key=api_key)


# =========================================================
# 2. TEKS UNTUK DIUJI
# =========================================================

text = "Saya dan awak tidak boleh membeli tiga buah buku yang sangat mahal itu kerana harganya tinggi."


# =========================================================
# 3. PROMPT POS TAGGING
# =========================================================

prompt = f"""
Anda ialah sistem POS Tagger Bahasa Melayu.

Tugas anda ialah menandakan SETIAP token dalam ayat berikut
berdasarkan tatabahasa Bahasa Melayu dan konteks keseluruhan ayat.

TEKS:
{text}


=========================================================
TAG POS YANG DIBENARKAN
=========================================================

Gunakan HANYA tag berikut:

KATA NAMA
KATA NAMA KHAS
KATA KERJA
KATA ADJEKTIF
KATA ADVERBA

KATA GANTI NAMA DIRI PERTAMA
KATA GANTI NAMA DIRI KEDUA
KATA GANTI NAMA DIRI KETIGA
KATA GANTI NAMA TUNJUK
KATA GANTI NAMA TANYA

KATA SENDI NAMA
KATA HUBUNG
KATA BILANGAN
KATA PENJODOH BILANGAN
KATA PENENTU
KATA BANTU
KATA PEMERI
KATA NAFI
KATA PENGUAT
KATA PEMBENAR
KATA SERU
KATA TANYA
KATA PERINTAH
TANDA BACA


=========================================================
TAG MORFOLOGI YANG DIBENARKAN
=========================================================

Gunakan HANYA:

KATA TUNGGAL
KATA TERBITAN
KATA GANDA
KATA MAJMUK


=========================================================
PERATURAN POS YANG SANGAT PENTING
=========================================================

1. "saya", "aku", "kami" dan "kita"
   = KATA GANTI NAMA DIRI PERTAMA.

2. "awak", "kamu", "anda", "engkau" dan "kau"
   = KATA GANTI NAMA DIRI KEDUA.

3. "dia", "beliau", "mereka" dan "-nya"
   = KATA GANTI NAMA DIRI KETIGA.

4. "ini" dan "itu"
   = KATA GANTI NAMA TUNJUK apabila digunakan
   untuk menunjukkan sesuatu.

5. "siapa", "apa" dan "mana"
   = KATA GANTI NAMA TANYA apabila digunakan
   untuk menggantikan orang atau benda.

6. "tidak" dan "bukan"
   = KATA NAFI apabila digunakan untuk menafikan
   sesuatu.

7. "telah", "sudah", "sedang", "akan", "masih",
   "boleh", "dapat", "mesti", "harus" dan "perlu"
   = KATA BANTU apabila digunakan untuk menerangkan
   aspek atau ragam sesuatu kata kerja.

8. Jika "boleh" hadir sebelum kata kerja, seperti:

   boleh membeli
   boleh makan
   boleh pergi

   maka "boleh" mesti ditandakan sebagai:

   KATA BANTU

9. Jika "tidak" hadir sebelum kata kerja, kata adjektif
   atau unsur yang dinafikan, "tidak" mesti ditandakan:

   KATA NAFI

10. Jika kata bilangan hadir sebelum perkataan seperti:

    buah
    orang
    ekor
    batang
    helai
    biji
    keping
    pasang

    perkataan tersebut mesti ditandakan:

    KATA PENJODOH BILANGAN

11. Contoh:

    tiga buah buku

    tiga = KATA BILANGAN
    buah = KATA PENJODOH BILANGAN
    buku = KATA NAMA

12. "dan", "atau", "tetapi", "kerana", "supaya",
    "yang" dan "jika"
    = KATA HUBUNG apabila berfungsi menghubungkan
    perkataan, frasa atau klausa.

13. "sangat", "amat", "paling", "terlalu"
    = KATA PENGUAT apabila menguatkan kata adjektif.

14. "di", "ke", "dari", "daripada", "kepada",
    "pada", "untuk" dan "dengan"
    = KATA SENDI NAMA apabila berfungsi sebagai
    kata sendi.

15. Perkataan seperti "tiga", "dua", "beberapa"
    dan "semua" boleh menjadi KATA BILANGAN
    berdasarkan konteks.


=========================================================
PERATURAN MORFOLOGI
=========================================================

1. KATA TUNGGAL:
   Kata yang tidak mengalami pengimbuhan,
   penggandaan atau pemajmukan.

   Contoh:
   buku
   rumah
   makan

2. KATA TERBITAN:
   Kata yang mengalami proses pengimbuhan.

   Contoh:
   membeli
   membaca
   pelajar
   makanan
   permainan

3. KATA GANDA:
   Kata yang mengalami penggandaan.

   Contoh:
   pelajar-pelajar
   rumah-rumah
   kanak-kanak
   bermain-main

4. KATA MAJMUK:
   Gabungan kata yang membentuk satu makna.

   Contoh:
   kereta api
   alat tulis
   taman permainan


=========================================================
PERATURAN KHUSUS MORFOLOGI
=========================================================

1. "membeli" = KATA TERBITAN
2. "membaca" = KATA TERBITAN
3. "pelajar" = KATA TERBITAN
4. "permainan" = KATA TERBITAN
5. "pelajar-pelajar" = KATA GANDA
6. "bermain-main" = KATA GANDA

Jangan tandakan sesuatu sebagai KATA TERBITAN
hanya kerana terdapat "-nya".

Contohnya:

"harganya"

boleh mempunyai POS KATA NAMA tetapi jangan
secara automatik menganggap "-nya" sebagai
proses penerbitan.


=========================================================
PERATURAN TOKEN
=========================================================

1. Kekalkan semua perkataan asal.

2. Jangan buang mana-mana perkataan.

3. Jangan tambah perkataan.

4. Jangan ubah ejaan.

5. Jangan gabungkan perkataan.

6. Tanda baca mesti dikekalkan.

7. Tanda baca mesti menjadi token berasingan.

8. Setiap token mesti mempunyai SATU POS.

9. Setiap token mesti mempunyai SATU kategori morfologi.


=========================================================
FORMAT OUTPUT
=========================================================

Untuk setiap token, gunakan:

PERKATAAN<TAB>POS<TAB>MORFOLOGI

Contoh:

Saya<TAB>KATA GANTI NAMA DIRI PERTAMA<TAB>KATA TUNGGAL
makan<TAB>KATA KERJA<TAB>KATA TUNGGAL
nasi<TAB>KATA NAMA<TAB>KATA TUNGGAL
.<TAB>TANDA BACA<TAB>KATA TUNGGAL

PENTING:

- Jangan tulis penerangan.
- Jangan tulis numbering.
- Jangan gunakan markdown.
- Jangan tulis simbol "<TAB>".
- Gunakan TAB sebenar.
- Hanya keluarkan hasil tagging.
"""


# =========================================================
# 4. HANTAR REQUEST KE GROQ
# =========================================================

response = client.chat.completions.create(
    model="openai/gpt-oss-20b",
    messages=[
        {
            "role": "user",
            "content": prompt
        }
    ],
    temperature=0
)


# =========================================================
# 5. AMBIL HASIL
# =========================================================

result = response.choices[0].message.content


# =========================================================
# 6. SEMAK JIKA OUTPUT KOSONG
# =========================================================

if not result:
    print()
    print("ERROR: Groq tidak menghasilkan output.")
    print("Finish reason:", response.choices[0].finish_reason)
    exit()


# =========================================================
# 7. KEMASKAN OUTPUT
# =========================================================

# Tukar literal <TAB> kepada TAB sebenar
result = result.replace("<TAB>", "\t")


# =========================================================
# 8. PAPARKAN HASIL
# =========================================================

print()
print("=" * 75)
print("HASIL POS TAGGING BAHASA MELAYU")
print("=" * 75)

print(result)

print("=" * 75)