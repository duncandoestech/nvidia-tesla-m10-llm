"""test page = the game + a script that shows random scenes and writes the truth into the window title"""
t = open("../tetris.html").read(); i = t.rindex("</body>")
js = r'''<script>
let N=0; const A64='ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789-_', IX='.IOTSZJL', pk=f=>{let o='';for(let i=0;i<200;i+=2)o+=A64[8*IX.indexOf(f[i]||'.')+IX.indexOf(f[i+1]||'.')];return o}; const RI=n=>Math.floor(Math.random()*n), TY=Object.keys(SHAPES);
function scene(){
  N++; const kind=N%8; hideOverlay(); G.board=emptyBoard(); const top=RI(4)==0?-3:RI(17);
  for(let c=0;c<10;c++){const h=Math.max(0,Math.min(16,top+RI(6)-4)); for(let r=0;r<h;r++) if(r==h-1||Math.random()<.85) G.board[19-r][c]=TY[RI(7)];}
  for(let y=0;y<20;y++) if(G.board[y].every(x=>x)) G.board[y][RI(10)]=null;
  G.score=RI(4)==0?RI(10):RI([100,5000,90000,900000][RI(4)]); G.lines=RI(150); G.level=1+RI(15); G.hold=TY[RI(7)]; G.canHold=Math.random()<.6; G.queue=[0,0,0,0,0].map(()=>TY[RI(7)]);
  let ok=false; while(!ok){const ty=TY[RI(7)]; let m=cloneM(SHAPES[ty]); const spawn=Math.random()<.6; let y=spawn?(ty=="I"?-1:-1)+RI(2):RI(12), x=ty=="O"?4:3; if(!spawn){for(let k=RI(4);k>0;k--) m=rotateM(m,1); x=RI(10)-1;}
    if(!collides(m,x,y)&&m.some((r,j)=>r.some(v=>v)&&y+j>=0)){G.cur={type:ty,m:m,x:x,y:y,rot:0}; ok=true;}}
  G.gravAcc=-1e12; G.lockTimer=-1e12; G.shakeUntil=0; updateHUD(); drawSide();
  G.state="playing"; const cur=[]; G.cur.m.forEach((r,j)=>r.forEach((v,i)=>{if(v&&G.cur.y+j>=0)cur.push([G.cur.x+i,19-G.cur.y-j])}));
  if(kind>=4&&kind<7){G.state="paused"; showOverlay("paused");} if(kind==7){G.state="over"; showOverlay("over");}
  requestAnimationFrame(()=>requestAnimationFrame(()=>{document.title="TETRIS "+JSON.stringify({n:N,st:G.state,s:G.score,l:G.lines,v:G.level,h:G.hold,q:G.queue.slice(0,3).join(""),t:G.cur.type,c:cur,b:pk(G.board.flat())});}));
}
setInterval(scene,350); scene();
</script>'''
open("testpage.html", "w").write(t[:i] + js + t[i:])
