
import os
import mysql.connector

from flask import (
    Blueprint,
    render_template,
    request,
    redirect,
    url_for,
    flash
)

from flask_login import (
    UserMixin,
    LoginManager,
    login_user,
    logout_user,
    login_required
)

from werkzeug.security import (
    generate_password_hash,
    check_password_hash
)

from dotenv import load_dotenv

load_dotenv()


# ==========================================
# AUTHENTICATION CONFIGURATION
# ==========================================

auth = Blueprint("auth", __name__)

login_manager = LoginManager()

login_manager.login_view = "auth.login"

login_manager.login_message = "Sila log masuk terlebih dahulu."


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
# USER CLASS
# ==========================================

class User(UserMixin):

    def __init__(
        self,
        user_id,
        username,
        email,
        password_hash
    ):

        self.id = user_id
        self.username = username
        self.email = email
        self.password_hash = password_hash


# ==========================================
# LOAD USER SESSION
# ==========================================

@login_manager.user_loader
def load_user(user_id):

    conn = None
    cursor = None

    try:

        conn = get_db_connection()

        cursor = conn.cursor(dictionary=True)

        cursor.execute(
            """
            SELECT id, username, email, password_hash
            FROM users
            WHERE id = %s
            """,
            (user_id,)
        )

        user_data = cursor.fetchone()

        if user_data:

            return User(
                user_data["id"],
                user_data["username"],
                user_data["email"],
                user_data["password_hash"]
            )

        return None

    finally:

        if cursor:
            cursor.close()

        if conn and conn.is_connected():
            conn.close()


# ==========================================
# REGISTER
# ==========================================

@auth.route("/register", methods=["GET", "POST"])
def register():

    if request.method == "POST":

        username = request.form.get(
            "username",
            ""
        ).strip()

        email = request.form.get(
            "email",
            ""
        ).strip()

        password = request.form.get(
            "password",
            ""
        )

        confirm_password = request.form.get(
            "confirm_password",
            ""
        )

        # CHECK EMPTY INPUT
        if not username or not email or not password:

            flash(
                "Sila lengkapkan semua maklumat.",
                "danger"
            )

            return redirect(url_for("auth.register"))

        # CHECK PASSWORD LENGTH
        if len(password) < 8:

            flash(
                "Kata laluan mestilah sekurang-kurangnya 8 aksara.",
                "danger"
            )

            return redirect(url_for("auth.register"))

        # CHECK PASSWORD CONFIRMATION
        if password != confirm_password:

            flash(
                "Kata laluan tidak sepadan.",
                "danger"
            )

            return redirect(url_for("auth.register"))

        # HASH PASSWORD
        password_hash = generate_password_hash(password)

        conn = None
        cursor = None

        try:

            conn = get_db_connection()

            cursor = conn.cursor()

            cursor.execute(
                """
                INSERT INTO users
                (
                    username,
                    email,
                    password_hash
                )
                VALUES (%s, %s, %s)
                """,
                (
                    username,
                    email,
                    password_hash
                )
            )

            conn.commit()

            flash(
                "Pendaftaran berjaya! Sila log masuk.",
                "success"
            )

            return redirect(url_for("auth.login"))

        except mysql.connector.IntegrityError:

            if conn:
                conn.rollback()

            flash(
                "Username atau alamat emel sudah digunakan.",
                "danger"
            )

            return redirect(url_for("auth.register"))

        except mysql.connector.Error:

            if conn:
                conn.rollback()

            flash(
                "Pendaftaran gagal. Sila cuba semula.",
                "danger"
            )

            return redirect(url_for("auth.register"))

        finally:

            if cursor:
                cursor.close()

            if conn and conn.is_connected():
                conn.close()

    return render_template("register.html")


# ==========================================
# LOGIN
# ==========================================

@auth.route("/login", methods=["GET", "POST"])
def login():

    if request.method == "POST":

        # ACCEPT BOTH FORM FIELD NAMES
        # login.html uses "username"
        # Older form may use "identifier"

        identifier = (
            request.form.get("username")
            or request.form.get("identifier")
            or ""
        ).strip()

        password = request.form.get(
            "password",
            ""
        )

        if not identifier or not password:

            flash(
                "Sila masukkan username/emel dan kata laluan.",
                "danger"
            )

            return redirect(url_for("auth.login"))

        conn = None
        cursor = None

        try:

            conn = get_db_connection()

            cursor = conn.cursor(dictionary=True)

            cursor.execute(
                """
                SELECT
                    id,
                    username,
                    email,
                    password_hash
                FROM users
                WHERE username = %s
                OR email = %s
                """,
                (
                    identifier,
                    identifier
                )
            )

            user_data = cursor.fetchone()

        except mysql.connector.Error:

            flash(
                "Tidak dapat menghubungi pangkalan data. Sila cuba semula.",
                "danger"
            )

            return redirect(url_for("auth.login"))

        finally:

            if cursor:
                cursor.close()

            if conn and conn.is_connected():
                conn.close()

        # VERIFY PASSWORD
        if user_data:

            try:

                password_valid = check_password_hash(
                    user_data["password_hash"],
                    password
                )

            except (ValueError, TypeError):

                password_valid = False

            if password_valid:

                user = User(
                    user_data["id"],
                    user_data["username"],
                    user_data["email"],
                    user_data["password_hash"]
                )

                login_user(user)

                flash(
                    "Log masuk berjaya!",
                    "success"
                )

                return redirect(url_for("dashboard"))

        flash(
            "Username/email atau password tidak tepat.",
            "danger"
        )

        return redirect(url_for("auth.login"))

    return render_template("login.html")


# ==========================================
# LOGOUT
# ==========================================

@auth.route("/logout")
@login_required
def logout():

    logout_user()

    flash(
        "Anda telah log keluar.",
        "success"
    )

    return redirect(url_for("home"))
