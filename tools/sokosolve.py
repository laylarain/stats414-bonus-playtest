import sys
from collections import deque
def solve(rows):
    walls=set();goals=set();boxes=set();player=None
    for r,l in enumerate(rows):
        for c,ch in enumerate(l):
            if ch=='#':walls.add((r,c))
            if ch in '.+*':goals.add((r,c))
            if ch in '$*':boxes.add((r,c))
            if ch in '@+':player=(r,c)
    start=(player,frozenset(boxes));seen={start:None};q=deque([start])
    D={'u':(-1,0),'d':(1,0),'l':(0,-1),'r':(0,1)}
    while q:
        s=q.popleft();p,b=s
        if b<=goals and len(b)==len(goals) or (b and b<=goals): 
            path=[];
            while seen[s]: s,m=seen[s];path.append(m)
            return ''.join(reversed(path))
        for m,(dr,dc) in D.items():
            n=(p[0]+dr,p[1]+dc)
            if n in walls:continue
            nb=b
            if n in b:
                n2=(n[0]+dr,n[1]+dc)
                if n2 in walls or n2 in b:continue
                nb=(b-{n})|{n2}; m=m.upper()
            ns=(n,nb)
            if ns not in seen: seen[ns]=(s,m); q.append(ns)
lvl=[" #####","##  .#","# $#.#","#    ##","## #  #"," #$ @ #"," #   ##"," #####"]
print('orig',len(solve(lvl)))
import itertools
B=[(2,2),(5,2)];G=[(1,4),(2,4)]
for b in B:
  for g in G:
    L=[list(x) for x in lvl]; L[b[0]][b[1]]=' '; L[g[0]][g[1]]=' '
    rows=[''.join(x) for x in L]; s=solve(rows); print('remove box',b,'goal',g,len(s),s); print('\n'.join(rows))
