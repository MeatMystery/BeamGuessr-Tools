"""Standalone Tk GUI for BeamGuessr benchmark configuration codes."""
import copy
import json
import os
import secrets
import subprocess
import sys
from datetime import datetime
from pathlib import Path
import tkinter as tk
from tkinter import ttk, filedialog, messagebox, simpledialog
import benchmark_config as bc

ROOT=Path(__file__).resolve().parent
SETTINGS=ROOT/'config.json'
EXAMPLES=ROOT/'examples'
LABELS=dict(mode='Cache mode',radius='Radius (km)',delay='Cache delay (s)',drive='Round activity (s)',lobby='Lobby warmup (s)',results='Results wait (s)',timeout='Load watchdog (s)',driveMode='Vehicle activity',speed='AI speed (km/h)',guessSeed='Guess RNG')
REGIONS=['world','na','sa','eu','af','as','oc','country:united-states-of-america','country:united-kingdom']

def new_config():
    return bc.validate(dict(schema=1,seedPolicy='paired',timingPreset='standard',locationRng=secrets.randbelow(2147483646)+1,rounds=5,cases=[dict(label='Off baseline',mode='off'),dict(label='Medium 1km',mode='data'),dict(label='High 1km',mode='world')]))

def value(key, text):
    if key in ('mode','driveMode'): return text
    try: return int(text)
    except ValueError: raise ValueError(f'{LABELS.get(key,key)} must be an integer')

class Builder:
    def __init__(self,root):
        self.root=root; root.title('BeamGuessr Benchmark Config Builder 1.0'); root.geometry('1050x780'); root.minsize(950,650)
        style=ttk.Style(root)
        if 'clam' in style.theme_names(): style.theme_use('clam')
        style.configure('Title.TLabel',font=('Segoe UI',18,'bold')); style.configure('Sub.TLabel',foreground='#53606c'); style.configure('Treeview',rowheight=26); style.configure('TLabelframe.Label',font=('Segoe UI',10,'bold'))
        self.cases=[]; self.vars={}; self.default_vars={}; self.busy=False
        self.output=tk.StringVar(value=str(ROOT/'output')); self.status=tk.StringVar(value='Ready'); self.summary=tk.StringVar(); self.name=tk.StringVar(value='benchmark-'+datetime.now().strftime('%Y%m%d-%H%M%S'))
        outer=ttk.Frame(root,padding=12); outer.pack(fill='both',expand=True)
        ttk.Label(outer,text='Benchmark Config Builder',style='Title.TLabel').pack(anchor='w')
        ttk.Label(outer,text='BeamGuessr-Tools  |  BGS1 / schema 1  |  BeamGuessr 0.2.52',style='Sub.TLabel').pack(anchor='w',pady=(0,8))
        bar=ttk.Frame(outer);bar.pack(fill='x',pady=(0,8))
        for label,cmd in [('New',self.new),('Open config / summary',self.open_file),('Save preset',self.save),('Open output',self.open_output),('Help / README',self.help)]: ttk.Button(bar,text=label,command=cmd).pack(side='left',padx=(0,6))
        self.example=tk.StringVar(value='Examples...'); ex=ttk.Combobox(bar,textvariable=self.example,state='readonly',values=['Examples...']+[p.stem for p in sorted(EXAMPLES.glob('*.json'))],width=30);ex.pack(side='right');ex.bind('<<ComboboxSelected>>',self.example_load)
        self.tabs=ttk.Notebook(outer);self.tabs.pack(fill='both',expand=True)
        self.suite_page=ttk.Frame(self.tabs);self.case_tab=ttk.Frame(self.tabs,padding=12);self.export=ttk.Frame(self.tabs,padding=12)
        for f,n in [(self.suite_page,'1. Suite & defaults'),(self.case_tab,'2. Test cases & plan'),(self.export,'3. Import / export')]:self.tabs.add(f,text=n)
        canvas=tk.Canvas(self.suite_page,highlightthickness=0);scroll=ttk.Scrollbar(self.suite_page,orient='vertical',command=canvas.yview);canvas.configure(yscrollcommand=scroll.set);scroll.pack(side='right',fill='y');canvas.pack(side='left',fill='both',expand=True);self.suite=ttk.Frame(canvas,padding=12);window=canvas.create_window((0,0),window=self.suite,anchor='nw');self.suite.bind('<Configure>',lambda e:canvas.configure(scrollregion=canvas.bbox('all')));canvas.bind('<Configure>',lambda e:canvas.itemconfigure(window,width=e.width));canvas.bind('<MouseWheel>',lambda e:canvas.yview_scroll(-int(e.delta/120),'units'));canvas.bind('<Button-4>',lambda e:canvas.yview_scroll(-1,'units'));canvas.bind('<Button-5>',lambda e:canvas.yview_scroll(1,'units'))
        self.make_suite();self.make_cases();self.make_export()
        bottom=ttk.Frame(outer);bottom.pack(fill='x',pady=(8,0),before=self.tabs,side='bottom');ttk.Label(bottom,textvariable=self.status,wraplength=720).pack(side='left',fill='x',expand=True);ttk.Button(bottom,text='Validate / preview',command=self.refresh).pack(side='right')
        cfg=new_config()
        try:
            saved=json.loads(SETTINGS.read_text(encoding='utf-8'));self.output.set(saved.get('output',self.output.get()));cfg=bc.validate(saved.get('lastConfig',cfg))
        except (OSError,ValueError,TypeError):pass
        self.load(cfg);self.tabs.bind('<<NotebookTabChanged>>',lambda e:self.refresh() if self.tabs.select()==str(self.case_tab) else None);root.protocol('WM_DELETE_WINDOW',self.close)

    def field(self,parent,row,col,key,label,options=None,default='',width=17,store=None,editable=False):
        store=self.vars if store is None else store; v=tk.StringVar(value=str(default));store[key]=v
        ttk.Label(parent,text=label).grid(row=row,column=col,sticky='w',padx=(0,8),pady=2)
        w=ttk.Combobox(parent,textvariable=v,values=options,width=width,state='normal' if editable else 'readonly') if options is not None else ttk.Entry(parent,textvariable=v,width=width+2)
        w.grid(row=row,column=col+1,sticky='ew',padx=(0,15),pady=2);return w

    def make_suite(self):
        s=ttk.LabelFrame(self.suite,text='Location strategy and execution',padding=10);s.pack(fill='x')
        self.field(s,0,0,'seedPolicy','Location strategy',('fixed','paired','random','listed'));self.field(s,0,2,'region','Generated region',REGIONS,editable=True,width=28)
        self.field(s,1,0,'locationRng','Location RNG');ttk.Button(s,text='Generate new RNG',command=lambda:self.vars['locationRng'].set(str(secrets.randbelow(2147483646)+1))).grid(row=1,column=2,sticky='w')
        self.field(s,2,0,'rounds','Rounds / generated game',bc.COUNTS);self.field(s,2,2,'repeats','Repeats per case',range(1,6))
        self.field(s,3,0,'gap','Between-run delay (s)');self.field(s,3,2,'timingPreset','Timing preset',list(bc.PRESETS))
        self.rotate=tk.BooleanVar(value=True);self.autosave=tk.BooleanVar(value=True)
        ttk.Checkbutton(s,text='Rotate case order per pass',variable=self.rotate).grid(row=4,column=0,columnspan=2,sticky='w');ttk.Checkbutton(s,text='Automatically save game reports',variable=self.autosave).grid(row=4,column=2,columnspan=2,sticky='w')
        ttk.Label(s,text='Fixed: same seed; paired: shared seed per pass; random: new seed per game; listed: explicit execution-order seeds.',wraplength=900).grid(row=5,column=0,columnspan=4,sticky='w',pady=(5,0))
        seed=ttk.LabelFrame(self.suite,text='Embedded game seeds (BG1 / BG2 / BG3)',padding=8);seed.pack(fill='x',pady=8)
        ttk.Label(seed,text='One per line. Fixed: optional one. Listed: exactly one per planned game. Paired/random: leave empty.').pack(anchor='w')
        self.seeds=tk.Text(seed,height=3,wrap='word',undo=True);self.seeds.pack(fill='x',pady=4)
        ttk.Button(seed,text='Clear seeds',command=lambda:self.seeds.delete('1.0','end')).pack(anchor='e')
        defaults=ttk.LabelFrame(self.suite,text='Shared overrides (blank = timing preset / built-in default)',padding=8);defaults.pack(fill='x')
        for i,k in enumerate(bc.INITIAL):self.field(defaults,i//2,(i%2)*2,k,LABELS[k],['']+list(bc.CHOICES[k]) if k in bc.CHOICES else None,store=self.default_vars)
        ttk.Button(defaults,text='Clear shared overrides',command=lambda:[v.set('') for v in self.default_vars.values()]).grid(row=5,column=0,columnspan=2,sticky='w',pady=4)
        ttk.Button(defaults,text='Apply preset to all cases',command=self.apply_all).grid(row=5,column=2,columnspan=2,sticky='w',pady=4)

    def tree(self,parent,columns,widths,height=6):
        f=ttk.Frame(parent);f.pack(fill='both',expand=True);t=ttk.Treeview(f,columns=columns,show='headings',height=height,selectmode='browse');sc=ttk.Scrollbar(f,orient='vertical',command=t.yview);t.configure(yscrollcommand=sc.set);t.pack(side='left',fill='both',expand=True);sc.pack(side='right',fill='y')
        for k,w in zip(columns,widths):t.heading(k,text=k);t.column(k,width=w,minwidth=45,stretch=k in ('Name','Case'))
        return t
    def make_cases(self):
        ttk.Label(self.case_tab,text='Cases inherit shared settings unless individually overridden. Double-click a row to edit.').pack(anchor='w')
        self.case_tree=self.tree(self.case_tab,('Name','Mode','Radius','Delay','Activity','Drive','Overrides'),(210,70,65,60,100,65,80),6);self.case_tree.bind('<Double-1>',lambda e:self.edit_case())
        bar=ttk.Frame(self.case_tab);bar.pack(fill='x',pady=8)
        for l,c in [('Add',lambda:self.edit_case(True)),('Edit',self.edit_case),('Duplicate',self.duplicate),('Remove',self.remove),('Move up',lambda:self.move(-1)),('Move down',lambda:self.move(1)),('Refresh plan',self.refresh)]:ttk.Button(bar,text=l,command=c).pack(side='left',padx=(0,4))
        ttk.Label(self.case_tab,text='Execution plan',font=('Segoe UI',11,'bold')).pack(anchor='w');ttk.Label(self.case_tab,textvariable=self.summary,wraplength=950).pack(anchor='w',pady=4)
        self.plan_tree=self.tree(self.case_tab,('Run','Pass','Case','Seed group','Rounds','Mode','Drive','Dwell (s)'),(50,50,200,115,65,65,65,90),7)
    def make_export(self):
        f=ttk.LabelFrame(self.export,text='Export destination',padding=8);f.pack(fill='x');ttk.Entry(f,textvariable=self.output).pack(side='left',fill='x',expand=True);ttk.Button(f,text='Browse...',command=self.browse).pack(side='left',padx=4);ttk.Button(f,text='Default',command=lambda:self.output.set(str(ROOT/'output'))).pack(side='left')
        f=ttk.Frame(self.export);f.pack(fill='x',pady=8);ttk.Label(f,text='Preset / output filename').pack(side='left');ttk.Entry(f,textvariable=self.name,width=40).pack(side='left',padx=8);ttk.Button(f,text='Save JSON + BGS1',command=self.save).pack(side='left')
        ttk.Label(self.export,text='Paste BGS1, JSON, or a saved suite summary here, then click Import. Export generates text from the current controls.').pack(anchor='w')
        self.io=tk.Text(self.export,wrap='word',undo=True,font=('Consolas',10));self.io.pack(fill='both',expand=True,pady=6)
        f=ttk.Frame(self.export);f.pack(fill='x');
        for l,c in [('Import text',self.import_text),('Show BGS1',lambda:self.show_code(False)),('Show JSON',lambda:self.show_code(True)),('Copy BGS1',lambda:self.copy_code(False)),('Copy JSON',lambda:self.copy_code(True))]:ttk.Button(f,text=l,command=c).pack(side='left',padx=(0,5))

    def gather(self):
        q={k:(int(v.get()) if k in ('locationRng','rounds','repeats','gap') else v.get()) for k,v in self.vars.items()}
        q.update(schema=1,rotate=self.rotate.get(),autoSave=self.autosave.get(),gameSeeds=self.seeds.get('1.0','end').split(),cases=copy.deepcopy(self.cases),defaults={k:value(k,v.get().strip()) for k,v in self.default_vars.items() if v.get().strip()})
        return bc.validate(q)
    def load(self,q):
        q=bc.validate(q);self.cases=copy.deepcopy(q['cases'])
        for k,v in self.vars.items():v.set(str(q[k]))
        for k,v in self.default_vars.items():v.set(str(q['defaults'].get(k,'')))
        self.rotate.set(q['rotate']);self.autosave.set(q['autoSave']);self.seeds.delete('1.0','end');self.seeds.insert('1.0','\n'.join(q['gameSeeds']));self.refresh()
    def selected(self):
        s=self.case_tree.selection();return int(s[0]) if s else None
    def refresh(self):
        try:
            old=self.selected();base={**bc.INITIAL,**dict(zip(bc.TIMINGS,bc.PRESETS.get(self.vars['timingPreset'].get(),bc.PRESETS['standard'])))}
            for k,v in self.default_vars.items():
                if v.get().strip():base[k]=value(k,v.get().strip())
            self.case_tree.delete(*self.case_tree.get_children())
            for i,c in enumerate(self.cases):
                e={**base,**c};self.case_tree.insert('','end',iid=str(i),values=(e['label'],e['mode'],e['radius'],e['delay'],e['driveMode'],e['drive'],len(c)-2))
            if old is not None and old<len(self.cases):self.case_tree.selection_set(str(old))
            self.plan_tree.delete(*self.plan_tree.get_children());q=self.gather();rows=bc.plan(q)
            for r in rows:self.plan_tree.insert('','end',values=(r['run'],r['passNo'],r['case']['label'],r['seed'],r['rounds'] or '?',r['case']['mode'],r['case']['drive'],r['dwell'] if r['dwell'] is not None else '?'))
            known=all(r['rounds'] is not None for r in rows); rounds=sum(r['rounds'] or 0 for r in rows); dwell=sum(r['dwell'] or 0 for r in rows)+(len(rows)-1)*q['gap']
            self.summary.set(f'{len(rows)} games | {rounds if known else "seed dependent"} round loads | '+(f'{dwell//3600}h {(dwell%3600)//60}m configured dwell (excludes loads)' if known else 'Dwell depends on imported lobby seed'))
            self.status.set('Valid configuration. '+('Import the game seed in the lobby before running.' if q['seedPolicy']=='fixed' and not q['gameSeeds'] else 'Ready to export.'));return q
        except (ValueError,TypeError) as e:self.summary.set('Plan unavailable until configuration is valid.');self.status.set('Invalid: '+str(e));return None
    def edit_case(self,add=False):
        i=self.selected();
        if not add and i is None:return
        if add and len(self.cases)>=15:return
        c=dict(label=f'Case {len(self.cases)+1}',mode='data') if add else self.cases[i].copy();d=tk.Toplevel(self.root);d.title('Add test case' if add else 'Edit test case');d.transient(self.root);d.grab_set();f=ttk.Frame(d,padding=12);f.pack(fill='both',expand=True);vs={}
        self.field(f,0,0,'label','Case name',default=c['label'],store=vs,width=32)
        self.field(f,1,0,'mode','Cache mode',bc.CHOICES['mode'],c['mode'],store=vs)
        for j,k in enumerate(k for k in bc.INITIAL if k!='mode'):self.field(f,j+2,0,k,LABELS[k],['']+list(bc.CHOICES[k]) if k in bc.CHOICES else None,c.get(k,''),store=vs)
        ttk.Label(f,text='Blank override = inherit shared setting.').grid(row=11,column=0,columnspan=2,sticky='w',pady=5)
        def commit():
            try:
                x={k:(v.get() if k=='label' else value(k,v.get())) for k,v in vs.items() if v.get() or k=='label'}
                bc.validate(dict(schema=1,cases=[x]));
                if add:self.cases.append(x)
                else:self.cases[i]=x
                d.destroy();self.refresh()
            except ValueError as e:messagebox.showerror('Invalid case',str(e),parent=d)
        ttk.Button(f,text='Save case',command=commit).grid(row=12,column=0,sticky='ew',pady=8);ttk.Button(f,text='Cancel',command=d.destroy).grid(row=12,column=1,sticky='ew',pady=8)
    def duplicate(self):
        i=self.selected()
        if i is not None and len(self.cases)<15:
            c=self.cases[i].copy();c['label']=(c['label'][:55]+' copy');self.cases.insert(i+1,c);self.refresh();self.case_tree.selection_set(str(i+1))
    def remove(self):
        i=self.selected()
        if i is not None and len(self.cases)>1:self.cases.pop(i);self.refresh()
    def move(self,n):
        i=self.selected()
        if i is not None and 0<=i+n<len(self.cases):self.cases[i],self.cases[i+n]=self.cases[i+n],self.cases[i];self.refresh();self.case_tree.selection_set(str(i+n))
    def apply_all(self):
        for k in bc.TIMINGS:self.default_vars[k].set('')
        for c in self.cases:
            for k in bc.TIMINGS:c.pop(k,None)
        self.refresh()
    def new(self):
        if messagebox.askyesno('New configuration','Replace the current unsaved configuration?'):self.load(new_config())
    def open_file(self):
        p=filedialog.askopenfilename(initialdir=self.output.get(),filetypes=[('Configurations and summaries','*.json *.txt'),('All files','*.*')]);
        if p:self.read_path(Path(p))
    def read_path(self,p):
        try:
            text=p.read_text(encoding='utf-8-sig');self.load(bc.parse(text));self.name.set(p.stem.replace('.bgs1',''));self.status.set('Loaded '+p.name)
        except (OSError,ValueError,TypeError) as e:messagebox.showerror('Import failed',str(e))
    def example_load(self,event=None):
        if self.example.get()!='Examples...':self.read_path(EXAMPLES/(self.example.get()+'.json'));self.example.set('Examples...')
    def import_text(self):
        try:self.load(bc.parse(self.io.get('1.0','end').strip()));self.status.set('Configuration imported.')
        except (ValueError,TypeError) as e:messagebox.showerror('Import failed',str(e))
    def show_code(self,pretty):
        q=self.refresh()
        if q is None:return None
        a,b=bc.export_texts(q);s=a if pretty else b
        if len(s)>24000:s=b[5:] if pretty else b
        self.io.delete('1.0','end');self.io.insert('1.0',s);self.tabs.select(self.export);return s
    def copy_code(self,pretty):
        s=self.show_code(pretty)
        if s:self.root.clipboard_clear();self.root.clipboard_append(s);self.root.update_idletasks();self.status.set('Copied '+('JSON' if pretty else 'BGS1')+' to clipboard.')
    def browse(self):
        p=filedialog.askdirectory(initialdir=self.output.get() if Path(self.output.get()).is_dir() else str(ROOT));
        if p:self.output.set(p)
    def save(self):
        q=self.refresh()
        if q is None:return
        try:
            folder=self.output.get().strip();bc.require(bool(folder),'Choose an output folder');files=bc.write_pair(q,ROOT/Path(folder),self.name.get());self.persist(q);self.status.set('Saved '+str(files[0]));self.name.set('benchmark-'+datetime.now().strftime('%Y%m%d-%H%M%S'))
        except (OSError,ValueError) as e:messagebox.showerror('Save failed',str(e))
    def open_path(self,p):
        if sys.platform=='win32':os.startfile(str(p))
        elif sys.platform=='darwin':subprocess.Popen(['open',str(p)])
        else:subprocess.Popen(['xdg-open',str(p)])
    def open_output(self):
        try:folder=self.output.get().strip();bc.require(bool(folder),'Choose an output folder');p=ROOT/Path(folder);p.mkdir(parents=True,exist_ok=True);self.open_path(p)
        except (OSError,ValueError) as e:messagebox.showerror('Open failed',str(e))
    def help(self):
        try:self.open_path(ROOT/'README.md')
        except (OSError,ValueError) as e:messagebox.showerror('Open failed',str(e))
    def persist(self,q):
        tmp=SETTINGS.with_suffix('.tmp');tmp.write_text(json.dumps(dict(output=self.output.get(),lastConfig=q),indent=2),encoding='utf-8');tmp.replace(SETTINGS)
    def close(self):
        try:self.persist(self.gather())
        except (ValueError,TypeError,OSError):
            if not messagebox.askyesno('Close','Current configuration could not be saved. Close anyway?'):return
        self.root.destroy()

if __name__=='__main__':
    root=tk.Tk();Builder(root);root.mainloop()
