import os
import hmac

def get_app_password():
    # Prefer Streamlit secrets if available
    try:
        import streamlit as st  # type: ignore
        if hasattr(st, "secrets") and "APP_PASSWORD" in st.secrets:
            return str(st.secrets["APP_PASSWORD"])
    except Exception:
        pass
    return os.environ.get("APP_PASSWORD")

def check_password(input_pw: str) -> bool:
    pw = get_app_password()
    if not pw:
        # If not configured, allow access (local dev convenience)
        return True
    # constant-time compare
    return hmac.compare_digest(str(input_pw or ""), str(pw))
