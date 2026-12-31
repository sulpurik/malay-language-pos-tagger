
import os
import mysql.connector
from mysql.connector import Error
from dotenv import load_dotenv

# Load environment variables
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
load_dotenv(os.path.join(BASE_DIR, ".env"))

try:
    # Connect to MySQL
    connection = mysql.connector.connect(
        host=os.getenv("MYSQL_HOST", "localhost"),
        port=int(os.getenv("MYSQL_PORT", "3306")),
        user=os.getenv("MYSQL_USER"),
        password=os.getenv("MYSQL_PASSWORD"),
        database=os.getenv("MYSQL_DATABASE", "malay_pos_tagger")
    )

    if connection.is_connected():

        print("BERJAYA: Sambungan MySQL berjaya!")
        print("Database: malay_pos_tagger")

        cursor = connection.cursor()

        # 1. Display available tables
        cursor.execute("SHOW TABLES")

        print("\nJadual yang tersedia:")

        for table in cursor.fetchall():
            print("-", table[0])

        # 2. Count lexicon records
        cursor.execute("SELECT COUNT(*) FROM lexicon")

        total = cursor.fetchone()[0]

        print("\nJumlah data lexicon:", total)

        # 3. Display first 10 lexicon records
        cursor.execute("""
            SELECT word, pos, morphology
            FROM lexicon
            ORDER BY id
            LIMIT 10
        """)

        print("\n10 Contoh Data Lexicon:")
        print("-" * 70)

        for row in cursor.fetchall():
            print(
                f"Perkataan: {row[0]} | "
                f"POS: {row[1]} | "
                f"Morfologi: {row[2]}"
            )

        print("-" * 70)
        print("\nUJIAN DATABASE SELESAI!")

        cursor.close()
        connection.close()

except Error as error:
    print("\nSambungan MySQL gagal:")
    print(error)

except Exception as error:
    print("\nRalat berlaku:")
    print(error)

finally:
    if 'connection' in locals() and connection.is_connected():
        connection.close()
