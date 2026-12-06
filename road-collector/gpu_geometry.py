"""Optional CUDA vectorized candidate geometry; no GPU dependency on CPU path."""
import math

def vector_candidates(a, features, radius, xp):
    pairs=[(p,q,f) for f in features for p,q in zip(f['coords'],f['coords'][1:]) if p is not None and q is not None]
    if not pairs:return []
    lat,lon=float(a['lat']),float(a['lon']); scale=111320*math.cos(math.radians(lat))
    result=[]
    for start in range(0,len(pairs),65536):
        batch=pairs[start:start+65536]
        v=xp.asarray([[p[0],p[1],q[0],q[1]] for p,q,_ in batch],dtype=xp.float64)
        wrap=lambda x:(x+180)%360-180
        x=wrap(v[:,0]-lon)*scale;y=(v[:,1]-lat)*111320
        dl=wrap(v[:,2]-v[:,0]);dx=dl*scale;dy=(v[:,3]-v[:,1])*111320
        length=xp.hypot(dx,dy);safe=xp.maximum(length,1e-30)
        lo=xp.minimum(.45,10/safe);hi=1-lo
        t=xp.clip(-(x*dx+y*dy)/(safe*safe),lo,hi)
        ts=xp.stack((t,xp.full_like(t,.5),lo,hi),axis=1)
        dist=xp.hypot(x[:,None]+ts*dx[:,None],y[:,None]+ts*dy[:,None])
        valid=(length[:,None]>=24)&(length[:,None]<=100000)&(dist<=radius)
        i,j=xp.nonzero(valid); u=ts[i,j]
        vals=xp.stack((i,dist[i,j],v[i,1]+u*(v[i,3]-v[i,1]),wrap(v[i,0]+u*dl[i]),xp.degrees(xp.arctan2(dx[i],dy[i]))%360,u),axis=1)
        seen=set()
        for k,d,plat,plon,h,tval in vals.tolist():
            k=int(k)
            if (k,tval) in seen:continue
            seen.add((k,tval));p,q,f=batch[k];result.append((d,plat,plon,h,p,q,f))
    return sorted(result,key=lambda x:(x[0],x[1],x[2],x[6]['id']))

class GeometryBackend:
    def __init__(self,mode,emit,cpu):
        self.cpu=cpu;self.emit=emit;self.xp=None;self.mode=mode
        if mode=='CPU':return
        try:
            import cupy as cp
            if cp.cuda.runtime.getDeviceCount()<1:raise RuntimeError('No CUDA device')
            cp.asarray([1.0]).sum().item()
            self.xp=cp;emit('log','CUDA geometry available (float64); small batches use CPU in Auto mode.')
        except Exception as e:emit('log',f'CUDA unavailable; using CPU: {e}')
    def __call__(self,a,features,radius):
        if self.xp is not None and (self.mode=='CUDA' or sum(max(0,len(f['coords'])-1) for f in features)>=4096):
            try:return vector_candidates(a,features,radius,self.xp)
            except Exception as e:
                self.emit('log',f'CUDA geometry failed; switching to CPU: {e}');self.xp=None
        return self.cpu(a,features,radius)
