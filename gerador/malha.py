import json,math,collections as C
import xml.etree.ElementTree as E
def dist(a,b): return math.hypot((a[0]-b[0])*111195,(a[1]-b[1])*111195*math.cos(math.radians(a[0])))
def rumo(a,b): return math.degrees(math.atan2((b[1]-a[1])*math.cos(math.radians(a[0])),b[0]-a[0]))%360
def coord(v,lat):
    v=(v or '').strip().replace(',','.')
    try: x=float(v)
    except ValueError: return None
    return x if (-25.5<x<-19.5 if lat else -53.5<x<-44) else None
def ler_der(f):
    R=[]
    for e in E.parse(f).getroot():
        if e.tag!='radares': continue
        r={c.tag:(c.text or '').strip() for c in e}; r['a']=float(r['KmInicial']); r['b']=float(r['KmFinal']); r['rod']=' '.join(r['Rodovia'].split())
        la,lo=coord(r.get('Latitude'),1),coord(r.get('Longitude'),0); r['pos']=(la,lo) if la and lo else None; R.append(r)
    return R
def juntar(paths):
    P=[[(y,x) for x,y in p] for p in paths]; L=P.pop(0)
    while P:
        op=[]
        for i,p in enumerate(P): op+=[(dist(L[-1],p[0]),i,0),(dist(L[-1],p[-1]),i,1),(dist(L[0],p[-1]),i,2),(dist(L[0],p[0]),i,3)]
        d,i,k=min(op)
        if d>400: return None
        p=P.pop(i)
        if k==0: L=L+p
        elif k==1: L=L+p[::-1]
        elif k==2: L=p+L
        else: L=p[::-1]+L
    return L
class Malha:
    def __init__(s,f,ancoras):
        s.t=C.defaultdict(list)
        for x in json.load(open(f)):
            a=x['attributes']; g=x.get('geometry')
            if not g or a['kmfinal'] is None or a['kmfinal']<=a['kminicial']: continue
            L=juntar(g['paths'])
            if L and len(L)>1: s.t[' '.join(a['rodovia'].split())].append([a['kminicial'],a['kmfinal'],L,None])
        for rod,T in s.t.items():
            T.sort(key=lambda t:t[0])
            for i,t in enumerate(T):   # orientacao: ponta que toca o trecho vizinho
                v=C.Counter()
                for u in T:
                    if u is t: continue
                    if abs(u[1]-t[0])<.02:
                        d=[min(dist(t[2][k],q) for q in(u[2][0],u[2][-1])) for k in(0,-1)]
                        if min(d)<150 and max(d)>300: v[d[0]<d[1]]+=1
                    if abs(u[0]-t[1])<.02:
                        d=[min(dist(t[2][k],q) for q in(u[2][0],u[2][-1])) for k in(0,-1)]
                        if min(d)<150 and max(d)>300: v[d[1]<d[0]]+=1
                for km,p in ancoras.get(rod,[]):
                    if t[0]<km<t[1]:
                        f_=(km-t[0])/(t[1]-t[0]); e=[dist(s.em(t[2],f_),p),dist(s.em(t[2][::-1],f_),p)]
                        if min(e)<500 and abs(e[0]-e[1])>300: v[e[0]<e[1]]+=1
                if v[False]>v[True]: t[2]=t[2][::-1]
                t[3]=sum(v.values())
    @staticmethod
    def em(L,f):
        S=[0]
        for a,b in zip(L,L[1:]): S.append(S[-1]+dist(a,b))
        x=f*S[-1]
        for i in range(len(L)-1):
            if S[i+1]>=x:
                k=(x-S[i])/((S[i+1]-S[i]) or 1); return tuple(L[i][j]+k*(L[i+1][j]-L[i][j]) for j in(0,1))
        return L[-1]
    def pos(s,rod,km):
        for a,b,L,_ in s.t.get(rod,[]):
            if a<=km<=b: return s.em(L,(km-a)/(b-a))
    def linha(s,rod,a,b,passo=.05):
        n=max(1,round((b-a)/passo)); P=[s.pos(rod,a+(b-a)*i/n) for i in range(n+1)]
        return P if all(P) else None
import re
ORI={'NORTE':'N','SUL':'S','LESTE':'L','OESTE':'O','N':'N','S':'S','L':'L','O':'O'}
def rodn(t):
    m=re.match(r'\s*([A-Z]+)\s*[- ]?\s*([\d/ ]+)',t or ''); return m[1]+' '+m[2].strip() if m else None
class Km:
    """km -> posicao: marcos oficiais a cada 1 km; entre eles segue o tracado. Sem marcos: tracado calibrado pelos radares fixos"""
    def __init__(s,malha,marcos,anc):
        s.M=malha; s.anc=anc; s.m=C.defaultdict(lambda:C.defaultdict(list)); s.cache={}
        for f in json.load(open(marcos,encoding='utf-8'))['features']:
            p=f['properties']; r=rodn(p['RODOVIA'])
            if not r or p['KM'] is None: continue
            x,y=f['geometry']['coordinates'][:2]
            if not(-25.5<y<-19.5 and -53.5<x<-44): continue
            s.m[r][ORI.get((p['SENTIDO'] or '').strip().upper(),'*')].append((float(p['KM']),(y,x)))
    def lista(s,rod,o):
        if (rod,o) in s.cache: return s.cache[(rod,o)]
        g=s.m.get(rod,{}); d={}
        for k in('*',o):
            for km,p in g.get(k,[]): d[km]=p
        if not d or o not in g and '*' not in g:
            for v in g.values():
                for km,p in v: d.setdefault(km,p)
        L=sorted(d.items())
        # tira marco fora do lugar: longe demais dos dois vizinhos para a diferenca de km
        B=[]
        for i,(k,p) in enumerate(L):
            v=[L[j] for j in(i-1,i+1) if 0<=j<len(L)]
            if v and all(dist(p,q)>(abs(k-kk)*1000*1.15+150) for kk,q in v): continue
            B.append((k,p))
        s.cache[(rod,o)]=B; return B
    def proj(s,rod,p):
        best=(1e9,0,0)
        for ti,(a,b,L,_) in enumerate(s.M.t.get(rod,[])):
            x=0
            for u,v in zip(L,L[1:]):
                d=dist(u,v); c=math.cos(math.radians(u[0])); vx,vy=(v[1]-u[1])*c,v[0]-u[0]; q=vx*vx+vy*vy
                k=max(0,min(1,(((p[1]-u[1])*c*vx+(p[0]-u[0])*vy)/q) if q else 0)); w=(u[0]+k*(v[0]-u[0]),u[1]+k*(v[1]-u[1])); e=dist(p,w)
                if e<best[0]: best=(e,ti,x+k*d)
                x+=d
        return best
    def pos(s,rod,km,o,sem=None):
        L=s.lista(rod,o)
        for (a,p),(b,q) in zip(L,L[1:]):
            if a<=km<=b and b-a<=3:
                e1,t1,x1=s.pj(rod,p); e2,t2,x2=s.pj(rod,q); f=(km-a)/(b-a); reto=tuple(p[i]+f*(q[i]-p[i]) for i in(0,1))
                if t1==t2 and e1<120 and e2<120 and .75<(x2-x1)/((b-a)*1000)<1.25:
                    T=s.M.t[rod][t1][2]; tot=sum(dist(u,v) for u,v in zip(T,T[1:])); return s.M.em(T,(x1+f*(x2-x1))/tot),'marco'
                return reto,'marco-reto'
        q=s.M.pos(rod,km)
        if not q: return None,None
        # calibracao: desvio de km medido nos radares fixos vizinhos
        A=[]
        for k,p in s.anc.get(rod,[]):
            if sem and (k,p)==sem or abs(k-km)>15: continue
            e,t,x=s.pj(rod,p)
            if e<200:
                a,b,T,_=s.M.t[rod][t]; tot=sum(dist(u,v) for u,v in zip(T,T[1:])); dv=a+(b-a)*x/tot-k
                if abs(dv)<3: A.append((abs(k-km),dv))
        if A:
            A.sort(); A=A[:3]; w=[1/(d+.3) for d,_ in A]; dv=sorted(x for _,x in A)[len(A)//2] if len(A)==3 else sum(a*b[1] for a,b in zip(w,A))/sum(w)
            r=s.M.pos(rod,km+dv)
            if r: return r,'radar%d'%min(9,int(A[0][0]))
        return q,'malha'
    def pj(s,rod,p):
        k=('p',rod,p)
        if k not in s.cache: s.cache[k]=s.proj(rod,p)
        return s.cache[k]
