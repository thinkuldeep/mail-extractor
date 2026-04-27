#!/usr/bin/env python3
"""Read Gmail messages whose subject mentions Golive and body mentions fixed bid/capacity terms.

This script uses the Gmail API with an installed-app OAuth flow. It searches for
messages whose subject matches "Golive", then filters them in Python for bodies
that mention "FixedBid" or "Fixed Capacity" variants.

Setup:
  1. Create an OAuth client in Google Cloud Console for a Desktop app.
  2. Download it as `credentials.json` next to this script.
  3. Run the script once to authorize and create `token.json`.
"""

from __future__ import annotations

import argparse
import base64
import dataclasses
import html
import json
import os
import re
from email.utils import parsedate_to_datetime
from html.parser import HTMLParser
from pathlib import Path
from typing import Iterable, Iterator, Optional


SCOPES = ["https://www.googleapis.com/auth/gmail.readonly"]
DEFAULT_QUERY = "to:go-live@thoughtworks.com"
DEFAULT_TERMS = [
    "fixedbid",
    "fixed",
    "fixed bid",
    "fixedcapacity",
    "fixed capacity",
]


@dataclasses.dataclass
class EmailMatch:
    message_id: str
    thread_id: str
    subject: str
    sender: str
    date: str
    snippet: str
    matched_terms: list[str]


class _HTMLTextExtractor(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.parts: list[str] = []

    def handle_data(self, data: str) -> None:
        if data:
            self.parts.append(data)

    def text(self) -> str:
        return " ".join(self.parts)


def html_to_text(value: str) -> str:
    parser = _HTMLTextExtractor()
    parser.feed(value)
    return html.unescape(parser.text())


def decode_base64url(value: str) -> str:
    padded = value + "=" * (-len(value) % 4)
    return base64.urlsafe_b64decode(padded.encode("ascii")).decode("utf-8", errors="replace")


def extract_payload_text(payload: dict) -> str:
    texts: list[str] = []

    def walk(part: dict) -> None:
        mime_type = part.get("mimeType", "")
        body = part.get("body", {})

        if "parts" in part:
            for child in part["parts"]:
                walk(child)
            return

        data = body.get("data")
        if not data:
            return

        try:
            decoded = decode_base64url(data)
        except Exception:
            return

        if mime_type == "text/html":
            decoded = html_to_text(decoded)
        texts.append(decoded)

    walk(payload)
    return "\n".join(texts)


def find_terms(text: str, terms: Iterable[str]) -> list[str]:
    lowered = text.lower()
    found: list[str] = []

    for term in terms:
        if term in lowered:
            found.append(term)
    return found


def normalize_headers(headers: list[dict]) -> dict[str, str]:
    normalized: dict[str, str] = {}
    for header in headers:
        name = header.get("name", "").lower()
        value = header.get("value", "")
        if name:
            normalized[name] = value
    return normalized


def build_service():
    from google.auth.transport.requests import Request
    from google.oauth2.credentials import Credentials
    from google_auth_oauthlib.flow import InstalledAppFlow
    from googleapiclient.discovery import build

    script_dir = Path(__file__).resolve().parent
    token_path = script_dir / "token.json"
    credentials_path = script_dir / "credentials.json"

    creds = None
    if token_path.exists():
        creds = Credentials.from_authorized_user_file(str(token_path), SCOPES)

    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            creds.refresh(Request())
        else:
            if not credentials_path.exists():
                raise FileNotFoundError(
                    f"Missing OAuth client file: {credentials_path}. "
                    "Download a Desktop OAuth client from Google Cloud Console."
                )
            flow = InstalledAppFlow.from_client_secrets_file(str(credentials_path), SCOPES)
            creds = flow.run_local_server(port=0)
        token_path.write_text(creds.to_json(), encoding="utf-8")

    return build("gmail", "v1", credentials=creds)


def iter_messages(service, query: str, total_limit: int, page_size: int) -> Iterator[dict]:
    request = service.users().messages().list(userId="me", q=query, maxResults=page_size)
    emitted = 0
    while request is not None:
        response = request.execute()
        for message in response.get("messages", []):
            if emitted >= total_limit:
                return
            yield message
            emitted += 1
        request = service.users().messages().list_next(previous_request=request, previous_response=response)

def fetch_message(service, message_id: str) -> dict:
    return service.users().messages().get(userId="me", id=message_id, format="full").execute()


def message_to_match(message: dict, terms: list[str]) -> Optional[EmailMatch]:
    payload = message.get("payload", {})
    headers = normalize_headers(payload.get("headers", []))
    subject = headers.get("subject", "")
    sender = headers.get("from", "")
    date_value = headers.get("date", "")
    snippet = message.get("snippet", "")
    body_text = extract_payload_text(payload)


    if subject.lstrip().lower().startswith("re:"):
        return None

    combined_text = "\n".join([subject, snippet, body_text])

    matched_terms = find_terms(combined_text, terms)

    if not matched_terms:
        return None

    print(f"Found {matched_terms} in email : {subject}")

    if date_value:
        try:
            date_value = parsedate_to_datetime(date_value).isoformat()
        except Exception:
            pass

    return EmailMatch(
        message_id=message.get("id", ""),
        thread_id=message.get("threadId", ""),
        subject=subject,
        sender=sender,
        date=date_value,
        snippet=snippet,
        matched_terms=matched_terms,
    )


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Search Gmail for messages about Golive fixed bid / fixed capacity work."
    )
    parser.add_argument(
        "--query",
        default=DEFAULT_QUERY,
        help='Gmail search query used to narrow results first (default: "subject:Golive")',
    )
    parser.add_argument(
        "--term",
        action="append",
        dest="terms",
        help="Add a body/subject keyword to match. Can be passed multiple times.",
    )
    parser.add_argument(
        "--max-results",
        type=int,
        default=50,
        help="Maximum total Gmail messages to scan before stopping (default: 50).",
    )
    parser.add_argument(
        "--page-size",
        type=int,
        default=50,
        help="Maximum Gmail results requested per API page (default: 50).",
    )

    parser.add_argument(
        "--json",
        action="store_true",
        help="Emit matches as JSON Lines instead of human-readable text.",
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    terms = [term.lower() for term in (args.terms or DEFAULT_TERMS)]
    service = build_service()

    matches: list[EmailMatch] = []
    for item in iter_messages(service, args.query, args.max_results, args.page_size):
        message = fetch_message(service, item["id"])
        match = message_to_match(message, terms)
        if match:
            matches.append(match)

    if args.json:
        for match in matches:
            print(json.dumps(dataclasses.asdict(match), ensure_ascii=False))
    else:
        if not matches:
            print("No matching emails found.")
            return 0
        print(f"Found {len(matches)} matching email(s):")
        for match in matches:
            print("-" * 72)
            print(f"Subject: {match.subject}")
            print(f"From:    {match.sender}")
            print(f"Date:    {match.date}")
            print(f"Terms:   {', '.join(match.matched_terms)}")
            if match.snippet:
                print(f"Snippet: {match.snippet}")
            print(f"Message: {match.message_id}")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
