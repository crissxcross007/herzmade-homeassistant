import hashlib
import http.client
import json
import os
from pathlib import Path
import re
import time
import relay

DATA = Path('/data')
INTERVAL = 300

def phone(value, field):
    relay.stage = field + ' (Rufnummer prüfen)'
    digits = re.sub(r'[\s-]', '', str(value))
    if digits.startswith('00'):
        digits = digits[2:]
    elif digits.startswith('+'):
        digits = digits[1:]
    elif re.fullmatch(r'01[567][0-9]{8,9}', digits):
        digits = '49' + digits[1:]
    if not re.fullmatch(r'[1-9][0-9]{6,14}', digits) or digits.startswith('490'):
        raise ValueError()
    return digits

def tick():
    relay.stage = 'Konfiguration'
    opts = json.loads((DATA / 'options.json').read_text())
    relay.token = opts.get('whapi_token','').strip()
    if not relay.token:
        raise ValueError()
    dry = opts.get('aktiv') is not True
    src = phone(opts.get('quelle', ''), 'Quelle')
    dst = phone(opts.get('ziel', ''), 'Ziel')
    relay.stage = 'Konfiguration (Quelle und Ziel müssen verschieden sein)'
    if src == dst:
        raise ValueError()
    relay.stage = 'Konfiguration'
    relay.SOURCE, relay.DEST, relay.JID = src, dst, dst+'@s.whatsapp.net'
    pair = hashlib.sha256((src+'>'+dst).encode()).hexdigest()
    mark = DATA / ('state-'+pair)
    now = int(time.time())
    def save(first,last):
        temp = mark.with_suffix('.tmp')
        temp.write_text(json.dumps([first,last]))
        os.replace(temp,mark)
    if mark.exists():
        first,previous = json.loads(mark.read_text())
    else:
        minutes = int(opts.get('nachholen_minuten',0))
        if not 0 <= minutes <= 10080:
            raise ValueError()
        first = previous = max(relay.MINIMUM,now-minutes*60)
    if not relay.MINIMUM <= first <= previous <= now:
        relay.stage = 'Uhrzeit oder Zeitstempel'
        raise ValueError()
    relay.ACTIVATION = first
    if not dry and not mark.exists():
        save(first,previous)
    relay.run(previous, dry)
    if dry:
        return 'Prüfmodus OK. Konto und beide Abrufe bestätigt. Versand ist aus.'
    relay.stage = 'Speichern des Zeitstempels'
    save(first,now)
    return 'Abgleich erfolgreich.'

def alert():
    try:
        key = json.loads((DATA / 'options.json').read_text()).get('fehler_webhook','')
        if not key:
            return
        if not re.fullmatch(r'[A-Za-z0-9_-]{24,128}',key):
            raise ValueError()
        conn = http.client.HTTPConnection('homeassistant',8123,timeout=8)
        try:
            conn.request('POST','/api/webhook/'+key,b'{}',{'Content-Type':'application/json'})
            if conn.getresponse().status//100 != 2:
                raise RuntimeError()
        finally:
            conn.close()
    except Exception:
        print('Lokaler Fehlerhinweis konnte nicht ausgelöst werden.')

def main():
    last_issue = None
    while True:
        begin = time.monotonic()
        try:
            result = tick()
            issue = ' '.join(sorted(relay.warnings))
        except Exception:
            issue = 'Fehler bei ' + relay.stage + '.'
            result = 'Neuer Versuch im nächsten Zyklus.'
        print(time.strftime('%Y-%m-%d %H:%M UTC',time.gmtime()),result)
        if issue and issue != last_issue:
            print(issue)
            alert()
        last_issue = issue
        time.sleep(max(5,INTERVAL-(time.monotonic()-begin)))

if __name__ == '__main__':
    main()
