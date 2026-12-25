"""Provider-neutral Chat Completions adapter for authoring and tutoring."""
import json
import os
import socket
import ssl
from http.client import HTTPSConnection, HTTPException
from urllib.parse import urlsplit


class DraftError(Exception):
    pass


def endpoint():
    try:
        url = urlsplit(os.getenv("AI_CHAT_URL", "").strip())
        if (url.scheme != "https" or not url.hostname or not url.path
                or url.username is not None or url.query or url.fragment or url.port == 0):
            raise ValueError
        return url
    except ValueError:
        raise DraftError("AI is not configured. Set AI_CHAT_URL to the full HTTPS "
                         "chat endpoint in .env.") from None


def transport_error(error, stage):
    if isinstance(error, socket.gaierror):
        message = "DNS lookup failed. Check the provider hostname and Docker DNS."
    elif isinstance(error, ssl.SSLCertVerificationError):
        message = "TLS certificate verification failed. Check the hostname, system clock and trusted certificates."
    elif isinstance(error, ssl.SSLError):
        message = "TLS negotiation failed. Check the endpoint and network proxy."
    elif isinstance(error, TimeoutError):
        message = f"Timeout during {stage}."
    elif isinstance(error, ConnectionRefusedError):
        message = "Connection refused. Check the provider host and port."
    elif isinstance(error, (ConnectionError, HTTPException)):
        message = f"Connection interrupted during {stage}."
    else:
        message = f"Network failure during {stage} (OS code {error.errno})."
    return DraftError(message + " Retry later.")


def request_provider(body=None, token=None):
    """A HEAD probe deliberately sends neither credentials nor lesson data."""
    url = endpoint()
    stage = "connection to the AI provider"
    connection = HTTPSConnection(url.hostname, url.port, timeout=20)
    try:
        connection.connect()
        if body is None:
            stage = "the HTTPS probe"
            connection.request("HEAD", url.path)
            return connection.getresponse().status
        stage = "sending the AI request"
        connection.request("POST", url.path, body, headers={
            "Content-Type": "application/json", "Authorization": f"Bearer {token}"})
        stage = "the AI response (60 seconds)"
        connection.sock.settimeout(60)
        response = connection.getresponse()
        if response.status in (401, 403):
            raise DraftError("Provider access denied. Check the local key and model access.")
        if response.status == 429:
            raise DraftError("Provider limit reached. Try later or check your quota.")
        if response.status != 200:
            raise DraftError(f"Provider returned HTTP {response.status}. Check the endpoint and model.")
        return json.loads(response.read(65536))["choices"][0]["message"]["content"]
    except (OSError, HTTPException) as exc:
        raise transport_error(exc, stage) from None
    finally:
        connection.close()


def complete(messages, *, max_tokens=800):
    token = os.getenv("AI_API_KEY", "").strip()
    model = os.getenv("AI_MODEL", "").strip()
    if not (model and token):
        raise DraftError("AI is not configured. Set AI_MODEL and AI_API_KEY in .env.")
    body = json.dumps({"model": model, "messages": messages, "max_tokens": max_tokens})
    return request_provider(body, token)
