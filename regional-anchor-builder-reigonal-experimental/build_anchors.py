import argparse,csv,random,zipfile,math,sys
from pathlib import Path
from collections import Counter,defaultdict
from contextlib import contextmanager
ROOT=Path(__file__).resolve().parent
FIELDS=['region','name','lat','lon','source']
REGIONS={
'na':'US CA MX GL BM PM GT BZ SV HN NI CR PA AG AI AW BB BL BQ BS CU CW DM DO GD GP HT JM KN KY LC MF MQ MS PR SX TC TT VC VG VI',
'sa':'AR BO BR CL CO EC FK GF GY PE PY SR UY VE',
'eu':'AD AL AT AX BA BE BG BY CH CY CZ DE DK EE ES FI FO FR GB GG GI GR HR HU IE IM IS IT JE LI LT LU LV MC MD ME MK MT NL NO PL PT RO RS RU SE SI SJ SK SM UA VA XK',
'af':'DZ AO BJ BW BF BI CV CM CF TD KM CG CD DJ EG GQ ER SZ ET GA GM GH GN GW CI KE LS LR LY MG MW ML MR MU YT MA MZ NA NE NG RE RW SH ST SN SC SL SO ZA SS SD TZ TG TN UG ZM ZW EH',
'as':'AF AM AZ BH BD BT BN KH CN GE HK IN ID IR IQ IL JP JO KZ KW KG LA LB MO MY MV MN MM NP KP OM PK PS PH QA SA SG KR LK SY TW TJ TH TL TR TM AE UZ VN YE',
'oc':'AS AU CK FJ PF GU KI MH FM NR NC NZ NU NF MP PW PG PN WS SB TK TO TV VU WF UM'}
COUNTRY={c:r for r,cs in REGIONS.items() for c in cs.split()}
WEIGHTS=dict(na=22,eu=22,sa=14,af=14,as_=14,oc=14); WEIGHTS['as']=WEIGHTS.pop('as_')
POI=set('MUS MNMT CSTL HSTS ARCH AMTH TOWR PAL CH CTRR UNIV STDM ZOO LIBR MALL SQR BUSTN RSTN THEA MKT TMPL MSQE SHR HSP SCH AIRP HTL FRT RUIN CMTY BLDG'.split())
NATURE=set('PRK RESN RESW BTL BCH CAVE WTRF PK MT GDN VLC LK LKS SPNG CAPE PT BAY'.split())
def classify(cls,code,pop):
 if cls=='P' and code not in {'PPLQ','PPLH','PPLW','PPLX','PPLS'}:
  return 'city' if pop>=10000 or code=='PPLC' else 'town' if pop>=500 or code.startswith('PPLA') else 'rural'
 if cls=='S' and code in POI:return 'poi'
 if code in NATURE:return 'nature'
 if cls=='S' and code in {'FRM','RNCH','HUT','HUTS','STNB','CAMP','RSTP'}:return 'rural'

def coord(a):return round(float(a['lat']),4),round(float(a['lon']),4)
@contextmanager
def stream(path):
 if path.suffix.lower()=='.zip':
  with zipfile.ZipFile(path) as z:
   names=[n for n in z.namelist() if Path(n).name.lower() in {'allcountries.txt',path.stem.lower()+'.txt','us.txt'}]
   if not names: raise ValueError('ZIP must contain a GeoNames country or allCountries TXT file')
   n=names[0]
   with z.open(n) as f:yield f
 else:
  with path.open('rb') as f:yield f

def locate(folder):
 if folder.is_file():return folder
 for name in ('US.txt','US.zip','allCountries.txt','allCountries.zip'):
  matches=sorted(p for p in folder.rglob('*') if p.is_file() and p.name.lower()==name.lower())
  if matches:return matches[0]
 raise FileNotFoundError('No allCountries.zip or allCountries.txt found')

def build(path,output,total=240000,seed=137,original=ROOT/'anchors-original.csv', shares=None, weights=None, log=print, cancelled=lambda:False):
 shares=shares or dict(city=30,town=25,poi=15,nature=10,rural=20)
 weights=weights or WEIGHTS
 if sum(shares.values())!=100 or sum(weights.values())!=100 or min(shares.values())<0 or min(weights.values())<0:raise ValueError('Percentages must be nonnegative and sum to 100')
 rng=random.Random(seed); seen=set(); out=[]; base=Counter()
 with original.open(encoding='utf-8-sig',newline='') as f:
  for a in csv.DictReader(f):
   k=coord(a)
   if k in seen:continue
   seen.add(k);out.append(a);base['rural' if 'land-sample' in a['source'] else 'legacy']+=1
 # Existing named locations count toward the combined non-rural quota.
 goals={c:round(total*shares[c]/100) for c in ('city','town','poi','nature')}
 goals['poi']-=base['legacy']
 goals['rural']=total-len(out)-sum(goals.values())
 if min(goals.values())<0:raise ValueError('Target too small for bundled anchors')
 pools=defaultdict(list); counts=Counter(); scanned=0
 log(f'Reading {path}')
 with stream(path) as f:
  for scanned,line in enumerate(f,1):
   if scanned%10000==0 and cancelled():raise InterruptedError('Cancelled')
   if scanned%500000==0:log(f'{scanned:,} records scanned')
   a=line.rstrip(b'\r\n').split(b'\t')
   if len(a)<19:continue
   try:
    cc=a[8].decode('ascii'); reg=COUNTRY.get(cc); cls=a[6].decode('ascii'); code=a[7].decode('ascii'); pop=int(a[14] or 0)
    cat=classify(cls,code,pop)
    if not reg or not cat:continue
    lat,lon=float(a[4]),float(a[5]); k=(round(lat,4),round(lon,4))
    if not (-85<lat<85 and -180<=lon<=180) or k in seen:continue
   except (ValueError,UnicodeError):continue
   bucket=(cat,reg); cap=max(100,math.ceil(goals[cat]*weights[reg]/100)*3); counts[bucket]+=1; pool=pools[bucket]
   j=len(pool) if len(pool)<cap else rng.randrange(counts[bucket])
   if j>=cap:continue
   row=dict(region=reg,name=f'{a[1].decode("utf-8",errors="replace")} ({cc}) [GN {a[0].decode("ascii")}]',lat=a[4].decode('ascii'),lon=a[5].decode('ascii'),source='geonames-'+cat)
   if j==len(pool):pool.append(row)
   else:pool[j]=row
 added=Counter()
 def take(cat,reg,n):
  for row in pools[cat,reg]:
   if n<=0:break
   k=coord(row)
   if k in seen:continue
   seen.add(k);out.append(row);added[cat,reg]+=1;n-=1
 for cat,goal in goals.items():
  for reg,w in weights.items():
   rng.shuffle(pools[cat,reg]);take(cat,reg,goal*w//100)
  for reg in weights:take(cat,reg,goal-sum(added[cat,r] for r in weights))
 if cancelled():raise InterruptedError('Cancelled')
 output.parent.mkdir(parents=True,exist_ok=True); tmp=output.with_suffix('.tmp')
 with tmp.open('w',encoding='utf-8',newline='') as f:
  w=csv.DictWriter(f,fieldnames=FIELDS);w.writeheader();w.writerows(out)
 tmp.replace(output)
 log(f'Existing: {dict(base)}');log(f'Added: {dict(added)}');log(f'Regions: {dict(Counter(a["region"] for a in out))}');log(f'Output: {output} ({len(out):,} anchors; {len(out)*5:,} maximum road points)')
 if len(out)!=total:log('WARNING: category supply insufficient; target not reached.');return 2
 return 0
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('folder',nargs='?',type=Path);p.add_argument('--output',type=Path,default=ROOT/'anchors.csv');p.add_argument('--total',type=int,default=240000);p.add_argument('--seed',type=int,default=137);a=p.parse_args()
 if a.folder is None:
  import tkinter as tk
  from tkinter import filedialog
  root=tk.Tk();root.withdraw();chosen=filedialog.askdirectory(title='Select folder containing allCountries.zip or allCountries.txt');root.destroy()
  if not chosen:sys.exit(1)
  a.folder=Path(chosen)
 sys.exit(build(locate(a.folder),a.output,a.total,a.seed))
