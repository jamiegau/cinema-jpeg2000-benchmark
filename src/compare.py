"""Combine independent six-frame runs, retaining one weight per scene."""
import csv
import json
from math import log
from pathlib import Path
from statistics import mean, harmonic_mean
from bench import MAIN, MODES, RATES
from frames import SOURCES, FLAT
from score import LIMIT

OUT=Path('results')
SETS=('film','camera')
GROUPS={'OpenJPEG':['opj1','opj12','opj24'], 'Kakadu':['kdu1','kdu12','kdu24'],
        'libgail CPU':['cpu1','cpu12','cpu24','cpu24x2'],
        'libgail CUDA':['cuda1','cuda3','cuda6'], 'libgail Vulkan':['vk1','vk3','vk6']}
LABELS=dict(zip(MAIN,GROUPS))
SCENES={s['id']:s['scene'] for s in SOURCES}

def read(group,name,root=OUT):
    with (root/group/(name+'.csv')).open() as f:
        return list(csv.DictReader(f))

def save(name, rows,root=OUT):
    with (root/(name+'.csv')).open('w',newline='') as f:
        writer=csv.DictWriter(f,fieldnames=list(rows[0]),lineterminator='\n')
        writer.writeheader()
        writer.writerows(rows)

def calc_score(series,mbps,field):
    """Local straight-line interpolation in log rate. Do not extrapolate."""
    points=sorted((float(q['actual_mbps']),float(q[field])) for q in series)
    for rate,value in points:
        if mbps==rate: return value
    for (lo,y0),(hi,y1) in zip(points,points[1:]):
        if lo<mbps<hi:
            return y0+(y1-y0)*log(mbps/lo)/log(hi/lo)
    raise ValueError((mbps,points))

def grade(speed):
    # A production throughput grade, not a perceptual scale.
    for floor,letter in [(48,'A+'),(24,'A'),(12,'B'),(4.8,'C'),(0,'D')]:
        if speed>=floor: return letter

class Comparison:
    def __init__(self, groups=SETS,root=OUT,cpu_only=False):
        self.root=root
        self.main=MAIN[:3] if cpu_only else MAIN
        self.modes=[m for m in MODES if not cpu_only or MODES[m][0] in ('opj','cpu','kdu')]
        self.failures=[]
        self.inputs=[]
        self.groups=groups
        self.source={}
        self.timing={}
        self.samples={}
        self.deltas=[]
        self.quality=[]
        self.pairs=[]
        self.summary=[]
        self.grades=[]
        self.grades2=[]
        self.combined_times=[]
        for group in groups:
            self.inputs.extend(dict(corpus=group,**row) for row in json.loads((root/group/'inputs.json').read_text()))
            failure_file=root/group/'failures.jsonl'
            if failure_file.exists():
                self.failures.extend(json.loads(line) for line in failure_file.read_text().splitlines())
            for row in read(group,'timings',root):
                self.combined_times.append(dict(corpus=group,**row))
                if row['style']=='-1':
                    key=(group,int(row['k']),int(row['mbps']),row['mode'],row['operation'],int(row['reduce']))
                    self.timing[key]=float(row['fps']) if row['fps'] else None
            for row in read(group,'quality',root):
                frame=int(row['frame'])
                scene=SCENES[frame] if group=='camera' else f'Film {frame}'
                if FLAT: scene=next(q['scene'] for q in self.inputs if q['frame']==frame and q['corpus']==group)
                self.quality.append(dict(corpus=group,scene=scene,**row))
                if row['style']=='-1':
                    self.source[group,frame]=scene
                    key=(group,frame,int(row['k']),int(row['mbps']),row['mode'])
                    self.samples[key]=row
            self.deltas.extend(dict(corpus=group,**d) for d in read(group,'decoder_deltas',root))
        self.aggregate()
        self.match_rates()
        self.classify(4,self.grades)
        self.classify(2,self.grades2)

    def fps(self,k,rate,mode,op,reduction=0):
        # Equal weight per scene, even where short GPU batches were necessary.
        rates=[self.timing[g,k,rate,mode,op,reduction] for g in self.groups]
        return harmonic_mean(rates) if all(rates) else None

    def samples_at(self,k,rate,mode):
        return [self.samples[g,i,k,rate,mode] for g,i in self.source if (g,i,k,rate,mode) in self.samples]

    def aggregate(self):
        self.index={}
        for k in (2,4):
            for rate in RATES:
                for mode in self.modes if rate==230 else self.main:
                    qs=self.samples_at(k,rate,mode)
                    if len(qs)!=len(self.source):
                        # A failed configuration has no pooled metric or throughput.
                        assert self.fps(k,rate,mode,'enc') is None
                        self.summary.append(dict(k=k,mbps=rate,mode=mode,scenes=len(qs),enc_fps='',
                            dec_fps=round(self.fps(k,rate,mode,'dec'),5),over_limit=0,base_over_limit=0,
                            failed=0,invalid=0))
                        self.index[k,rate,mode]=self.summary[-1]
                        continue
                    d=dict(k=k,mbps=rate,mode=mode,scenes=len(qs),
                           enc_fps=round(self.fps(k,rate,mode,'enc'),5),
                           dec_fps=round(self.fps(k,rate,mode,'dec'),5),
                           **{f:round(mean(float(q[f]) for q in qs),7)
                              for f in ('actual_mbps','bpp','psnr_db','ssim_y')},
                           peak_bytes=max(int(q['bytes']) for q in qs),
                           over_limit=sum(int(q['bytes'])>LIMIT for q in qs),
                           base_over_limit=sum(int(q['max_2k_component'])>1041666 for q in qs),
                           failed=sum(q['cinema_check']!='True' for q in qs),
                           invalid=sum(q['jpylyzer']!='True' for q in qs))
                    self.summary.append(d)
                    self.index[k,rate,mode]=d

    def match_rates(self):
        for k in (2,4):
            for (group,i),scene in self.source.items():
                test={m:self.samples[group,i,k,230,m] for m in self.main
                      if all((group,i,k,r,m) in self.samples for r in RATES if r<=230)}
                common=min(float(q['actual_mbps']) for q in test.values())
                for m,q in test.items():
                    # Use only the five targets up to and including 230 for this comparison.
                    series=[self.samples[group,i,k,r,m] for r in RATES if r<=230]
                    self.pairs.append(dict(corpus=group,k=k,frame=i,scene=scene,mode=m,
                        actual_mbps=q['actual_mbps'],target_psnr_db=q['psnr_db'],target_ssim=q['ssim_y'],
                        matched_mbps=common,matched_psnr_db=round(calc_score(series,common,'psnr_db'),6),
                        matched_ssim=round(calc_score(series,common,'ssim_y'),8)))

    def classify(self,k,dest):
        for name,modes in GROUPS.items():
            if modes[0] not in self.modes: continue
            # Select one setting per operation across both suites, never per image.
            best={op:max(modes,key=lambda m:self.fps(k,230,m,op) or 0) for op in ['enc','dec']}
            enc,dec=best.values()
            e,d=self.fps(k,230,enc,'enc'),self.fps(k,230,dec,'dec')
            q=self.index[k,230,enc]
            gate=q['over_limit']+q['base_over_limit']+q['invalid']
            failed=sum(a['command'][2]==MODES[enc][0] and int(a['command'][5])==k for a in self.failures)
            gate+=failed+int(e is None)
            dest.append(dict(k=k,implementation=name,grade='Hold' if gate else grade(min(e,d)),
                        failed_encoder_jobs=failed,enc_mode=enc if e else "",enc_fps=round(e,4) if e else '',enc_grade="Hold" if gate else grade(e),enc_speed_grade=grade(e) if e else '',
                        dec_mode=dec,dec_fps=round(d,4),dec_grade=grade(d),
                        psnr_db=q.get('psnr_db',''),ssim_y=q.get('ssim_y',''),actual_mbps=q.get('actual_mbps',''),
                        qc_flags=q['failed'],frame_overs=q['over_limit'],component_overs=q['base_over_limit']))

    def write(self):
        for name,data in [('timings',self.combined_times),('quality',self.quality),
                          ('decoder_deltas',self.deltas),('summary',self.summary),
                          ('equal_rate',self.pairs),('grades',self.grades+self.grades2)]:
            save(name,data,self.root)
        (self.root/'inputs.json').write_text(json.dumps(self.inputs,indent=2)+'\n')

if __name__=='__main__': Comparison().write()
