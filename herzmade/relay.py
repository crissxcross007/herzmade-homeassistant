import os, json, time, re, hashlib, http.client
from datetime import datetime
from zoneinfo import ZoneInfo
from urllib.parse import urlencode

SOURCE = DEST = JID = ''
MINIMUM = 1797676307
ACTIVATION = MINIMUM
MEDIA = set('image video gif short document audio voice sticker'.split())
OK = {'sent', 'delivered', 'read', 'played'}
stage = 'Zugang'
token = ''
testing = True
warnings = set()
def warn(text):
    warnings.add(text)


def api(path, payload=None, **params):
    if testing and payload is not None:
        raise RuntimeError()
    conn = http.client.HTTPSConnection('gate.whapi.cloud', timeout=60)
    try:
        if params:
            path += '?' + urlencode(params)
        body = None if payload is None else json.dumps(payload).encode()
        conn.request('GET' if body is None else 'POST', path, body,
                     {'Authorization': 'Bearer ' + token, 'Content-Type': 'application/json'})
        response = conn.getresponse()
        if response.status // 100 != 2:
            raise RuntimeError()
        return json.load(response)
    finally:
        conn.close()

def history(start, end, target=False, chat=None):
    if chat is None:
        chat = JID
    offset, result = 0, {}
    while True:
        page = api('/messages/list' + ('/' + chat if target is not False else ''),
                   time_from=start-1, time_to=end+1, count=100, offset=offset,
                   sort='asc', normal_types='true')
        rows = page['messages']
        if not isinstance(rows, list):
            raise ValueError()
        if not rows:
            if offset < (page.get('total') or 0):
                raise RuntimeError()
            break
        before = len(result)
        for row in rows:
            result[row['id']] = row
        if before == len(result):
            raise RuntimeError()
        offset += len(rows)
        if len(rows) < 100 and offset >= (page.get('total') or 0):
            break
    return sorted((m for m in result.values() if start <= m['timestamp'] <= end
                   and (target is None or m.get('from_me') is target)), key=lambda m: m['timestamp'])

def number(v):
    found = re.fullmatch(r'\+?(\d{6,15})(?:@s\.whatsapp\.net)?', str(v))
    return found[1] if found else ''

def once(obj):
    if isinstance(obj, dict):
        return any((key.lower().replace('_','').startswith('viewonce') and bool(val))
                   or once(val) for key,val in obj.items())
    return isinstance(obj, list) and any(map(once, obj))

def kind(m):
    return 'document' if m['type']=='documentWithCaption' else m['type']

def direct(m):
    return (re.fullmatch(r'[0-9]+@(?:s\.whatsapp\.net|lid)',m.get('chat_id',''))
            and kind(m) not in {'system','action','call','story','pin'}
            and m.get('source') != 'system' and not m.get('system')
            and m.get('status')!='deleted')

def private(m):
    chat = m['chat_id']
    if chat.endswith('@s.whatsapp.net'):
        return chat == JID
    return number(m.get('phone'))==DEST or m.get('from')==JID or m.get('from')==DEST

def body_of(m):
    return (m.get('text') or m.get('link_preview') or {}).get('body','')

def quote(m):
    return (m.get('context') or {}).get('quoted_id')

def ref_of(m):
    return hashlib.sha256(m['id'].encode()).hexdigest()[:16]

def original_for(reply, inbox):
    # Only trust our own outbound marker, never the quoted preview in a reply.
    def find(mid):
        found = [x for x in inbox if x['id']==mid and x.get('from_me') is True
                 and x.get('status') in OK and x['timestamp']<=reply['timestamp']]
        if len(found)!=1:
            raise ValueError()
        return found[0]
    anchor = find(quote(reply))
    if kind(anchor) in MEDIA:
        anchor = find(quote(anchor))
    lines = body_of(anchor).split('\n')
    match = re.fullmatch(r'💌 Herzmade \[([0-9a-f]{16})/[1-9][0-9]*\]',lines[0])
    if not match or kind(anchor)!='text' or anchor.get('source') not in (None,'api'):
        raise ValueError()
    stamp = lines[3] if lines[2].startswith('https://wa.me/') else lines[2]
    dt = datetime.strptime(stamp.rsplit(' ',1)[0],'%d.%m.%Y %H:%M:%S')
    zone = ZoneInfo('Europe/Berlin')
    ts = next(int(d.timestamp()) for d in (dt.replace(tzinfo=zone,fold=i) for i in (0,1))
              if d.strftime('%d.%m.%Y %H:%M:%S %Z')==stamp)
    if not MINIMUM <= ts <= anchor['timestamp']:
        raise ValueError()
    source, = [x for x in history(ts,ts) if direct(x) and ref_of(x)==match[1]]
    if private(source) or number(source['chat_id'])==SOURCE or number(source.get('phone')) in {SOURCE,DEST} or once(source):
        raise ValueError()
    return source

def send_reply(r, inbox):
    if (kind(r) not in ('text','link_preview','reply') or once(r)
            or (r.get('context') or {}).get('forwarded') or not body_of(r).strip()):
        raise ValueError()
    original = original_for(r,inbox)
    chat, mid, body = original['chat_id'], original['id'], body_of(r)
    if not re.fullmatch(r'[A-Za-z0-9._-]+',mid):
        raise ValueError()
    def seen():
        for x in history(r['timestamp'],int(time.time())+5,True,chat):
            if body_of(x)==body and x.get('status')!='failed':
                if quote(x)==mid and x.get('status') in OK:
                    return True
                # Ambiguous delivery: do not send a second copy.
                raise RuntimeError()
        return False
    if seen():
        return
    try:
        result = api('/messages/text',dict(to=chat,quoted=mid,body=body,no_link_preview=True))
        x = result.get('message') or {}
        if (result.get('sent') is True and x.get('from_me') is True
                and x.get('status') in OK and x.get('id') and quote(x)==mid
                and body_of(x)==body and x.get('chat_id')==chat):
            return
    except Exception:
        pass
    for wait in (2,6,12):
        time.sleep(wait)
        if seen():
            return
    raise RuntimeError()


def run(previous, dry=True):
    global stage, testing
    testing = dry
    warnings.clear()
    stage = 'Zugang'
    if not token or re.search(r'\s', token):
        raise ValueError()
    stage = 'Whapi-Konto oder Verbindung'
    health = api('/health')
    user = health['user']
    if {n for n in map(number, [user.get('phone'),user.get('id')]) if n} != {SOURCE} or health['status']['text'] != 'AUTH':
        raise ValueError()
    if testing:
        stage = 'Test des Nachrichtenabrufs'
        now = int(time.time())
        for suffix in ('','/'+JID):
            result = api('/messages/list'+suffix, time_from=max(MINIMUM,now-300),
                         time_to=now, count=1, normal_types='true')
            if not isinstance(result.get('messages'),list):
                raise ValueError()
        return
    start = max(MINIMUM, ACTIVATION, previous-7200)
    stage = 'Nachrichtenabruf'
    now = int(time.time())
    items = [m for m in history(start,now) if direct(m)]
    if not items:
        return
    private_rows = history(start,now,None)
    ids = {x['id'] for x in private_rows if x.get('from_me') is False}
    replies = [m for m in items if m['id'] in ids and quote(m)
               and m['timestamp'] >= ACTIVATION and (private(m) or
               (m['chat_id'].endswith('@lid') and not number(m.get('phone'))))
               and number(m.get('phone')) in ('',DEST)]
    items = [m for m in items if m['id'] not in ids and not private(m)]
    def refresh():
        return history(start, int(time.time())+5, True)
    out = refresh()

    def ensure(path, data, matches):
        nonlocal out
        def check():
            for x in reversed(out):
                if matches(x) and x.get('status') not in ('failed','deleted'):
                    if x.get('status') not in OK:
                        raise RuntimeError()
                    return x['id']
        existing = check()
        if existing:
            return existing
        try:
            res = api('/messages/'+path, dict(data,to=JID))
            msg = res.get('message',{})
            if res.get('sent') is True and msg.get('from_me') is True and msg.get('status') in OK and matches(msg) and msg.get('id'):
                out.append(msg)
                return msg['id']
        except Exception:
            pass
        for delay in [2,6,12]:
            time.sleep(delay)
            out = refresh()
            existing = check()
            if existing:
                return existing
        raise RuntimeError()

    errors = set()
    if replies:
        stage = 'Antwortzuordnung'
        inbox = out
        for reply in replies:
            try:
                if not any(x['id']==quote(reply) for x in inbox) or any(
                        x['id']==quote(reply) and kind(x) in MEDIA for x in inbox):
                    inbox = history(MINIMUM,now,True)
                send_reply(reply,inbox)
            except ValueError:
                warn('Private Antwort nicht zuordenbar oder kein Text. Bitte manuell prüfen.')
            except Exception:
                errors.add('Antwortversand unbestätigt')
    for m in items:
        stage = 'Nachricht'
        k = kind(m)
        ref = hashlib.sha256(m['id'].encode()).hexdigest()[:16]
        who = str(m.get('from_name') or m.get('chat_name') or 'Unbekannt').replace('\n',' ')[:180]
        phone = number(m.get('phone')) or number(m['chat_id'])
        if not phone and str(m.get('from','')).endswith('@s.whatsapp.net'):
            phone = number(m.get('from'))
        if phone:
            who += ' · +'+phone+'\nhttps://wa.me/'+phone
        stamp = datetime.fromtimestamp(m['timestamp'], ZoneInfo('Europe/Berlin')).strftime('%d.%m.%Y %H:%M:%S %Z')
        content = m.get(k) or m.get('text') or {}
        blocked = once(m) or 'viewonce' in str(m.get('subtype','')).lower().replace('_','')
        body = content.get('body') or content.get('caption') or content.get('text') or ''
        if blocked:
            body = 'Einmalansicht – bitte am Herzmade-Handy prüfen.'
            warn('Einmalansicht ausgelassen.')
        elif k in MEDIA:
            body = '['+k+']\n'+body
        elif k not in ('text','link_preview','markdown','reply') or not body:
            body = 'Sonderformat – bitte am Herzmade-Handy prüfen.\n'+body
            warn('Sonderformat am Handy prüfen.')
        for index,pos in enumerate(range(0,len(body),1500),1):
            prefix = f'💌 Herzmade [{ref}/{index}]\n'
            text = prefix + who + '\n' + stamp + '\n\n' + body[pos:pos+1500]
            mid = ensure('text',dict(body=text,no_link_preview=True),
                         lambda x: (x.get('text') or x.get('link_preview') or {}).get('body','').startswith(prefix))
            if index == 1:
                anchor = mid
        if k in MEDIA and not blocked:
            stage = 'Anhang'
            media = content.get('id','')
            if not re.fullmatch(r'[a-zA-Z0-9]+-[0-9a-fA-F-]+',media):
                errors.add('Medien-ID fehlt')
                continue
            data = dict(media=media,quoted=anchor)
            tag = f'[HM-{ref}]'
            if k in ('image','video','document','gif'):
                cap = content.get('caption') or ''
                data['caption'] = tag + (' '+cap if len(cap.encode('utf-16-le'))<=1900 else '')
            if k == 'document' and content.get('file_name'):
                data['filename'] = content['file_name']
            try:
                ensure(k,data,lambda x: kind(x)==k and (
                    (x.get('context') or {}).get('quoted_id')==anchor or
                    (x.get(k) or {}).get('caption','').startswith(tag)))
            except Exception:
                errors.add('Anhang nicht bestätigt')
    if errors:
        stage = ', '.join(sorted(errors))
        raise RuntimeError()

