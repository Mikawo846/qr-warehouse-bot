"""Server-only Supabase INSERT webhook. Run behind an HTTPS reverse proxy."""
import hmac
import json
import os
import sqlite3
import uuid
from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.request import Request, urlopen

def deliver(payload, send, db):
    if payload.get('type') != 'INSERT' or payload.get('table') != 'notes' or payload.get('schema') != 'public':
        raise ValueError('Unexpected event')
    record = payload.get('record') or {}
    ident = str(uuid.UUID(str(record.get('id', ''))))
    text = record.get('text')
    if not isinstance(text, str) or not text.strip() or len(text) > 4096:
        raise ValueError('Invalid note')
    db.execute('CREATE TABLE IF NOT EXISTS sent (id TEXT PRIMARY KEY, state TEXT NOT NULL)')
    try:
        db.execute('INSERT INTO sent VALUES (?, ?)', (ident, 'pending'))
        db.commit()
    except sqlite3.IntegrityError:
        return 'already_recorded'
    # An uncertain delivery stays pending for manual review, avoiding duplicate sends.
    send(text[:4000])
    db.execute('UPDATE sent SET state=? WHERE id=?', ('sent', ident))
    db.commit()
    return 'sent'

def main():
    token = os.environ['TELEGRAM_BOT_TOKEN']
    chat = os.environ['TELEGRAM_CHAT_ID']
    secret = os.environ['WEBHOOK_SECRET']
    if len(secret) < 32:
        raise ValueError('WEBHOOK_SECRET must be at least 32 characters')
    def send(text):
        data = json.dumps({'chat_id': chat, 'text': text}).encode()
        req = Request('https://api.telegram.org/bot'+token+'/sendMessage', data=data,
                      headers={'Content-Type': 'application/json'})
        with urlopen(req, timeout=15) as response:
            if not json.load(response).get('ok'):
                raise RuntimeError('Delivery failed')
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass
        def do_POST(self):
            if self.path != '/notify' or not hmac.compare_digest(self.headers.get('Authorization', ''), 'Bearer '+secret):
                self.send_error(403); return
            try:
                size = int(self.headers.get('Content-Length', '0'))
                if size < 1 or size > 65536:
                    raise ValueError('Invalid size')
                payload = json.loads(self.rfile.read(size))
                with sqlite3.connect(os.environ.get('NOTIFICATION_DB', 'notifications.sqlite3')) as db:
                    result = deliver(payload, send, db)
                self.send_response(200); self.end_headers(); self.wfile.write(result.encode())
            except Exception:
                self.send_error(503, 'Notification pending review')
    HTTPServer(('127.0.0.1', int(os.environ.get('PORT', '8090'))), Handler).serve_forever()

if __name__ == '__main__':
    main()
