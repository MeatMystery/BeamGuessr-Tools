"""BeamGuessr Road Collector: one-time, offline-game catalog preparation."""
import csv, hashlib, json, math, os, queue, random, sys, threading, traceback
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from collections import deque
import time
from itertools import product
import urllib.parse, urllib.request, warnings
from pathlib import Path
from datetime import datetime, timezone
import tkinter as tk
from tkinter import ttk, filedialog, messagebox

ROOT=Path(__file__).resolve().parent
REGIONS={'na':'North America','sa':'South America','eu':'Europe','af':'Africa','as':'Asia','oc':'Oceania'}
CLASSES={'trunk','primary','secondary','tertiary','unclassified','residential'}
FIELDS=['region','name','slot','lat','lon','road_class','source','feature_id','release','road_name','heading_deg','segment_start_lon','segment_start_lat','segment_end_lon','segment_end_lat','osm_way_id','retrieved_utc']
ENDPOINT='https://overpass-api.de/api/interpreter'
STAC_CATALOG='https://stac.overturemaps.org/catalog.json'

def latest_release():
    req=urllib.request.Request(STAC_CATALOG,headers={'User-Agent':'BeamGuessr-Road-Collector/1.2'})
    with urllib.request.urlopen(req,timeout=20) as resp: data=json.load(resp)
    value=data.get('latest')
    import re
    if not isinstance(value,str) or not re.fullmatch(r'\d{4}-\d{2}-\d{2}\.\d+',value):
        raise RuntimeError('Overture catalog did not return a valid latest release. Enter a current release manually.')
    return value

def resolve_release(requested, previous, emit):
    if requested.lower() not in ('auto','latest',''):return requested
    if previous and previous.get('rows') and previous.get('config',{}).get('source')=='Overture':
        release=previous['config']['release'];emit('log',f'Resuming pinned Overture release {release}.');return release
    release=latest_release();emit('log',f'Latest Overture release: {release}');return release

def load_anchors(path=ROOT/'anchors.csv'):
    with open(path,encoding='utf-8-sig',newline='') as f:
        reader=csv.DictReader(f)
        if not {'region','name','lat','lon','source'}.issubset(reader.fieldnames or []):raise ValueError('Invalid anchor CSV headers.')
        rows=list(reader)
    if not rows:raise ValueError('Anchor CSV is empty.')
    for i,a in enumerate(rows,2):
        try:
            if not (a['region'] in REGIONS and a['name'] and -85<float(a['lat'])<85 and -180<=float(a['lon'])<=180):raise ValueError()
        except (ValueError,TypeError):raise ValueError(f'Invalid anchor at CSV line {i}.') from None
    return rows

def ordered(anchors, region):
    groups={r:[a for a in anchors if a['region']==r] for r in REGIONS}
    rng=random.Random(137)
    for g in groups.values():rng.shuffle(g)
    if region!='all':return groups[region]
    return [a for _,_,a in sorted(((i/len(g),j,a) for j,g in enumerate(groups.values()) for i,a in enumerate(g)),key=lambda x:x[:2])]

def flatten(x):
    if isinstance(x,dict):
        for v in x.values():yield from flatten(v)
    elif isinstance(x,(list,tuple)):
        for v in x:yield from flatten(v)
    else:yield x

def eligible_overture(r):
    if r.get('subtype')!='road' or r.get('class') not in CLASSES or not r.get('id'):return False
    flags=set(str(x).lower() for x in flatten(r.get('road_flags')))
    if flags & {'is_bridge','is_tunnel','is_under_construction','is_link','is_abandoned','is_disused','is_covered'}:return False
    if any(isinstance(x,dict) and x.get('value') not in (0,None) for x in (r.get('level_rules') or [])):return False
    if any(str(x).lower() in {'denied','private','destination','no'} for x in flatten(r.get('access_restrictions'))):return False
    if r.get('subclass') in {'link','driveway','parking_aisle'}:return False
    return True

def eligible_osm(tags):
    if tags.get('highway') not in CLASSES:return False
    if any(tags.get(k,'no') not in ('no','false','0','') for k in ('bridge','tunnel','covered','construction','ford')):return False
    if tags.get('layer','0')!='0':return False
    if any(tags.get(k) in {'no','private','destination','customers','permit','agricultural','forestry','delivery'} for k in ('access','vehicle','motor_vehicle','motorcar')):return False
    if any(k.endswith(':conditional') and k.split(':')[0] in ('access','vehicle','motor_vehicle','motorcar') for k in tags):return False
    return True

def boxes(lat,lon,radius):
    dy=radius/111320;dx=dy/max(.05,math.cos(math.radians(lat)))
    w,e=lon-dx,lon+dx;s,n=lat-dy,lat+dy
    if w< -180:return [(w+360,s,180,n),(-180,s,e,n)]
    if e>180:return [(w,s,180,n),(-180,s,e-360,n)]
    return [(w,s,e,n)]

def overture_features(bbox,release):
    from overturemaps import record_batch_reader
    from overturemaps.core import StacIndexWarning
    from shapely import wkb
    with warnings.catch_warnings():
        warnings.simplefilter('error',StacIndexWarning)
        reader=record_batch_reader('segment',bbox=bbox,release=release or None,connect_timeout=15,request_timeout=45)
        if reader is None:raise RuntimeError('Overture returned no reader (query failed).')
        with reader:
            for batch in reader:
                for r in batch.to_pylist():
                    if not eligible_overture(r):continue
                    geo=wkb.loads(r['geometry'])
                    if geo.geom_type!='LineString' or geo.is_empty:continue
                    names=r.get('names') or {};osm=''
                    for s in r.get('sources') or []:
                        rid=str(s.get('record_id') or '')
                        if 'openstreetmap' in str(s.get('dataset','')).lower() and rid.startswith('w'):
                            osm=rid[1:].split('@')[0];break
                    yield {'id':str(r['id']),'class':r['class'],'name':names.get('primary') or '', 'osm':osm,'coords':list(geo.coords)}

def osm_features(bbox):
    w,s,e,n=bbox;classes='|'.join(sorted(CLASSES))
    query=f'[out:json][timeout:40];way["highway"~"^({classes})$"]({s},{w},{n},{e});out tags geom;'
    req=urllib.request.Request(ENDPOINT,data=urllib.parse.urlencode({'data':query}).encode(),headers={'User-Agent':'BeamGuessr-Road-Collector/1.0 (interactive catalog builder)','Content-Type':'application/x-www-form-urlencoded'})
    with urllib.request.urlopen(req,timeout=65) as resp: data=json.load(resp)
    if data.get('remark'):raise RuntimeError(data['remark'])
    for r in data.get('elements',[]):
        tags=r.get('tags',{});geom=r.get('geometry',[])
        if r.get('type')!='way' or not eligible_osm(tags) or len(geom)<2:continue
        yield {'id':str(r['id']),'class':tags['highway'],'name':tags.get('name',''),'osm':str(r['id']),'coords':[(p['lon'],p['lat']) if p else None for p in geom]}

def delta_lon(a,b):return (a-b+180)%360-180

def distance(a,b,c,d):
    dy=(a-c)*111320;dx=delta_lon(b,d)*111320*math.cos(math.radians((a+c)/2));return math.hypot(dx,dy)

def candidates(a, features, radius):
    lat,lon=float(a['lat']),float(a['lon']);scale=111320*math.cos(math.radians(lat))
    result=[]
    for f in features:
        for p,q in zip(f['coords'],f['coords'][1:]):
            if p is None or q is None:continue
            x,y=delta_lon(p[0],lon)*scale,(p[1]-lat)*111320
            dx,dy=delta_lon(q[0],p[0])*scale,(q[1]-p[1])*111320
            length=math.hypot(dx,dy)
            if length<24 or length>100000:continue
            # Avoid the ends of the geometry pair; sample along the actual segment only.
            lo=min(.45,10/length);hi=1-lo
            t=max(lo,min(hi,-(x*dx+y*dy)/(length*length)))
            for t in {t,.5,lo,hi}:
                dist=math.hypot(x+t*dx,y+t*dy)
                if dist>radius:continue
                plat=p[1]+t*(q[1]-p[1]);plon=(p[0]+t*delta_lon(q[0],p[0])+180)%360-180
                result.append((dist,plat,plon,math.degrees(math.atan2(dx,dy))%360,p,q,f))
    return sorted(result,key=lambda x:(x[0],x[1],x[2],x[6]['id']))

class PointIndex:
    """Spatial hash on the unit sphere; avoids scanning every previous spawn."""
    cell=250/6371000
    def __init__(self,rows=()):
        self.buckets=defaultdict(list)
        for r in rows:self.add(float(r['lat']),float(r['lon']))
    def location(self,lat,lon):
        a,b=math.radians(lat),math.radians(lon)
        return (math.cos(a)*math.cos(b),math.cos(a)*math.sin(b),math.sin(a))
    def bucket(self,p):return tuple(math.floor(x/self.cell) for x in p)
    def add(self,lat,lon):self.buckets[self.bucket(self.location(lat,lon))].append((lat,lon))
    def near(self,lat,lon):
        x,y,z=self.bucket(self.location(lat,lon))
        return any(distance(lat,lon,a,b)<250 for i,j,k in product((-1,0,1),repeat=3) for a,b in self.buckets.get((x+i,y+j,z+k),()))

class PointIndexOverlay:
    def __init__(self,base):self.base=base;self.local=PointIndex()
    def near(self,lat,lon):return self.base.near(lat,lon) or self.local.near(lat,lon)
    def add(self,lat,lon):self.local.add(lat,lon)

def choose(a,features,radius,count,existing,source,release,center=None,ids=None,index=None,slot_start=0,geometry=None):
    center=center or a;ids=set() if ids is None else ids
    index=PointIndex(existing) if index is None else index
    ranked=(geometry or candidates)(center,features,center.get('window_radius',radius));out=[]
    for _,lat,lon,heading,p,q,f in ranked:
        if len(out)>=count:break
        if f['id'] in ids or index.near(lat,lon):continue
        if distance(float(a['lat']),float(a['lon']),lat,lon)>radius:continue
        index.add(lat,lon);ids.add(f['id'])
        out.append(dict(region=a['region'],name=a['name'],slot=slot_start+len(out)+1,lat=f'{lat:.9f}',lon=f'{lon:.9f}',road_class=f['class'],source=source,feature_id=f['id'],release=release,road_name=f['name'],heading_deg=f'{heading:.2f}',segment_start_lon=f'{p[0]:.9f}',segment_start_lat=f'{p[1]:.9f}',segment_end_lon=f'{q[0]:.9f}',segment_end_lat=f'{q[1]:.9f}',osm_way_id=f['osm'],retrieved_utc=datetime.now(timezone.utc).isoformat()))
    return out

def destination(lat,lon,meters,bearing):
    a,b=math.radians(lat),math.radians(lon);d=meters/6371000
    c=math.asin(math.sin(a)*math.cos(d)+math.cos(a)*math.sin(d)*math.cos(bearing))
    e=b+math.atan2(math.sin(bearing)*math.sin(d)*math.cos(a),math.cos(d)-math.sin(a)*math.sin(c))
    return math.degrees(c),(math.degrees(e)+180)%360-180

def search_windows(a,radius,count):
    """Sample dispersed small windows; never request a full 100km bounding box."""
    lat,lon=float(a['lat']),float(a['lon'])
    if radius<=5000:
        yield dict(a,window_radius=radius);return
    rng=random.Random(key(a)+'|'+str(radius));window=min(5000,radius/3)
    # Stratified annuli with a golden-angle bearing. Extra windows are bounded.
    phase=rng.uniform(0,2*math.pi);n=max(4,count*2)
    for i in range(n):
        fraction=((i%count)+.5)/count
        if i>=count:fraction=rng.uniform(.08,1)
        radial=(radius-window)*math.sqrt(fraction)
        y,x=destination(lat,lon,radial,phase+i*2.399963229728653)
        yield dict(a,lat=y,lon=x,window_radius=window)
    yield dict(a,window_radius=window) # last resort near the anchor

def prefetch_anchor(a, settings, stop, fetch):
    # Only prefetch the single-window case; broad searches retain lazy sampling.
    features=[]
    for bbox in boxes(float(a['lat']),float(a['lon']),settings['radius']):
        if stop.is_set():return None
        features.extend(fetch(bbox) if fetch else overture_features(bbox,settings['release']))
    return features

def collect_anchor(a,settings,stop,emit,fetch,index):
    radius=settings['radius'];count=settings['points'];out=[];ids=set();total=0
    # Stage new points in a small local index until an entire anchor succeeds.
    class Combined:
        def __init__(self):self.local=PointIndex()
        def near(self,lat,lon):return index.near(lat,lon) or self.local.near(lat,lon)
        def add(self,lat,lon):self.local.add(lat,lon)
    staged=Combined()
    for i,window in enumerate(search_windows(a,radius,count),1):
        if stop.is_set():return None,total
        if radius>5000:emit('log',f'  Search window {i}: {len(out)}/{count} points found.')
        features=[]
        for bbox in boxes(float(window['lat']),float(window['lon']),window['window_radius']):
            if stop.is_set():return None,total
            if fetch:features.extend(fetch(bbox))
            elif settings['source']=='Overture':features.extend(overture_features(bbox,settings['release']))
            else:
                features.extend(osm_features(bbox));stop.wait(3)
        if stop.is_set():return None,total
        total+=len(features)
        take=count-len(out) if radius<=5000 else 1
        out.extend(choose(a,features,radius,take,[],settings['source'],settings['release'] if settings['source']=='Overture' else 'live OSM',center=window,ids=ids,index=staged,slot_start=len(out),geometry=settings.get("geometry")))
        if len(out)>=count:break
    return out,total

def atomic(path,write):
    temp=path.with_suffix(path.suffix+'.tmp')
    with temp.open('w',encoding='utf-8',newline='') as f:write(f);f.flush();os.fsync(f.fileno())
    os.replace(temp,path)

def save(folder,state,output=None):
    atomic(folder/'progress.json',lambda f:json.dump(state,f,ensure_ascii=False))
    def write(f):
        w=csv.DictWriter(f,fieldnames=FIELDS);w.writeheader();w.writerows(state['rows'])
    atomic(output or folder/'beamguessr_roads.csv',write)

def key(a):return '|'.join(str(a[k]) for k in ('region','name','lat','lon'))

def replay_journal(folder,state):
    journal=folder/'progress.journal.jsonl'
    if not journal.exists():return
    done=set(state['done'])
    lines=journal.read_text(encoding='utf-8').splitlines()
    for i,line in enumerate(lines):
        try:record=json.loads(line)
        except json.JSONDecodeError:
            if i==len(lines)-1:break # incomplete last write after a crash
            raise
        if record['key'] not in done:
            state['rows'].extend(record['rows']);state['done'].append(record['key']);done.add(record['key'])

def checkpoint(folder,state,output=None):
    save(folder,state,output)
    (folder/'progress.journal.jsonl').unlink(missing_ok=True)

def journal_anchor(folder,a,rows):
    with (folder/'progress.journal.jsonl').open('a',encoding='utf-8') as f:
        f.write(json.dumps({'key':key(a),'rows':rows},ensure_ascii=False)+'\n');f.flush();os.fsync(f.fileno())

def run_collection(settings,stop,emit,fetch=None):
    anchor_path=Path(settings.get('anchors',ROOT/'anchors.csv')).resolve()
    output=Path(settings.get('output',Path(settings.get('folder',ROOT/'output'))/'beamguessr_roads.csv')).resolve()
    if output==anchor_path:raise ValueError('Input and output must differ.')
    if output.suffix.lower()!='.csv':raise ValueError('Output must be a CSV file.')
    folder=output.parent if output.name=='beamguessr_roads.csv' else output.with_name(output.name+'.progress')
    folder.mkdir(parents=True,exist_ok=True)
    anchors=load_anchors(anchor_path);all_anchors=ordered(anchors,settings['region'])
    file=folder/'progress.json'
    previous=json.loads(file.read_text(encoding='utf-8')) if file.exists() else None
    if previous is None and output.exists():
        raise ValueError('This folder has an exported CSV but no progress.json. Choose a fresh folder or restore the matching checkpoint to avoid overwriting the catalog.')
    if previous:replay_journal(folder,previous)
    settings=dict(settings)
    from gpu_geometry import GeometryBackend
    settings["geometry"]=GeometryBackend(settings.get("gpu","CPU"),emit,candidates)
    if settings['source']=='Overture':settings['release']=resolve_release(settings['release'],previous,emit)
    config={k:settings[k] for k in ('source','release','radius','points')}
    config['anchor_sha256']=hashlib.sha256(anchor_path.read_bytes()).hexdigest()
    state=previous if previous else {'config':config,'rows':[],'done':[]}
    if state['config']!=config:
        if not state['rows'] and not state['done']:
            emit('log','Resetting empty checkpoint to new settings.');state={'config':config,'rows':[],'done':[]}
        elif any(state['config'].get(k)!=config[k] for k in ('source','release')):
            raise ValueError('This folder contains a different source or release. Choose another output folder or restore the previous source/release.')
        else:
            emit('log','Updated anchor/radius/point settings. Existing points and completed anchors are retained; new settings apply to pending anchors.')
            state['config']=config
    done=set(state['done']);remaining=[a for a in all_anchors if key(a) not in done]
    if settings['limit']:remaining=remaining[:settings['limit']]
    checkpoint(folder,state,output);index=PointIndex(state['rows']);counts={r:0 for r in REGIONS}
    for row in state['rows']:counts[row['region']]+=1
    def stats(i):emit('stats',(i,len(remaining),dict(counts)))
    stats(0);failures=0;consecutive=0;processed=0;since_save=0
    workers=max(1,min(16,int(settings.get('workers',1)))) if settings['source']=='Overture' and settings['radius']<=5000 else 1
    emit('log',f'Active query workers: {workers}. Broad searches and OSM remain sequential.')
    pool=ThreadPoolExecutor(max_workers=workers) if workers>1 else None
    pending=deque(); iterator=iter(remaining)
    def refill():
        while pool and len(pending)<workers*2 and not stop.is_set():
            a=next(iterator,None)
            if a is None:break
            pending.append((a,pool.submit(prefetch_anchor,a,settings,stop,fetch)))
    def jobs():
        if not pool:
            for a in remaining:yield a,None
        else:
            refill()
            while pending and not stop.is_set():
                a,future=pending.popleft();yield a,future;refill()
    last_save=time.monotonic()
    try:
      for a,future in jobs():
        if stop.is_set():break
        emit('log',f"Searching {a['name']} ({REGIONS[a['region']]})...")
        try:
            if future is None:
                rows,total=collect_anchor(a,settings,stop,emit,fetch,index)
            else:
                features=future.result()
                if features is None or stop.is_set():break
                total=len(features)
                rows=choose(a,features,settings['radius'],settings['points'],[],settings['source'],settings['release'],index=PointIndexOverlay(index),geometry=settings["geometry"])
            if rows is None:break
        except Exception as exc:
            failures+=1;consecutive+=1;emit('log',f'  ERROR: {type(exc).__name__}: {exc}. Left pending for next run.')
            if type(exc).__name__=='StacIndexWarning':
                emit('log','Overture index unavailable. Select a currently hosted release in a new folder if your pinned release expired. Full global scans are disabled.');break
        else:
            journal_anchor(folder,a,rows)
            state['rows'].extend(rows);state['done'].append(key(a));since_save+=1
            for r in rows:index.add(float(r['lat']),float(r['lon']));counts[r['region']]+=1
            if since_save>=10000 and time.monotonic()-last_save>=900:checkpoint(folder,state,output);since_save=0;last_save=time.monotonic()
            consecutive=0;emit('log',f"  +{len(rows)} road points ({total} eligible features)." if rows else '  No suitable roads found in sampled windows; moving on.')
        processed+=1;stats(processed)
        if consecutive>=3:
            emit('log','Three consecutive requests failed. Stopped to avoid repeated failed requests; press Start / resume to retry.');break
        if settings['source']=='OSM' and consecutive and not fetch:stop.wait(15)
    finally:
        if pool:
            for _,future in pending:future.cancel()
            pool.shutdown(wait=True,cancel_futures=True)
        checkpoint(folder,state,output)
    emit('log',f"Finished: {len(state['rows'])} verified geometry points; {failures} request errors. CSV: {folder/'beamguessr_roads.csv'}")

class App:
    def __init__(self,root):
        self.root=root;root.title('BeamGuessr | Road Collector 1.5');root.geometry('900x750');root.minsize(780,680)
        self.events=queue.Queue();self.stop=threading.Event();self.worker=None
        style=ttk.Style(root);style.configure('Title.TLabel',font=('Segoe UI',22,'bold'));style.configure('Count.TLabel',font=('Segoe UI',18,'bold'));style.configure('Sub.TLabel',foreground='#526475')
        main=ttk.Frame(root,padding=18);main.pack(fill='both',expand=True)
        ttk.Label(main,text='BeamGuessr Road Collector',style='Title.TLabel').pack(anchor='w')
        ttk.Label(main,text='Custom anchor catalog | Fixed road coordinates | One-time export',style='Sub.TLabel').pack(anchor='w',pady=(0,12))
        form=ttk.LabelFrame(main,text='Collection settings',padding=10);form.pack(fill='x');form.columnconfigure(1,weight=1);form.columnconfigure(3,weight=1)
        self.source=tk.StringVar(value='OSM' if '--osm' in sys.argv else 'Overture');self.release=tk.StringVar(value='Auto');self.region=tk.StringVar(value='All regions');self.radius=tk.StringVar(value='5000');self.points=tk.StringVar(value='5');self.limit=tk.StringVar(value='12');self.folder=tk.StringVar(value=str(ROOT/'output'/'beamguessr_roads.csv'));self.anchors=tk.StringVar(value=str(ROOT/'anchors.csv'))
        try:
            paths=json.loads((ROOT/'collector_paths.json').read_text(encoding='utf-8'));self.folder.set(paths.get('output',self.folder.get()));self.anchors.set(paths.get('anchors',self.anchors.get()))
        except (OSError,ValueError,TypeError):pass
        self.gpu=tk.StringVar(value='Auto');self.workers=tk.StringVar(value='4');self.controls=[]
        def field(label,var,values,row,col):
            ttk.Label(form,text=label).grid(row=row,column=col,sticky='w',padx=(0,5),pady=4)
            widget=ttk.Combobox(form,textvariable=var,values=values,state='readonly',width=18) if values else ttk.Entry(form,textvariable=var,width=19)
            widget.grid(row=row,column=col+1,sticky='ew',padx=(0,14),pady=4);self.controls.append(widget);return widget
        field('Data source',self.source,['Overture','OSM'],0,0);field('Overture release',self.release,None,0,2)
        field('Region',self.region,['All regions',*REGIONS.values()],1,0);field('Search radius (m)',self.radius,['1000','1500','2500','5000','10000','25000','50000','100000'],1,2)
        field('Points / anchor',self.points,['1','2','3','4','5','10','15','20'],2,0);field('Anchors / run',self.limit,['0','12','60','120','300','1000','2500'],2,2)
        field('Query workers',self.workers,['1','2','4','8','16'],3,0);field('Geometry backend',self.gpu,['Auto','CPU','CUDA'],3,2)
        for row,label,var,command in [(4,'Input anchors CSV',self.anchors,self.pick_input),(5,'Output roads CSV',self.folder,self.pick)]:
            ttk.Label(form,text=label).grid(row=row,column=0,sticky='w',pady=4)
            entry=ttk.Entry(form,textvariable=var);entry.grid(row=row,column=1,columnspan=2,sticky='ew');self.controls.append(entry)
            button=ttk.Button(form,text='Browse...',command=command);button.grid(row=row,column=3,sticky='e');self.controls.append(button)
        bar=ttk.Frame(main);bar.pack(fill='x',pady=12)
        self.start=ttk.Button(bar,text='Start / resume',command=self.begin);self.start.pack(side='left');self.stopbutton=ttk.Button(bar,text='Stop after request',command=self.halt,state='disabled');self.stopbutton.pack(side='left',padx=6)
        ttk.Button(bar,text='Open output folder',command=self.open_folder).pack(side='right')
        self.count=tk.StringVar(value='0 road points');ttk.Label(main,textvariable=self.count,style='Count.TLabel').pack(anchor='w')
        self.breakdown=tk.StringVar(value='');ttk.Label(main,textvariable=self.breakdown,style='Sub.TLabel',wraplength=740).pack(anchor='w')
        self.progress=ttk.Progressbar(main,mode='determinate');self.progress.pack(fill='x',pady=(8,3));self.status=tk.StringVar(value='Ready');ttk.Label(main,textvariable=self.status).pack(anchor='w')
        frame=ttk.Frame(main);frame.pack(fill='both',expand=True,pady=(8,0));self.log=tk.Text(frame,wrap='word',height=9,font=('Consolas',10),state='disabled');sb=ttk.Scrollbar(frame,command=self.log.yview);self.log.configure(yscrollcommand=sb.set);self.log.pack(side='left',fill='both',expand=True);sb.pack(side='right',fill='y')
        ttk.Label(main,text='Export uses selected filename | Progress is saved automatically.',style='Sub.TLabel').pack(anchor='w',pady=(8,0))
        root.protocol('WM_DELETE_WINDOW',self.close);root.after(100,self.poll)
    def pick(self):
        f=filedialog.asksaveasfilename(initialdir=str(Path(self.folder.get()).parent),initialfile=Path(self.folder.get()).name,defaultextension='.csv',filetypes=[('CSV files','*.csv')],confirmoverwrite=False);
        if f:self.folder.set(f)
    def pick_input(self):
        f=filedialog.askopenfilename(filetypes=[("CSV files","*.csv")]);
        if f:self.anchors.set(f)
    def open_folder(self):
        path=Path(self.folder.get()).expanduser().parent;path.mkdir(parents=True,exist_ok=True)
        if os.name=='nt':os.startfile(str(path))
        else:messagebox.showinfo('Output folder',str(path.resolve()))
    def append(self,s):
        self.log.configure(state='normal');self.log.insert('end',s+'\n');self.log.see('end');
        if int(self.log.index('end-1c').split('.')[0])>2000:self.log.delete('1.0','501.0')
        self.log.configure(state='disabled')
    def begin(self):
        if self.worker and self.worker.is_alive():return
        try:
            settings=dict(gpu=self.gpu.get(),workers=int(self.workers.get()),source=self.source.get(),release=self.release.get().strip(),region=next((k for k,v in REGIONS.items() if v==self.region.get()),'all'),radius=int(self.radius.get()),points=int(self.points.get()),limit=int(self.limit.get()),output=str(Path(self.folder.get()).expanduser().resolve()),anchors=str(Path(self.anchors.get()).expanduser().resolve()))
            if not self.anchors.get().strip() or not self.folder.get().strip():raise ValueError('Select input and output files.')
            if not Path(settings['anchors']).is_file():raise ValueError('Input CSV does not exist.')
            if settings['anchors']==settings['output']:raise ValueError('Input and output must differ.')
            atomic(ROOT/'collector_paths.json',lambda f:json.dump({k:settings[k] for k in ('anchors','output')},f))
            if not 100<=settings['radius']<=100000 or not 1<=settings['points']<=20 or settings['limit']<0:raise ValueError('Invalid settings')
            if settings['source']=='OSM':settings['release']='live OSM'
            elif not settings['release']:settings['release']='Auto'
            if settings['source']=='Overture':
                import overturemaps, shapely
        except Exception as e:messagebox.showerror('Cannot start',str(e));return
        self.stop.clear();self.start.configure(state='disabled');self.stopbutton.configure(state='normal')
        for c in self.controls:c.configure(state='disabled')
        self.append('Starting '+settings['source']+' collection.');self.status.set('Fetching road geometry...')
        def work():
            try:run_collection(settings,self.stop,lambda kind,data:self.events.put((kind,data)))
            except Exception:self.events.put(('log',traceback.format_exc()))
            finally:self.events.put(('done',None))
        self.worker=threading.Thread(target=work,daemon=True);self.worker.start()
    def halt(self):self.stop.set();self.status.set('Stopping after current request...');self.stopbutton.configure(state='disabled')
    def close(self):
        if self.worker and self.worker.is_alive():
            self.halt();messagebox.showinfo('Saving progress','The active request must finish before closing. Completed anchors have already been saved.');return
        self.root.destroy()
    def poll(self):
        try:
            while True:
                kind,data=self.events.get_nowait()
                if kind=='log':self.append(data)
                elif kind=='stats':
                    i,n,counts=data;self.progress.configure(maximum=max(1,n),value=i);self.count.set(f'{sum(counts.values()):,} road points');self.breakdown.set('  |  '.join(f'{REGIONS[r]}: {counts[r]}' for r in REGIONS));self.status.set(f'{i} / {n} anchors attempted this run')
                elif kind=='done':
                    self.start.configure(state='normal');self.stopbutton.configure(state='disabled');self.status.set('Stopped / finished. Export saved if collection initialized.')
                    for c in self.controls:c.configure(state='readonly' if isinstance(c,ttk.Combobox) else 'normal')
        except queue.Empty:pass
        self.root.after(100,self.poll)

if __name__=='__main__':
    root=tk.Tk();App(root);root.mainloop()
