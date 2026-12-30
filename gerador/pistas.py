import heapq
from malha import *
class Pistas:
    """Traca cada pista (Norte/Sul) de uma rodovia pelo mapa, ancorada em pontos de km conhecidos"""
    def __init__(s,vias,ref,anc):   # anc: {'N':{km:pos},'S':{km:pos}}
        s.G=C.defaultdict(list); s.X={}; W=[w for w in vias if w['type']=='way' and ref in w['tags'].get('ref','').split(';') and not w['tags']['highway'].endswith('_link')]
        for w in W:
            g=[(p['lat'],p['lon']) for p in w['geometry']]; n=w['nodes']
            for a,b,p,q in zip(n,n[1:],g,g[1:]):
                s.X[a],s.X[b]=p,q; s.G[a].append((b,dist(p,q)))
                if w['tags'].get('oneway')!='yes': s.G[b].append((a,dist(p,q)))
        s.T={}
        for o,A in anc.items():
            L=[(k,p) for k,p in sorted(A.items()) if s.perto(p,1)[0][0]<60]; s.T[o]=[]; i=0
            while i<len(L)-1:
                for j in range(i+1,len(L)):   # pula ancora que nao encaixa
                    (a,p),(b,q)=L[i],L[j]; r=s.rota(p,q,(b-a)*1400+800) if o=='S' else s.rota(q,p,(b-a)*1400+800)
                    if r and abs(r[0]/1000/(b-a)-1)<max(.12,.15/(b-a)): s.T[o].append((a,b,r[1] if o=='S' else r[1][::-1],r[0]/1000/(b-a))); break
                else: j=i+1
                i=j
    def perto(s,p,k): return heapq.nsmallest(k,((dist(p,q),i) for i,q in s.X.items()))
    def rota(s,p,q,teto):
        fim={i for d,i in s.perto(q,12) if d<100}; H=[(d,n,i,None) for n,(d,i) in enumerate(s.perto(p,12)) if d<100]; heapq.heapify(H); pai={}; c=99
        while H:
            d,_,i,pr=heapq.heappop(H)
            if i in pai: continue
            pai[i]=pr
            if i in fim:
                P=[i]
                while pai[P[-1]] is not None: P.append(pai[P[-1]])
                return d,[s.X[k] for k in P[::-1]]
            if d>teto: return None
            for j,l in s.G[i]:
                if j not in pai: c+=1; heapq.heappush(H,(d+l,c,j,i))
    def pos(s,km,o):
        for a,b,L,_ in s.T.get(o,[]):
            if a<=km<=b: return Malha.em(L,(km-a)/(b-a))
