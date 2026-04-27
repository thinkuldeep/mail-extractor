# Gmail Golive Email Reader

This small Python program searches a Gmail mailbox for messages whose subject
mentions `Golive` and whose body or snippet mentions `FixedBid` or
`Fixed Capacity`.

## What it does

- Uses the Gmail API with OAuth login
- Searches Gmail with `subject:Golive`
- Scans the full message body for fixed-bid / fixed-capacity wording
- Prints matches in a readable format or as JSON Lines

## Setup

1. Create a Desktop OAuth client in Google Cloud Console.
2. Download the client secret file as `credentials.json` into this folder.
3. Install dependencies:

```bash
python3 -m pip install -r requirements.txt
```

4. Run the reader:

```bash
python3 gmail_email_reader.py
```

The first run opens a browser for consent and writes `token.json` locally.

## Examples

Scan with a looser query:

```bash
python3 gmail_email_reader.py --query 'subject:Golive newer_than:30d'
```

Add extra keywords:

```bash
python3 gmail_email_reader.py --term fixedbid --term "fixed capacity"
```

Emit JSON:

```bash
python3 gmail_email_reader.py --json
```
