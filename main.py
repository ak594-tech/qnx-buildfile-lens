import os,json,time,urllib.request
D=[(-1,-1),(-1,1),(1,-1),(1,1)]
M=[[-1]*4 for _ in range(32)]
L=[[-1]*4 for _ in range(32)]
for i in range(32):
 r=i//4;f=2*(i%4)+r%2
 for d,(a,b) in enumerate(D):
  mr,mf=r+a,f+b;lr,lf=r+2*a,f+2*b
  if 0<=mr<8 and 0<=mf<8:M[i][d]=mr*4+mf//2
  if 0<=lr<8 and 0<=lf<8:L[i][d]=lr*4+lf//2
def rc(i):return i//4,2*(i%4)+(i//4)%2
def sq(i):
 r,f=rc(i);return "abcdefgh"[f]+str(r+1)
def ms(p):return "".join(sq(x) for x in p)
def ps(t):
 return [(int(t[i+1])-1)*4+("abcdefgh".index(t[i]))//2 for i in range(0,len(t),2)]
def iscap(m):return len(m)>2 or (len(m)>1 and abs(m[0]//4-m[1]//4)==2)
INF=10**9
DEPTH=8
LIM=5000
N=[0]
C=[LIM]
def cap(i,b,s,k,pre):
 res=[]
 for d in (range(4) if k else ((2,3) if s=='b' else (0,1))):
  m=M[i][d];l=L[i][d]
  if l<0 or m<0:continue
  if b[m]!='.' and b[m].lower()!=s and b[l]=='.':
   sv=b[m];p=b[i];b[m]='.';b[i]='.';b[l]=p;cr=False
   if not k and ((s=='b' and l>=28) or (s=='w' and l<4)):
    b[l]=p.upper();cr=True
   if cr:res.append(pre+[l])
   else:res.extend(cap(l,b,s,k,pre+[l]))
   b[l]='.';b[i]=p;b[m]=sv
 return res if res else [pre]
def gm(b,s):
 a=[]
 for i in range(32):
  p=b[i]
  if p!='.' and p.lower()==s:a.extend(cap(i,b,s,p.isupper(),[i]))
 a=[x for x in a if len(x)>1]
 if a:return a
 q=[]
 for i in range(32):
  p=b[i]
  if p!='.' and p.lower()==s:
   for d in (range(4) if p.isupper() else ((2,3) if s=='b' else (0,1))):
    j=M[i][d]
    if j>=0 and b[j]=='.':q.append([i,j])
 return q
def ap(b,p,s):
 b=b[:];x=b[p[0]];b[p[0]]='.'
 for u,v in zip(p,p[1:]):
  ur,uf=rc(u);vr,vf=rc(v)
  if abs(ur-vr)==2:
   mr=(ur+vr)//2;mf=(uf+vf)//2;b[mr*4+mf//2]='.'
 z=p[-1]
 if not x.isupper() and ((s=='b' and z>=28) or (s=='w' and z<4)):x=x.upper()
 b[z]=x
 return b
def ev(b,s):
 t=0
 for i,p in enumerate(b):
  if p=='.':continue
  r,f=rc(i);c=(3-abs(r-3.5)-abs(f-3.5))*2
  if p.lower()=='b':t+=(175 if p=='B' else 100)+(0 if p=='B' else r*4)+c
  else:t-=(175 if p=='W' else 100)+(0 if p=='W' else (7-r)*4)+c
 return int(t) if s=='b' else int(-t)
def se(b,s,d,al,be,pl,nc):
 N[0]+=1
 mv=gm(b,s)
 if pl>=400:return (-INF+pl) if not mv else 0
 if nc>=40:return 0
 if not mv:return -INF+pl
 if N[0]>C[0]:return ev(b,s)
 if d<=0 and not any(iscap(x) for x in mv):return ev(b,s)
 mv.sort(key=lambda x:(not iscap(x),-len(x),ms(x)))
 v2=-INF
 for m in mv:
  v=-se(ap(b,m,s),'w' if s=='b' else 'b',d if iscap(m) else d-1,-be,-al,pl+1,0 if iscap(m) else nc+1)
  if v>v2:v2=v
  if v>al:al=v
  if al>=be or N[0]>C[0]:break
 return v2
def choose(b,s,legal,g,pl,nc):
 mv=[ps(x) for x in legal]
 if not mv:return None
 mv.sort(key=lambda x:(not iscap(x),-len(x),ms(x)))
 pc=max(1,LIM//len(mv))
 bs=-INF;bm=None;al=-INF
 for m in mv:
  N[0]=0;C[0]=pc
  v=-se(ap(b,m,s),'w' if s=='b' else 'b',DEPTH if iscap(m) else DEPTH-1,-INF,-al,pl+1,0 if iscap(m) else nc+1)
  if v>bs or (bm is not None and v==bs and ((g%2==0 and ms(m)<ms(bm)) or (g%2 and ms(m)>ms(bm)))):
   bs=v;bm=m
  if v>al:al=v
 return ms(bm)
def post(u,o,rt=1):
 for t in range(rt):
  try:
   q=urllib.request.Request(u,json.dumps(o).encode(),{'Content-Type':'application/json'})
   with urllib.request.urlopen(q,timeout=8) as r:return json.loads(r.read().decode())
  except Exception:
   if t==rt-1:raise
   time.sleep(.15)
def main():
 u=os.environ['MAKEFUN_ENV_URL'].rstrip('/')
 while True:
  g=post(u+'/game',{},3)
  while True:
   st=g.get('status')
   if st=='done':return
   if st=='over':break
   if st!='your_move':return
   try:gn=int(g.get('game'))
   except Exception:return
   p=g['position'].split();s=p[1][0].lower();ps0=g['position']
   m=choose(list(p[0]),s,g.get('legal_moves') or [],gn,g.get('plies',0),g.get('no_capture_plies',0))
   if not m:return
   try:g=post(u+'/move',{'game':gn,'move':m},1)
   except Exception:
    try:g=post(u+'/game',{},1)
    except Exception:return
    try:gn2=int(g.get('game'))
    except Exception:return
    if gn2==gn and g.get('position')==ps0:return
if __name__=='__main__':main()
