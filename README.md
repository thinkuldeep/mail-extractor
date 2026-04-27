# Gmail Golive Email Reader

This small Python program searches a Gmail mailbox for messages for given keywords. 

## What it does

- Uses the Gmail API with OAuth login
- Searches Gmail with `to:test@test.com`
- Scans the full message body for fixed-bid / fixed-capacity wording
- Prints matches in a readable format or as JSON Lines

## Setup

1. Create a Desktop OAuth client in [Google Cloud Console](https://console.cloud.google.com/auth/clients).
2. Create OAuth client ID - Select Application Type = Desktop App, and Name = "email-extractor"
3. Download JSON and save the file as `credentials.json` into this folder. 
4. Set python Environment
   ```shell
    python3 -m venv venv
    source venv/bin/activate
   ```
5. Install dependencies:
   ```bash
    python3 -m pip install -r requirements.txt
   ```
6Run the reader:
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
