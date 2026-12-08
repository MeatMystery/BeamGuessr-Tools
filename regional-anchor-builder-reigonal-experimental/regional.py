import csv, math, random, tempfile, os
from collections import Counter
from pathlib import Path
from build_anchors import stream, classify, COUNTRY, FIELDS

def extract(path, output, country='US', state='CA', total=0, seed=137, spacing=0, weighted=False, shares=None, broad=True, log=print, cancelled=lambda:False):
    path,output=Path(path),Path(output)
    if path.resolve()==output.resolve(): raise ValueError('Input and output must differ')
    if total<0 or spacing<0: raise ValueError('Count and spacing must be nonnegative')
    country,state=country.upper().strip(),state.upper().strip()
    rows=[]; counts=Counter(); seen=set()
    with stream(path) as f:
        for i,line in enumerate(f,1):
            if i%10000==0 and cancelled(): raise InterruptedError('Cancelled')
            if i%100000==0: log(f'Scanned {i:,}; eligible {len(rows):,}')
            a=line.rstrip(b'\r\n').split(b'\t')
            if len(a)<19: continue
            try:
                cc=a[8].decode(); st=a[10].decode(); cls=a[6].decode(); code=a[7].decode()
                if country and cc!=country or state and st!=state: continue
                reg=COUNTRY.get(cc); lat,lon=float(a[4]),float(a[5]); pop=int(a[14] or 0)
                if not reg or not (-85<lat<85 and -180<=lon<=180): continue
                cat=classify(cls,code,pop)
                if broad and not cat:
                    cat={'P':'town','S':'poi','T':'nature','V':'nature','L':'nature','R':'rural'}.get(cls)
                if not cat: continue
                k=round(lat,6),round(lon,6)
                if k in seen: continue
                seen.add(k); counts[cat]+=1
                rows.append((cat,dict(region=reg,name=f'{a[1].decode("utf8",errors="replace")} ({cc}-{st}) [GN {a[0].decode()}]',lat=lat,lon=lon,source='geonames-'+cat)))
            except (ValueError,UnicodeError): continue
    log(f'Eligible unique coordinates: {len(rows):,}; {dict(counts)}')
    rng=random.Random(seed); rng.shuffle(rows)
    if weighted and total:
        shares=shares or dict(city=30,town=25,poi=15,nature=10,rural=20)
        if sum(shares.values())!=100 or min(shares.values())<0: raise ValueError('Category shares must sum to 100')
        goals={k:total*v//100 for k,v in shares.items()}; goals[max(shares,key=shares.get)]+=total-sum(goals.values())
    else: goals=None
    grid={}; selected=[]; counts=Counter()
    for cat,row in rows:
        if cancelled(): raise InterruptedError('Cancelled')
        if total and len(selected)>=total: break
        if goals is not None and counts[cat]>=goals.get(cat,0): continue
        if spacing:
            lat,lon=map(math.radians,(row['lat'],row['lon'])); r=6371008.8
            xyz=(r*math.cos(lat)*math.cos(lon),r*math.cos(lat)*math.sin(lon),r*math.sin(lat)); key=tuple(math.floor(x/spacing) for x in xyz)
            if any(sum((x-y)**2 for x,y in zip(xyz,p))<spacing**2 for dx in (-1,0,1) for dy in (-1,0,1) for dz in (-1,0,1) for p in grid.get((key[0]+dx,key[1]+dy,key[2]+dz),[])): continue
            grid.setdefault(key,[]).append(xyz)
        selected.append(row); counts[cat]+=1
    if not selected: raise ValueError('No eligible anchors found; check country/state codes')
    output.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.NamedTemporaryFile(mode='w',encoding='utf8',newline='',dir=output.parent,delete=False) as f:
        tmp=Path(f.name); w=csv.DictWriter(f,fieldnames=FIELDS); w.writeheader(); w.writerows(selected)
    try:
        if cancelled(): raise InterruptedError('Cancelled')
        os.replace(tmp,output)
    finally: tmp.unlink(missing_ok=True)
    log(f'Exported {len(selected):,} anchors: {dict(counts)}')
    if total and len(selected)<total: log('Target shortfall: eligible supply or spacing limit'); return 2
    return 0
