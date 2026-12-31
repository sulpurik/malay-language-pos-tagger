
import os
from dotenv import load_dotenv
from google import genai

# Load API key daripada .env
load_dotenv()

api_key = os.getenv("GEMINI_API_KEY")

if not api_key:
    print("ERROR: GEMINI_API_KEY tidak dijumpai dalam .env")
    exit()

try:
    client = genai.Client(api_key=api_key)

    print("Sedang menguji sambungan Gemini...")

    interaction = client.interactions.create(
        model="models/gemini-4-hydrogen",
        input="Reply with OK. Connection test."
    )

    print("\nSUCCESS!")
    print("Gemini API berjaya dihubungkan.")
    print("\nResponse:")

    print(interaction.steps[-1])

except Exception as e:
    print("\nCONNECTION FAILED!")
    print("Error:", str(e))
