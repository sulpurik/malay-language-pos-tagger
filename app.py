
import os
import csv
import json
import re

from io import BytesIO, StringIO
from pathlib import Path

import mysql.connector
import requests

from docx import Document
from pypdf import PdfReader
from dotenv import load_dotenv

from flask import (
    Flask,
    render_template,
    request,
    send_file,
    flash,
    session,
    redirect,
    url_for
)

from flask_login import login_required, current_user

from groq_pos import tag_text
from auth import auth, login_manager
from api_security import encrypt_api_key, decrypt_api_key
from ai_providers import (
    get_provider_models,
    test_provider_connection
)


# ==========================================
# ENVIRONMENT AND FLASK CONFIGURATION
# ==========================================

load_dotenv()

app = Flask(__name__)

app.config["SECRET_KEY"] = os.getenv("SECRET_KEY")

if not app.config["SECRET_KEY"]:
    raise RuntimeError("SECRET_KEY tidak dijumpai dalam .env")

login_manager.init_app(app)
app.register_blueprint(auth)

MAX_WORDS = 500

ALLOWED_EXTENSIONS = {
    ".txt",
    ".docx",
    ".pdf"
}

ALLOWED_PROVIDERS = {
    "openai",
    "gemini",
    "groq",
    "openrouter",
    "custom"
}


# ==========================================
# DATABASE CONNECTION
# ==========================================

def get_db_connection():

    return mysql.connector.connect(
        host=os.getenv("MYSQL_HOST", "localhost"),
        port=int(os.getenv("MYSQL_PORT", 3306)),
        user=os.getenv("MYSQL_USER"),
        password=os.getenv("MYSQL_PASSWORD"),
        database=os.getenv(
            "MYSQL_DATABASE",
            "malay_pos_tagger"
        )
    )


# ==========================================
# NORMALIZE POS TAGS
# ==========================================

def normalize_pos_tag(pos):

    if not pos:
        return "TIDAK_SAH"

    normalized = str(pos).strip().upper()

    # Kata Nama
    noun_tags = {
        "KN",
        "KNA",
        "KNAK",
        "KNAA",
        "KNTER",
        "KATA NAMA",
        "KATA NAMA AM",
        "KATA NAMA AM KONKRIT",
        "KATA NAMA AM KONKRET",
        "KATA NAMA AM ABSTRAK",
        "KATA NAMA TERBITAN"
    }

    # Kata Nama Khas
    proper_noun_tags = {
        "KNK",
        "KATA NAMA KHAS"
    }

    # Kata Kerja
    verb_tags = {
        "KK",
        "KATA KERJA"
    }

    # Kata Adjektif
    adjective_tags = {
        "KA",
        "KATA ADJEKTIF"
    }

    # Kata Adverba
    adverb_tags = {
        "KADV",
        "KATA ADVERBA"
    }

    # Kata Ganti Nama
    pronoun_tags = {
        "KGN",
        "KGN1",
        "KGN2",
        "KGN3",
        "KGNT",
        "KATA GANTI NAMA",
        "KATA GANTI NAMA DIRI",
        "KATA GANTI NAMA DIRI PERTAMA",
        "KATA GANTI NAMA DIRI KEDUA",
        "KATA GANTI NAMA DIRI KETIGA",
        "KATA GANTI NAMA TUNJUK",
        "KATA GANTI NAMA TANYA"
    }

    # Kata Sendi Nama
    preposition_tags = {
        "KS",
        "KATA SENDI",
        "KATA SENDI NAMA"
    }

    # Kata Hubung
    conjunction_tags = {
        "KH",
        "KATA HUBUNG"
    }

    # Kata Bilangan
    numeral_tags = {
        "KBIL",
        "KATA BILANGAN"
    }

    # Kata Penjodoh Bilangan
    classifier_tags = {
        "KP",
        "KATA PENJODOH BILANGAN"
    }

    # Kata Penentu
    determiner_tags = {
        "KPen",
        "KPEN",
        "KATA PENENTU"
    }

    # Kata Bantu
    auxiliary_tags = {
        "KB",
        "KATA BANTU"
    }

    # Kata Pemeri
    copula_tags = {
        "KPEM",
        "KPEMERI",
        "KATA PEMERI"
    }

    # Kata Penegas
    emphasis_tags = {
        "KATA PENEGAS",
        "KPenegas"
    }

    # Kata Penguat
    intensifier_tags = {
        "KPENGUAT",
        "KATA PENGUAT"
    }

    # Kata Nafi
    negation_tags = {
        "KNAF",
        "KATA NAFI"
    }

    # Kata Pembenar
    confirmation_tags = {
        "KATA PEMBENAR"
    }

    # Kata Seru
    exclamation_tags = {
        "KATA SERU"
    }

    # Kata Tanya
    question_tags = {
        "KATA TANYA"
    }

    # Kata Perintah
    command_tags = {
        "KATA PERINTAH"
    }

    # Kata Arah
    direction_tags = {
        "KATA ARAH"
    }

    # Kata Ganda
    reduplication_tags = {
        "KG",
        "KATA GANDA",
        "KATA ULANG"
    }

    # Tanda baca
    punctuation_tags = {
        "TB",
        "TANDA BACA",
        "PUNCT"
    }

    if normalized in noun_tags:
        return "KN"

    if normalized in proper_noun_tags:
        return "KNK"

    if normalized in verb_tags:
        return "KK"

    if normalized in adjective_tags:
        return "KA"

    if normalized in adverb_tags:
        return "KAdv"

    if normalized in pronoun_tags:
        return "KGN"

    if normalized in preposition_tags:
        return "KS"

    if normalized in conjunction_tags:
        return "KH"

    if normalized in numeral_tags:
        return "KBil"

    if normalized in classifier_tags:
        return "KP"

    if normalized in determiner_tags:
        return "KPen"

    if normalized in auxiliary_tags:
        return "KB"

    if normalized in copula_tags:
        return "KPem"

    if normalized in emphasis_tags:
        return "KPenegas"

    if normalized in intensifier_tags:
        return "KPenguat"

    if normalized in negation_tags:
        return "KNaf"

    if normalized in confirmation_tags:
        return "KPembenar"

    if normalized in exclamation_tags:
        return "KSeru"

    if normalized in question_tags:
        return "KTanya"

    if normalized in command_tags:
        return "KPerintah"

    if normalized in direction_tags:
        return "KArah"

    if normalized in reduplication_tags:
        return "KG"

    if normalized in punctuation_tags:
        return "TB"

    # Kekalkan label asal jika belum mempunyai pemetaan.
    # Jangan tukarkan secara automatik kepada LAIN.
    return str(pos).strip()


# ==========================================
# LIMIT TEXT TO 500 WORDS
# ==========================================

def limit_text_words(text):

    words = text.split()

    if len(words) > MAX_WORDS:
        return " ".join(words[:MAX_WORDS]), True

    return text, False


# ==========================================
# EXTRACT TEXT FROM UPLOADED FILE
# ==========================================

def extract_uploaded_text(uploaded_file):

    filename = uploaded_file.filename or ""
    extension = Path(filename).suffix.lower()

    if extension not in ALLOWED_EXTENSIONS:
        raise ValueError(
            "Format fail tidak disokong. "
            "Sila muat naik TXT, DOCX atau PDF."
        )

    file_bytes = uploaded_file.read()

    if not file_bytes:
        raise ValueError("Fail yang dimuat naik kosong.")

    if extension == ".txt":

        text = file_bytes.decode(
            "utf-8-sig",
            errors="replace"
        )

    elif extension == ".docx":

        document = Document(BytesIO(file_bytes))

        paragraphs = [
            paragraph.text
            for paragraph in document.paragraphs
            if paragraph.text.strip()
        ]

        text = "\n".join(paragraphs)

        for table in document.tables:

            for row in table.rows:

                row_text = "\t".join(
                    cell.text.strip()
                    for cell in row.cells
                )

                if row_text.strip():
                    text += "\n" + row_text

    else:

        reader = PdfReader(BytesIO(file_bytes))

        if reader.is_encrypted:
            raise ValueError("PDF dilindungi kata laluan.")

        pages_text = [
            page.extract_text() or ""
            for page in reader.pages
        ]

        text = "\n".join(pages_text)

        if not text.strip():
            raise ValueError(
                "Tiada teks dapat diekstrak daripada PDF. "
                "OCR diperlukan jika PDF ialah imbasan gambar."
            )

    text = text.strip()

    if not text:
        raise ValueError("Tiada teks dijumpai dalam fail.")

    return text


# ==========================================
# GET USER API CONFIGURATION
# ==========================================

def get_user_api_config():

    if not current_user.is_authenticated:
        return None

    provider = session.get("connected_provider")

    if not provider:
        return None

    conn = None
    cursor = None

    try:

        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)

        cursor.execute(
            """
            SELECT
                provider,
                model,
                encrypted_api_key,
                base_url
            FROM user_api_configs
            WHERE user_id = %s
            AND provider = %s
            """,
            (
                current_user.id,
                provider
            )
        )

        config = cursor.fetchone()

        if not config:
            return None

        config["api_key"] = decrypt_api_key(
            config["encrypted_api_key"]
        )

        return config

    finally:

        if cursor:
            cursor.close()

        if conn and conn.is_connected():
            conn.close()


# ==========================================
# CLEAN AI JSON RESPONSE
# ==========================================

def clean_ai_json(ai_text):

    ai_text = ai_text.strip()

    ai_text = re.sub(
        r"^```(?:json)?\s*",
        "",
        ai_text,
        flags=re.IGNORECASE
    )

    ai_text = re.sub(
        r"\s*```$",
        "",
        ai_text
    ).strip()

    return ai_text


# ==========================================
# PERSONAL AI PROVIDER TAGGING
# ==========================================

def tag_with_personal_provider(text, config):

    provider = config["provider"]
    model = config["model"]
    api_key = config["api_key"]
    base_url = config.get("base_url")

    headers = {
        "Content-Type": "application/json"
    }

    prompt = """
Anda ialah sistem Malay POS Tagger.

Analisis setiap perkataan dalam teks Bahasa Melayu
berdasarkan prinsip tatabahasa Bahasa Melayu.

Gunakan kategori berikut:

- KATA NAMA
- KATA NAMA KHAS
- KATA KERJA
- KATA ADJEKTIF
- KATA ADVERBA
- KATA GANTI NAMA
- KATA SENDI NAMA
- KATA HUBUNG
- KATA BILANGAN
- KATA PENJODOH BILANGAN
- KATA PENENTU
- KATA BANTU
- KATA PEMERI
- KATA PENEGAS
- KATA PENGUAT
- KATA NAFI
- KATA PEMBENAR
- KATA SERU
- KATA TANYA
- KATA PERINTAH
- KATA ARAH
- KATA GANDA
- TANDA BACA

ARAHAN:

1. Tag setiap perkataan secara individu.
2. Kekalkan perkataan asal.
3. Jangan tinggalkan perkataan.
4. Tentukan kategori berdasarkan konteks ayat.
5. Jangan terjemahkan teks.
6. Jangan tambah penerangan.
7. Kekalkan susunan perkataan asal.
8. Perkataan berulang atau mengalami penggandaan
   seperti buku-buku, kanak-kanak dan berjalan-jalan
   hendaklah dikenal pasti sebagai KATA GANDA
   apabila sesuai berdasarkan konteks.
9. Jangan gunakan kategori LAIN.

Pulangkan data dalam format JSON berikut:

{
    "tokens": [
        {
            "word": "Ali",
            "pos": "KATA NAMA"
        },
        {
            "word": "membaca",
            "pos": "KATA KERJA"
        }
    ]
}

Pulangkan JSON sahaja.
"""

    # ======================================
    # GOOGLE GEMINI
    # ======================================

    if provider == "gemini":

        url = (
            "https://generativelanguage.googleapis.com/v1beta/"
            f"models/{model}:generateContent"
        )

        headers["x-goog-api-key"] = api_key

        payload = {
            "systemInstruction": {
                "parts": [
                    {
                        "text": prompt
                    }
                ]
            },
            "contents": [
                {
                    "parts": [
                        {
                            "text": text
                        }
                    ]
                }
            ],
            "generationConfig": {
                "temperature": 0,
                "responseMimeType": "application/json"
            }
        }

    # ======================================
    # OPENAI / GROQ / OPENROUTER / CUSTOM
    # ======================================

    else:

        if provider == "openai":

            url = "https://api.openai.com/v1/chat/completions"

        elif provider == "groq":

            url = "https://api.groq.com/openai/v1/chat/completions"

        elif provider == "openrouter":

            url = "https://openrouter.ai/api/v1/chat/completions"

        elif provider == "custom":

            if not base_url:
                raise ValueError(
                    "Custom API endpoint tidak ditetapkan."
                )

            url = base_url.strip().rstrip("/")

            if not url.endswith("/chat/completions"):
                url += "/chat/completions"

        else:

            raise ValueError("AI Provider tidak disokong.")

        headers["Authorization"] = f"Bearer {api_key}"

        payload = {
            "model": model,
            "messages": [
                {
                    "role": "system",
                    "content": prompt
                },
                {
                    "role": "user",
                    "content": text
                }
            ],
            "temperature": 0
        }

    # ======================================
    # SEND API REQUEST
    # ======================================

    try:

        response = requests.post(
            url,
            headers=headers,
            json=payload,
            timeout=60
        )

        response.raise_for_status()
        data = response.json()

    except requests.exceptions.Timeout:

        raise ValueError(
            "AI Provider mengambil masa terlalu lama "
            "untuk memberi respons."
        )

    except requests.exceptions.HTTPError:

        try:

            error_data = response.json()

            error_message = (
                error_data.get("error", {}).get("message")
                or error_data.get("message")
                or response.text[:300]
            )

        except (ValueError, AttributeError):

            error_message = response.text[:300]

        raise ValueError(
            f"API Provider gagal: {error_message}"
        )

    except requests.exceptions.RequestException:

        raise ValueError(
            "Tidak dapat menghubungi AI Provider. "
            "Semak sambungan internet atau endpoint API."
        )

    # ======================================
    # GET AI RESPONSE
    # ======================================

    try:

        if provider == "gemini":

            candidates = data.get("candidates", [])

            if not candidates:
                raise ValueError(
                    "Gemini tidak menghasilkan respons. "
                    "Semak model, API Key atau had penggunaan."
                )

            parts = (
                candidates[0]
                .get("content", {})
                .get("parts", [])
            )

            ai_text = "".join(
                part.get("text", "")
                for part in parts
                if isinstance(part, dict)
            )

        else:

            ai_text = (
                data["choices"][0]
                ["message"]["content"]
            )

    except (KeyError, IndexError, TypeError):

        raise ValueError(
            "Format respons daripada AI Provider tidak sah."
        )

    if not ai_text:
        raise ValueError("AI tidak menghasilkan teks keputusan.")

    # ======================================
    # PARSE JSON
    # ======================================

    ai_text = clean_ai_json(ai_text)

    try:

        parsed = json.loads(ai_text)

    except json.JSONDecodeError:

        raise ValueError(
            "AI menghasilkan format keputusan yang tidak sah."
        )

    if isinstance(parsed, dict):

        results = (
            parsed.get("tokens")
            or parsed.get("results")
            or []
        )

    elif isinstance(parsed, list):

        results = parsed

    else:

        results = []

    if not isinstance(results, list):
        raise ValueError("Format keputusan POS tidak sah.")

    # ======================================
    # NORMALIZE POS RESULTS
    # ======================================

    normalized_results = []

    for item in results:

        if not isinstance(item, dict):
            continue

        word = item.get("word")
        pos = item.get("pos")

        if word is not None and pos is not None:

            normalized_results.append(
                {
                    "word": str(word),
                    "pos": normalize_pos_tag(pos)
                }
            )

    if not normalized_results:

        raise ValueError(
            "AI tidak menghasilkan keputusan POS yang sah."
        )

    return normalized_results


# ==========================================
# HOME PAGE
# ==========================================

@app.route("/")
def home():

    session["tagging_mode"] = "basic"

    return render_template("index.html")


# ==========================================
# DASHBOARD
# ==========================================

@app.route("/dashboard")
@login_required
def dashboard():

    return render_template("dashboard.html")


# ==========================================
# SELECT AI PROVIDER
# ==========================================

@app.route("/select-provider", methods=["POST"])
@login_required
def select_provider():

    provider = request.form.get(
        "provider",
        ""
    ).lower().strip()

    if provider not in ALLOWED_PROVIDERS:

        flash(
            "Sila pilih AI Provider yang sah.",
            "danger"
        )

        return redirect(url_for("dashboard"))

    session["selected_provider"] = provider

    return redirect(url_for("api_config"))


# ==========================================
# API CONFIGURATION PAGE
# ==========================================

@app.route("/api-config")
@login_required
def api_config():

    provider = session.get("selected_provider")

    if provider not in ALLOWED_PROVIDERS:

        flash(
            "Sila pilih AI Provider dahulu.",
            "warning"
        )

        return redirect(url_for("dashboard"))

    models = get_provider_models(provider)

    return render_template(
        "api_config.html",
        provider=provider,
        models=models
    )


# ==========================================
# SAVE API CONFIGURATION
# ==========================================

@app.route("/save-api-config", methods=["POST"])
@login_required
def save_api_config():

    provider = session.get("selected_provider")

    if provider not in ALLOWED_PROVIDERS:

        flash(
            "Sila pilih AI Provider dahulu.",
            "warning"
        )

        return redirect(url_for("dashboard"))

    api_key = request.form.get(
        "api_key",
        ""
    ).strip()

    model = (
        request.form.get("model")
        or request.form.get("custom_model")
        or ""
    ).strip()

    base_url = request.form.get(
        "base_url",
        ""
    ).strip() or None

    if not api_key or not model:

        flash(
            "API Key dan model diperlukan.",
            "danger"
        )

        return redirect(url_for("api_config"))

    if provider != "custom":

        valid_models = [
            item["id"]
            for item in get_provider_models(provider)
        ]

        if model not in valid_models:

            flash(
                "Model yang dipilih tidak sah.",
                "danger"
            )

            return redirect(url_for("api_config"))

    if provider == "custom" and not base_url:

        flash(
            "Custom API Endpoint diperlukan.",
            "danger"
        )

        return redirect(url_for("api_config"))

    success, message = test_provider_connection(
        provider,
        api_key,
        model,
        base_url
    )

    if not success:

        flash(message, "danger")

        return redirect(url_for("api_config"))

    # Encrypt API Key
    try:

        encrypted_key = encrypt_api_key(api_key)

    except Exception:

        app.logger.exception("API key encryption failed")

        flash(
            "API Key tidak dapat dienkripsi. "
            "Semak konfigurasi FERNET_KEY.",
            "danger"
        )

        return redirect(url_for("api_config"))

    conn = None
    cursor = None

    try:

        conn = get_db_connection()
        cursor = conn.cursor()

        cursor.execute(
            """
            INSERT INTO user_api_configs
            (
                user_id,
                provider,
                model,
                encrypted_api_key,
                base_url
            )
            VALUES (%s, %s, %s, %s, %s)

            ON DUPLICATE KEY UPDATE
                model = VALUES(model),
                encrypted_api_key = VALUES(encrypted_api_key),
                base_url = VALUES(base_url),
                updated_at = CURRENT_TIMESTAMP
            """,
            (
                current_user.id,
                provider,
                model,
                encrypted_key,
                base_url
            )
        )

        conn.commit()

        session["connected_provider"] = provider
        session["tagging_mode"] = "registered"

        flash(
            "Connection successful! API configuration saved.",
            "success"
        )

        return redirect(url_for("input_page"))

    except Exception:

        if conn:
            conn.rollback()

        app.logger.exception(
            "API configuration saving failed"
        )

        flash(
            "Connection berjaya tetapi konfigurasi gagal disimpan.",
            "danger"
        )

        return redirect(url_for("api_config"))

    finally:

        if cursor:
            cursor.close()

        if conn and conn.is_connected():
            conn.close()


# ==========================================
# ABOUT PAGE
# ==========================================

@app.route("/about")
def about_page():

    return render_template("about.html")


# ==========================================
# INPUT PAGE
# ==========================================

@app.route("/input")
def input_page():

    return render_template("input.html")


# ==========================================
# PROCESSING PAGE
# ==========================================

@app.route("/processing", methods=["GET", "POST"])
def processing_page():

    if request.method == "GET":

        return render_template("processing.html")

    user_text = request.form.get(
        "user_text",
        ""
    ).strip()

    uploaded_file = request.files.get("uploaded_file")

    if uploaded_file and uploaded_file.filename:

        try:

            user_text = extract_uploaded_text(uploaded_file)

        except ValueError as error:

            return render_template(
                "input.html",
                error=str(error)
            )

        except Exception:

            app.logger.exception("File extraction failed")

            return render_template(
                "input.html",
                error="Fail tidak dapat dibaca."
            )

    if not user_text:

        return render_template(
            "input.html",
            error="Sila masukkan teks atau muat naik fail."
        )

    user_text, was_truncated = limit_text_words(user_text)

    return render_template(
        "processing.html",
        user_text=user_text,
        was_truncated=was_truncated
    )


# ==========================================
# POS TAGGING - BASIC AND REGISTERED USERS
# ==========================================

@app.route("/tagging", methods=["POST"])
def tagging():

    user_text = request.form.get(
        "user_text",
        ""
    ).strip()

    if not user_text:

        return render_template(
            "input.html",
            error="Tiada teks diterima."
        )

    user_text, was_truncated = limit_text_words(user_text)

    try:

        # REGISTERED MODE:
        # Gunakan API peribadi jika pengguna telah
        # menyimpan konfigurasi API sendiri.

        if (
            current_user.is_authenticated
            and session.get("tagging_mode") == "registered"
        ):

            config = get_user_api_config()

            if not config:

                session.pop("connected_provider", None)
                session.pop("tagging_mode", None)

                flash(
                    "Konfigurasi API tidak dijumpai. "
                    "Sila sambungkan API semula atau gunakan Mod Asas.",
                    "warning"
                )

                return redirect(url_for("dashboard"))

            results = tag_with_personal_provider(
                user_text,
                config
            )

        # BASIC MODE:
        # Gunakan Groq lalai melalui groq_pos.py.
        # Fungsi MySQL lexicon dan cache dikekalkan
        # di dalam groq_pos.py.

        else:

            results = tag_text(user_text)

        # Normalize all output tags
        for item in results:

            if isinstance(item, dict) and item.get("pos"):
                item["pos"] = normalize_pos_tag(item["pos"])

        word_limit_message = None

        if was_truncated:

            word_limit_message = (
                "Input melebihi 500 perkataan. "
                "Hanya 500 perkataan pertama diproses."
            )

        return render_template(
            "result.html",
            results=results,
            word_limit_message=word_limit_message
        )

    except Exception as error:

        app.logger.exception("POS tagging failed")

        return render_template(
            "processing.html",
            user_text=user_text,
            error=str(error)
        )


# ==========================================
# EXPORT CSV
# ==========================================

@app.route("/export-csv", methods=["POST"])
def export_csv():

    words = request.form.getlist("word")
    pos_tags = request.form.getlist("pos")

    if not words:
        return "No tagging results available to export.", 400

    if len(words) != len(pos_tags):
        return "Invalid tagging result data.", 400

    output = StringIO(newline="")
    writer = csv.writer(output)

    writer.writerow(["No.", "Word", "POS Tag"])

    for index, (word, pos) in enumerate(
        zip(words, pos_tags),
        start=1
    ):

        writer.writerow(
            [
                index,
                word,
                normalize_pos_tag(pos)
            ]
        )

    csv_bytes = BytesIO(
        output.getvalue().encode("utf-8-sig")
    )

    csv_bytes.seek(0)

    return send_file(
        csv_bytes,
        mimetype="text/csv; charset=utf-8",
        as_attachment=True,
        download_name="malay_pos_tagging_results.csv"
    )


# ==========================================
# EXPORT TXT
# ==========================================

@app.route("/export-txt", methods=["POST"])
def export_txt():

    words = request.form.getlist("word")
    pos_tags = request.form.getlist("pos")

    if not words:
        return "No tagging results available to export.", 400

    if len(words) != len(pos_tags):
        return "Invalid tagging result data.", 400

    tokens = []

    for word, pos in zip(words, pos_tags):

        tokens.append(
            f"{word}_{normalize_pos_tag(pos)}"
        )

    output = " ".join(tokens)

    txt_bytes = BytesIO(
        output.encode("utf-8-sig")
    )

    txt_bytes.seek(0)

    return send_file(
        txt_bytes,
        mimetype="text/plain; charset=utf-8",
        as_attachment=True,
        download_name="malay_pos_tagging_results.txt"
    )


# ==========================================
# RESULT PAGE
# ==========================================

@app.route("/result")
def result_page():

    return render_template(
        "result.html",
        results=[],
        word_limit_message=None
    )


# ==========================================
# RUN FLASK APPLICATION
# ==========================================

if __name__ == "__main__":

    app.run(
        host="0.0.0.0",
        port=5000,
        debug=True
    )
