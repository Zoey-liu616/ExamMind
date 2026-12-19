"""Generate private demo passwords and separate Streamlit login settings."""
import hashlib
import secrets

if __name__ == "__main__":
    settings = []
    for user in ("teacher", "student"):
        password = secrets.token_urlsafe(24)
        print(user, password)
        digest = hashlib.sha256(password.encode()).hexdigest()
        settings.append(f'LOGIN_{user.upper()} = "{digest}"')
    print("只把下面两行放入 Secrets")
    print(*settings, sep="\n")
