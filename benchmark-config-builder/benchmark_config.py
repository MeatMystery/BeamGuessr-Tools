"""Portable BGS1 configuration validation and planning (BeamGuessr 0.2.52)."""
import base64
import json
import math
import re
import struct
from pathlib import Path

INITIAL = dict(mode='data', radius=1, delay=0, drive=180, lobby=120, results=15,
               timeout=900, driveMode='random', speed=50, guessSeed=1729)
PRESETS = dict(smoke=(10,0,0,900), quick=(30,15,5,900), standard=(180,120,15,900), extended=(300,180,30,1800))
TIMINGS = ('drive','lobby','results','timeout')
CHOICES = dict(mode=('off','data','world'), radius=(1,2,3,5), delay=(0,5,15,30), driveMode=('random','stationary'))
RANGES = dict(drive=(10,1500), lobby=(0,600), results=(0,120), timeout=(60,3600), speed=(5,120), guessSeed=(1,2147483646))
TOP = dict(timingPreset='standard', repeats=1, rotate=True, gap=15, autoSave=True,
           seedPolicy='fixed', locationRng=1729, region='world', rounds=5, gameSeeds=[])
ALPHABET = 'ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789-_'
COUNTS = (1,3,5,10)

def integer(v, lo, hi):
    return type(v) is int and lo <= v <= hi

def field(k,v):
    if k in CHOICES:
        return any(type(v) is type(x) and v==x for x in CHOICES[k])
    return k in RANGES and integer(v,*RANGES[k])

def require(ok,msg):
    if not ok: raise ValueError(msg)

def coordinate(p):
    return isinstance(p,dict) and all(type(p.get(k)) in (int,float) and math.isfinite(p[k]) and abs(p[k])<=lim for k,lim in [('lat',90),('lon',180)])

def seed_rounds(code):
    """Decode supported game seed formats for structure, checksum and round count."""
    require(isinstance(code,str) and len(code)<=24000 and not re.search(r'\s',code), 'Invalid game seed text')
    try:
        if code.startswith('BG3:'):
            body,check=code[4:-3],code[-3:]
            require(bool(body) and all(c in ALPHABET for c in body), 'Invalid BG3 characters')
            crc=0xffff
            for c in body:
                crc ^= ALPHABET.index(c)<<8
                for _ in range(8): crc=((crc<<1)^(0x1021 if crc&0x8000 else 0))&0xffff
            require(check==''.join(ALPHABET[(crc<<2 >> i)&63] for i in (12,6,0)), 'Invalid BG3 checksum')
            bits=''.join(f'{ALPHABET.index(c):06b}' for c in body); pos=0
            def get(n):
                nonlocal pos
                require(pos+n<=len(bits),'Truncated BG3 seed')
                x=int(bits[pos:pos+n],2); pos+=n; return x
            require(get(3)<7,'Invalid time'); n=COUNTS[get(2)]
            require(get(5)<19,'Invalid range'); flags=get(11); get(1)
            require(get(2)<3,'Invalid cache mode'); get(2); get(2)
            raw=bool(get(1)); region=get(4)
            require(raw != bool(flags&(1<<6)), 'Invalid coordinate format')
            if region==15:
                name=''.join(chr(get(7)) for _ in range(get(7)))
                require(bool(re.fullmatch(r'[a-z0-9:-]+',name)), 'Invalid seed region')
            else: require(region<9,'Invalid seed region')
            for _ in range(n):
                if raw:
                    p={k:struct.unpack('>d',get(64).to_bytes(8,'big'))[0] for k in ('lat','lon')}
                else: p={'lat':(get(38)-90000000000)/1e9,'lon':(get(39)-180000000000)/1e9}
                require(coordinate(p),'Invalid seed coordinates')
            require(len(bits)-pos<6 and '1' not in bits[pos:], 'Trailing seed data')
            return n
        elif code.startswith(('BG1:','BG2:')):
            b=code[4:]
            if code.startswith('BG2:'):
                require(bool(re.fullmatch(r'[A-Za-z0-9_-]+',b)), 'Invalid BG2 characters')
                b=b.replace('-','+').replace('_','/')
            data=json.loads(base64.b64decode(b+'='*(-len(b)%4),validate=True))
            if code.startswith('BG1:'):
                n=data['config']['rounds']; points=data['locations']
                require(data['schema']==1 and type(n) is int and n in COUNTS and isinstance(points,list) and len(points)==n and all(map(coordinate,points)), 'Invalid BG1 structure')
            else:
                require(isinstance(data,list) and len(data)>=9,'Invalid BG2 structure')
                n=data[1]; require(type(n) is int and n in COUNTS and len(data)==9+2*n and integer(data[4],0,2047) and integer(data[5],0,1) and integer(data[6],0,2),'Invalid BG2 fields')
                require(all(coordinate(dict(lat=data[i],lon=data[i+1])) for i in range(9,len(data),2)), 'Invalid BG2 coordinates')
            return n
        raise ValueError('Expected BG1, BG2 or BG3 game seed')
    except (ValueError,TypeError,KeyError,IndexError,OverflowError,struct.error) as e:
        raise ValueError(f'Game seed rejected: {e}') from e

def compact(q): return 'BGS1:'+json.dumps(q,ensure_ascii=True,separators=(',',':'),allow_nan=False)

def validate(q):
    require(isinstance(q,dict) and not (set(q)-set(TOP)-{'schema','defaults','cases'}), 'Unknown configuration field or not an object')
    require(type(q.get('schema')) is int and q['schema']==1, 'Expected schema 1')
    out={**TOP,**q}; d=q.get('defaults',{}); cases=q.get('cases')
    require(isinstance(out['timingPreset'],str) and out['timingPreset'] in PRESETS,'Unknown timing preset')
    require(isinstance(d,dict) and all(field(k,v) for k,v in d.items()), 'Invalid shared defaults')
    require(isinstance(cases,list) and 1<=len(cases)<=15,'Provide 1-15 cases')
    for i,c in enumerate(cases,1):
        require(isinstance(c,dict) and isinstance(c.get('label'),str) and bool(re.fullmatch(r'[A-Za-z0-9 _.\-]{1,60}',c['label'])) and field('mode',c.get('mode')) and all(k=='label' or field(k,v) for k,v in c.items()), f'Invalid case {i}: check label, mode and overrides')
    require(integer(out['repeats'],1,5) and len(cases)*out['repeats']<=15,'Repeats must be 1-5; maximum 15 games')
    require(integer(out['gap'],0,600),'Between-run delay must be 0-600 seconds')
    require(type(out['rotate']) is bool and type(out['autoSave']) is bool,'Rotate and autoSave must be booleans')
    p=out['seedPolicy']; require(p in ('fixed','paired','random','listed'),'Invalid location strategy')
    require(integer(out['locationRng'],1,2147483646),'Invalid location RNG')
    region=out['region']; require(isinstance(region,str) and len(region)<=127 and bool(re.fullmatch(r'world|na|sa|eu|af|as|oc|country:[a-z0-9-]+',region)), 'Invalid region ID')
    require(type(out['rounds']) is int and out['rounds'] in COUNTS,'Rounds must be 1, 3, 5 or 10')
    codes=out['gameSeeds']; require(isinstance(codes,list),'gameSeeds must be an array')
    n=len(cases)*out['repeats']
    require((p=='fixed' and len(codes)<=1) or (p=='listed' and len(codes)==n) or (p in ('paired','random') and not codes),'Seed count does not match location strategy / planned games')
    for code in codes: seed_rounds(code)
    out['defaults']=dict(d); out['cases']=[dict(c) for c in cases]; out['gameSeeds']=list(codes)
    require(len(compact(out))<=24000,'Config exceeds the game importer 24,000 character limit')
    return out

def parse(text):
    require(len(text)<=10000000,'Input file exceeds 10 MB')
    text=text.strip(); text=text[5:].strip() if text.startswith('BGS1:') else text
    q=json.loads(text,parse_constant=lambda v: (_ for _ in ()).throw(ValueError('Invalid JSON constant '+v)))
    # Suite summary files may wrap the reusable configuration.
    if isinstance(q,dict) and 'configuration' in q and 'cases' not in q: q=q['configuration']
    return validate(q)

def resolved(q): return {**INITIAL,**dict(zip(TIMINGS,PRESETS[q['timingPreset']])),**q['defaults']}

def plan(q):
    q=validate(q); base=resolved(q); rows=[]; cases=q['cases']; policy=q['seedPolicy']; codes=q['gameSeeds']
    for r in range(q['repeats']):
        for j in range(len(cases)):
            c={**base,**cases[(j+(r if q['rotate'] else 0))%len(cases)]}; i=len(rows)
            if policy=='fixed': group='Fixed'; n=seed_rounds(codes[0]) if codes else None
            elif policy=='listed': group=f'Listed {i+1}'; n=seed_rounds(codes[i])
            else: group=f'Generated {r+1 if policy=="paired" else i+1}'; n=q['rounds']
            rows.append(dict(run=i+1,passNo=r+1,seed=group,rounds=n,case=c,dwell=None if n is None else c['lobby']+n*c['drive']+max(0,n-1)*c['results']))
    return rows

def export_texts(q):
    q=validate(q); code=compact(q); pretty=json.dumps(q,indent=2,ensure_ascii=True)+'\n'
    require(len(code)<=24000,'BGS1 code too large')
    return pretty,code

def write_pair(q,folder,name):
    require(bool(re.fullmatch(r'[A-Za-z0-9_-]{1,80}',name)), 'Use 1-80 letters, digits, underscores or hyphens for filename')
    folder=Path(folder); folder.mkdir(parents=True,exist_ok=True)
    pretty,code=export_texts(q); files=(folder/(name+'.json'),folder/(name+'.bgs1.txt'))
    require(not any(p.exists() for p in files),'A file with this name already exists; choose a new name')
    # Prefer compact JSON if pretty-printed representation exceeds importer limit.
    if len(pretty)>24000: pretty=code[5:]
    with files[0].open('x',encoding='utf-8') as f: f.write(pretty)
    try:
        with files[1].open('x',encoding='utf-8') as f: f.write(code)
    except Exception:
        files[0].unlink(); raise
    return files
