
import requests


# ==========================================
# AVAILABLE AI PROVIDERS AND MODELS
# ==========================================

PROVIDER_MODELS = {

    "openai": [
        {"id": "gpt-4o-mini", "name": "GPT-4o Mini"},
        {"id": "gpt-4o", "name": "GPT-4o"}
    ],

    "gemini": [
        {
            "id": "gemini-3.5-flash-lite",
            "name": "Gemini 3.5 Flash-Lite"
        }
    ],

    "groq": [
        {"id": "llama-3.3-70b-versatile", "name": "Llama 3.3 70B"},
        {"id": "openai/gpt-oss-20b", "name": "GPT OSS 20B"}
    ],

    "openrouter": [
        {
            "id": "openrouter/free",
            "name": "Free Models Router (Auto)"
        }
    ],

    "custom": []
}


# ==========================================
# GET AVAILABLE MODELS
# ==========================================

def get_provider_models(provider):

    return PROVIDER_MODELS.get(provider, [])


# ==========================================
# TEST AI PROVIDER CONNECTION
# ==========================================

def test_provider_connection(
    provider,
    api_key,
    model,
    base_url=None
):

    if not api_key or not api_key.strip():
        return False, "API Key diperlukan."

    if not model or not model.strip():
        return False, "Sila pilih atau masukkan model AI."

    headers = {
        "Content-Type": "application/json"
    }

    # --------------------------------------
    # GEMINI - INTERACTIONS API
    # --------------------------------------

    if provider == "gemini":

        url = (
            "https://generativelanguage.googleapis.com/"
            "v1beta/interactions"
        )

        headers["x-goog-api-key"] = api_key.strip()

        payload = {
            "model": model,
            "input": "Reply with OK."
        }

    # --------------------------------------
    # OPENAI / GROQ / OPENROUTER / CUSTOM
    # --------------------------------------

    else:

        if provider == "openai":

            url = "https://api.openai.com/v1/chat/completions"

        elif provider == "groq":

            url = "https://api.groq.com/openai/v1/chat/completions"

        elif provider == "openrouter":

            url = "https://openrouter.ai/api/v1/chat/completions"

        elif provider == "custom":

            if not base_url:
                return False, "Custom API endpoint diperlukan."

            url = base_url.strip().rstrip("/")

            if not url.endswith("/chat/completions"):
                url += "/chat/completions"

        else:

            return False, "AI Provider tidak disokong."

        headers["Authorization"] = f"Bearer {api_key.strip()}"

        payload = {
            "model": model,
            "messages": [
                {
                    "role": "user",
                    "content": "Reply with OK."
                }
            ],
            "temperature": 0,
            "max_tokens": 20
        }

    # --------------------------------------
    # SEND API REQUEST
    # --------------------------------------

    try:

        response = requests.post(
            url,
            headers=headers,
            json=payload,
            timeout=60
        )

        response.raise_for_status()

        data = response.json()

        # ----------------------------------
        # CHECK GEMINI RESPONSE
        # ----------------------------------

        if provider == "gemini":

            if data.get("status") in ["failed", "incomplete"]:
                return False, (
                    "Gemini request failed: "
                    + str(data.get("error", data))
                )

            output_text = data.get("output_text")

            outputs = data.get("outputs", [])
            steps = data.get("steps", [])

            if not output_text and not outputs and not steps:
                return False, (
                    "Gemini tidak menghasilkan respons."
                )

            return True, "Gemini API connection successful!"

        # ----------------------------------
        # CHECK OPENAI-COMPATIBLE RESPONSE
        # ----------------------------------

        choices = data.get("choices", [])

        if not choices:
            return False, (
                "AI Provider tidak menghasilkan respons."
            )

        return True, (
            "Connection successful! API Key anda sah."
        )

    except requests.Timeout:

        return False, "Connection timeout. Cuba lagi."

    except requests.HTTPError:

        try:

            error_data = response.json()

            error_message = (
                error_data.get("error", {}).get("message")
                or error_data.get("message")
                or response.text[:300]
            )

        except (ValueError, AttributeError):

            error_message = response.text[:300]

        return False, (
            f"Connection failed (HTTP {response.status_code}): "
            f"{error_message}"
        )

    except requests.RequestException:

        return False, (
            "Tidak dapat menghubungi AI Provider. "
            "Semak sambungan internet atau endpoint API."
        )

    except (KeyError, TypeError, IndexError):

        return False, (
            "Format respons daripada AI Provider tidak sah."
        )
