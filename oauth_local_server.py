import json
import socket
import webbrowser
from google_auth_oauthlib.flow import InstalledAppFlow

# SCOPES for YouTube + Google Drive
SCOPES = [
    "https://www.googleapis.com/auth/youtube.upload",
    "https://www.googleapis.com/auth/youtube",
    "https://www.googleapis.com/auth/drive.file",
]

def run_oauth_flow():
    # Load OAuth client (same as your creds.json)
    flow = InstalledAppFlow.from_client_secrets_file(
        "credentials.json",
        scopes=SCOPES,
        redirect_uri="http://localhost:8080/"
    )

    # Create the auth URL
    auth_url, _ = flow.authorization_url(
        access_type="offline",
        prompt="consent",
        include_granted_scopes="true"
    )

    print("Open this URL in a browser:")
    print(auth_url)
    print("\nWaiting for Google redirect...")

    webbrowser.open(auth_url)

    # Start lightweight local HTTP server to catch redirect
    server = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    server.bind(("127.0.0.1", 8080))
    server.listen(1)

    client_socket, _ = server.accept()
    request = client_socket.recv(1024).decode("utf-8")

    # Extract ?code= from URL
    code = ""
    if "code=" in request:
        code = request.split("code=")[1].split("&")[0]

    # Respond in browser
    http_response = (
        "HTTP/1.1 200 OK\r\n"
        "Content-Type: text/plain\r\n\r\n"
        "You may close this tab."
    )
    client_socket.sendall(http_response.encode("utf-8"))
    client_socket.close()
    server.close()

    if not code:
        raise Exception("No authorization code received.")

    # Exchange code for tokens
    flow.fetch_token(code=code)

    # Save tokens as token.json
    creds = flow.credentials
    token_data = {
        "token": creds.token,
        "refresh_token": creds.refresh_token,
        "token_uri": creds.token_uri,
        "client_id": creds.client_id,
        "client_secret": creds.client_secret,
        "scopes": creds.scopes
    }

    with open("token.json", "w") as f:
        json.dump(token_data, f, indent=4)

    print("token.json saved successfully!")

if __name__ == "__main__":
    run_oauth_flow()
