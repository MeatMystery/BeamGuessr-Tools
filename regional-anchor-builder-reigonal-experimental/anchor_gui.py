import tkinter as tk
from tkinter import ttk, filedialog, messagebox
from pathlib import Path
import json, threading, queue
from build_anchors import build, locate, ROOT, WEIGHTS
from regional import extract
CONFIG=ROOT/'config.json'
DEFAULT=dict(mode='Regional exhaustive',country='US',state='CA',spacing=0,folder=str(ROOT),output=str(ROOT/'anchors.csv'),original=str(ROOT/'anchors-original.csv'),total=240000,seed=137,shares=dict(city=30,town=25,poi=15,nature=10,rural=20),weights=WEIGHTS)
root=tk.Tk();root.title('BeamGuessr Regional Anchor Builder');root.geometry('800x850');root.minsize(650,650)
try: cfg={**DEFAULT,**json.loads(CONFIG.read_text())}
except Exception: cfg=DEFAULT
main=ttk.Frame(root,padding=16);main.pack(fill='both',expand=True);main.columnconfigure(1,weight=1)
vars={}; groups={}; events=queue.Queue(); stop=threading.Event(); running=False

def field(row,key,label,chooser=None):
 v=vars[key]=tk.StringVar(value=cfg[key]);ttk.Label(main,text=label).grid(row=row,column=0,sticky='w',pady=4);ttk.Entry(main,textvariable=v).grid(row=row,column=1,sticky='ew',padx=8)
 if chooser:
  def browse():
   p=chooser();
   if p:v.set(p)
  ttk.Button(main,text='Browse',command=browse).grid(row=row,column=2)
field(0,'folder','GeoNames folder or file',lambda:filedialog.askopenfilename(filetypes=[('GeoNames','*.zip *.txt')]))
field(1,'output','Output CSV',lambda:filedialog.asksaveasfilename(defaultextension='.csv',filetypes=[('CSV','*.csv')]))
field(2,'original','Existing anchors',lambda:filedialog.askopenfilename(filetypes=[('CSV','*.csv')]))
field(3,'total','Target anchors');field(4,'seed','Random seed')
field(11,'country','Country code');field(12,'state','Admin1 / state code');field(13,'spacing','Minimum separation (m)')
vars['mode']=tk.StringVar(value=cfg['mode']);ttk.Label(main,text='Extraction mode').grid(row=14,column=0,sticky='w');ttk.Combobox(main,textvariable=vars['mode'],values=['Regional exhaustive','Regional weighted','Worldwide weighted'],state='readonly').grid(row=14,column=1,sticky='ew')
ttk.Button(main,text='Select input folder',command=lambda:vars['folder'].set(filedialog.askdirectory() or vars['folder'].get())).grid(row=0,column=3)
summary=tk.StringVar();ttk.Label(main,textvariable=summary).grid(row=5,column=0,columnspan=3,sticky='w',pady=8)
for row,key,title,labels in [(6,'shares','Anchor categories (%)',{'city':'Cities','town':'Towns','poi':'POIs','nature':'Nature','rural':'Rural'}),(7,'weights','New anchor regional weights (%)',{'na':'N. America','eu':'Europe','sa':'S. America','af':'Africa','as':'Asia','oc':'Oceania'})]:
 frame=ttk.LabelFrame(main,text=title,padding=8);frame.grid(row=row,column=0,columnspan=3,sticky='ew',pady=5);groups[key]={}
 for i,(k,label) in enumerate(labels.items()):
  v=groups[key][k]=tk.StringVar(value=cfg[key][k]);ttk.Label(frame,text=label).grid(row=0,column=i,padx=4);ttk.Entry(frame,textvariable=v,width=8).grid(row=1,column=i,padx=4);frame.columnconfigure(i,weight=1)
def values():
 c={k:v.get() for k,v in vars.items()};c.update({k:{a:int(v.get()) for a,v in g.items()} for k,g in groups.items()});c['total']=int(c['total']);c['seed']=int(c['seed']);return c
def refresh(*_):
 try:
  c=values();summary.set(f"Weighted-mode potential road points: {c['total']*5:,} | Categories: {sum(c['shares'].values())}% | Regions: {sum(c['weights'].values())}%")
 except ValueError:summary.set('Enter whole numbers.')
for v in [*vars.values(),*(v for g in groups.values() for v in g.values())]:v.trace_add('write',refresh)
refresh()
def save():
 c=values();CONFIG.write_text(json.dumps(c,indent=2));return c
def start():
 global running
 try:
  c=values()
  if (c['mode']!='Regional exhaustive' and c['total']<=0) or any(sum(c[k].values())!=100 or min(c[k].values())<0 for k in groups):raise ValueError('Positive target and percentage groups totaling 100 required.')
  if Path(c['output']).resolve()==Path(c['original']).resolve():raise ValueError('Output must differ from existing anchors.')
  if Path(c['output']).exists() and not messagebox.askyesno('Replace output?','Replace existing output CSV?'):return
  save()
 except Exception as e:messagebox.showerror('Configuration',str(e));return
 running=True;stop.clear();go.config(state='disabled');cancel.config(state='normal');bar.start(12)
 def worker():
  try:
   if c['mode']!='Worldwide weighted':
    rc=extract(locate(Path(c['folder'])),Path(c['output']),c['country'],c['state'],0 if c['mode']=='Regional exhaustive' else c['total'],c['seed'],float(c['spacing']),c['mode']=='Regional weighted',c['shares'],True,lambda m:events.put(('log',m)),stop.is_set)
    events.put(('done','Completed' if rc==0 else 'Completed with shortfall'));return
   rc=build(locate(Path(c['folder'])),Path(c['output']),c['total'],c['seed'],Path(c['original']),c['shares'],c['weights'],lambda m:events.put(('log',m)),stop.is_set);events.put(('done','Completed' if rc==0 else 'Completed with shortfall'))
  except Exception as e:events.put(('done',str(e)))
 threading.Thread(target=worker,daemon=True).start()
def poll():
 global running
 while not events.empty():
  kind,msg=events.get();log.insert('end',msg+'\n');log.see('end')
  if kind=='done':running=False;bar.stop();go.config(state='normal');cancel.config(state='disabled')
 root.after(100,poll)
def save_click():
 try:save();messagebox.showinfo('Configuration','Saved config.json')
 except Exception as e:messagebox.showerror('Configuration',str(e))
buttons=ttk.Frame(main);buttons.grid(row=8,column=0,columnspan=3,sticky='ew',pady=8);go=ttk.Button(buttons,text='Build anchors',command=start);go.pack(side='left');cancel=ttk.Button(buttons,text='Cancel',command=stop.set,state='disabled');cancel.pack(side='left',padx=8);ttk.Button(buttons,text='Save configuration',command=save_click).pack(side='right')
bar=ttk.Progressbar(main,mode='indeterminate');bar.grid(row=9,column=0,columnspan=3,sticky='ew');log=tk.Text(main,height=12,wrap='word');log.grid(row=10,column=0,columnspan=3,sticky='nsew',pady=8);main.rowconfigure(10,weight=1)
def close():
 if not running or messagebox.askyesno('Exit','Stop the active build and exit?'):stop.set();root.destroy()
root.protocol('WM_DELETE_WINDOW',close);root.after(100,poll);root.mainloop()
