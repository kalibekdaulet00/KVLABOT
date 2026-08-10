import os,sqlite3,random,math,datetime,threading,time,requests
from flask import Flask,request
TOKEN=os.getenv("BOT_TOKEN",""); URL=os.getenv("SERVICE_URL","").rstrip("/"); OWNER="dauka_ae"; DB="kfla.db"
app=Flask(__name__)
def con():
 c=sqlite3.connect(DB,check_same_thread=False); c.row_factory=sqlite3.Row; return c
def init():
 c=con(); c.executescript("""CREATE TABLE IF NOT EXISTS clubs(name TEXT PRIMARY KEY,rating INTEGER,played INT DEFAULT 0,wins INT DEFAULT 0,draws INT DEFAULT 0,losses INT DEFAULT 0,gf INT DEFAULT 0,ga INT DEFAULT 0,pts INT DEFAULT 0);
CREATE TABLE IF NOT EXISTS players(club TEXT,name TEXT,position TEXT DEFAULT 'FW',rating INT DEFAULT 60,played INT DEFAULT 0,goals INT DEFAULT 0,assists INT DEFAULT 0,def_actions INT DEFAULT 0,saves INT DEFAULT 0,yellow INT DEFAULT 0,red INT DEFAULT 0,mvp INT DEFAULT 0,PRIMARY KEY(club,name));
CREATE TABLE IF NOT EXISTS matches(id INTEGER PRIMARY KEY,round INT,home TEXT,away TEXT,hr INT,ar INT,hg INT,ag INT,events TEXT,played INT DEFAULT 0);
CREATE TABLE IF NOT EXISTS admins(username TEXT PRIMARY KEY);
CREATE TABLE IF NOT EXISTS settings(k TEXT PRIMARY KEY,v TEXT);""")
 # Safe migration for existing databases
 for col,typ,default in [("position","TEXT","'FW'"),("def_actions","INT","0"),("saves","INT","0")]:
  try: c.execute(f"ALTER TABLE players ADD COLUMN {col} {typ} DEFAULT {default}")
  except sqlite3.OperationalError: pass
 c.execute("UPDATE players SET rating=60 WHERE rating IS NULL OR rating<60")
 c.execute("UPDATE players SET rating=120 WHERE rating>120")
 c.execute("INSERT OR IGNORE INTO admins VALUES(?)",(OWNER,)); c.commit(); c.close()
def tg(m,d): return requests.post(f"https://api.telegram.org/bot{TOKEN}/{m}",json=d,timeout=15).json()
def send(cid,t): tg("sendMessage",{"chat_id":cid,"text":t})
def admin(u): return (u.get("from",{}).get("username") or "").lower().lstrip("@") in [r["username"].lower() for r in con().execute("select username from admins")]
def owner(u): return (u.get("from",{}).get("username") or "").lower().lstrip("@")==OWNER
def setting(k,v=None):
 c=con()
 if v is None:
  r=c.execute("select v from settings where k=?",(k,)).fetchone(); c.close(); return r["v"] if r else None
 c.execute("insert into settings(k,v) values(?,?) on conflict(k) do update set v=excluded.v",(k,str(v))); c.commit(); c.close()
def gen():
 c=con(); clubs=[r["name"] for r in c.execute("select name from clubs order by rowid")]
 if len(clubs)!=15: c.close(); return "❌ Дәл 15 клуб керек."
 arr=clubs+["BYE"]; rounds=[]
 for n in range(15):
  g=[]
  for i in range(8):
   a,b=arr[i],arr[-1-i]
   if a!="BYE" and b!="BYE": g.append((a,b) if n%2==0 else (b,a))
  rounds.append(g); arr=[arr[0],arr[-1]]+arr[1:-1]
 games=rounds+[[ (b,a) for a,b in x] for x in rounds]; c.execute("delete from matches")
 for rnd,gs in enumerate(games,1):
  for h,a in gs:
   hr=c.execute("select rating from clubs where name=?",(h,)).fetchone()["rating"]; ar=c.execute("select rating from clubs where name=?",(a,)).fetchone()["rating"]
   c.execute("insert into matches(round,home,away,hr,ar) values(?,?,?,?,?)",(rnd,h,a,hr,ar))
 c.commit(); c.close(); setting("auto","1"); setting("next",(datetime.datetime.now(datetime.timezone.utc)+datetime.timedelta(days=1)).isoformat()); return "✅ 30 тур / 210 матч дайын. Күніне 1 тур."
def pois(l):
 L=math.exp(-l); k=0;p=1
 while p>L:k+=1;p*=random.random()
 return min(9,k-1)
def play(rnd):
 c=con(); ms=c.execute("select * from matches where round=? and played=0",(rnd,)).fetchall()
 if not ms:c.close();return None
 out=[]
 for m in ms:
  d=m["hr"]-m["ar"]; hg=pois(max(.2,1.35+max(-.5,min(.5,d/160)))); ag=pois(max(.2,1.05+max(-.4,min(.4,-d/180))))
  if random.random()<.05:hg=min(9,hg+random.randint(1,3))
  if random.random()<.05:ag=min(9,ag+random.randint(1,3))
  ev=[]
  for club,g in [(m["home"],hg),(m["away"],ag)]:
   ps=c.execute("select name from players where club=?",(club,)).fetchall()
   names=[x["name"] for x in ps] or [f"{club} ойыншысы {i}" for i in range(1,12)]
   for _ in range(g): ev.append((random.randint(2,90),random.choice(names),club))
  ev.sort(); et="\n".join(f"{x}|{y}|{z}" for x,y,z in ev)
  c.execute("update matches set hg=?,ag=?,events=?,played=1 where id=?",(hg,ag,et,m["id"]))
  for club in (m["home"],m["away"]): c.execute("update players set played=played+1 where club=?",(club,))
  for _,p,club in ev:
   c.execute("update players set goals=goals+1 where club=? and name=?",(club,p))
  for team,gf,ga in [(m["home"],hg,ag),(m["away"],ag,hg)]:
   w,dw,l,pts=(1,0,0,3) if gf>ga else ((0,1,0,1) if gf==ga else (0,0,1,0))
   c.execute("update clubs set played=played+1,wins=wins+?,draws=draws+?,losses=losses+?,gf=gf+?,ga=ga+?,pts=pts+? where name=?",(w,dw,l,gf,ga,pts,team))
  lines=[f"⚽ {m['home']} {hg}:{ag} {m['away']}",""]
  lines += [f"⚽ {mi}' — {p} ({cl})" for mi,p,cl in ev] or ["🥅 Гол жоқ."]
  out.append("\n".join(lines))
 c.commit();c.close();return out
def table():
 c=con();rs=c.execute("select * from clubs order by pts desc,gf-ga desc,gf desc").fetchall();c.close()
 return "🏆 KFLA КЕСТЕСІ\n\n"+"\n".join(f"{i}. {r['name']} | {r['pts']} ұпай | {r['played']} | {r['wins']}-{r['draws']}-{r['losses']} | {r['gf']}:{r['ga']}" for i,r in enumerate(rs,1))
def players():
 c=con();rs=c.execute("select * from players order by rating desc,goals desc").fetchall();c.close()
 return "⭐ ОЙЫНШЫ РЕЙТИНГІ\n\n"+"\n".join(f"{i}. {r['name']} ({r['club']}) — {r['position']} | ⭐{r['rating']} | ⚽{r['goals']} | 🎯{r['assists']} | 🧱{r['def_actions']} | 🧤{r['saves']} | 🎮{r['played']}" for i,r in enumerate(rs,1)) or "Ойыншы жоқ."
def profile(name):
 c=con();r=c.execute("select * from players where lower(name)=lower(?) order by rating desc",(name,)).fetchone();c.close()
 return (f"👤 {r['name']} — {r['club']}\n📍 Позиция: {r['position']}\n⭐ {r['rating']}/120\n🎮 Ойын: {r['played']}\n⚽ Гол: {r['goals']}\n🎯 Ассист: {r['assists']}\n🧱 Қорғаныс: {r['def_actions']}\n🧤 Сейв: {r['saves']}\n🟨 Сары: {r['yellow']}\n🟥 Қызыл: {r['red']}\n🏆 MVP: {r['mvp']}") if r else "Ойыншы табылмады."
def cal(r=None):
 c=con();q="select * from matches "+("where round=? " if r else "")+"order by round,id";rs=c.execute(q,(r,) if r else ()).fetchall();c.close()
 return "\n".join(([f"📅 {r}-ТУР",""] if r else ["📅 КҮНТІЗБЕ",""])+[f"{x['home']} — {x['away']}"+(f" {x['hg']}:{x['ag']}" if x["played"] else "") for x in rs]) or "Күнтізбе жоқ."
def recalc_rating(club,name):
 c=con(); r=c.execute("select * from players where club=? and name=?",(club,name)).fetchone()
 if not r: c.close(); return None
 pos=(r["position"] or "FW").upper()
 stat = r["goals"] if pos in ("FW","ST","ATT","FWD") else (r["assists"] if pos in ("MF","MID","CM","AM","DM") else (r["def_actions"] if pos in ("DF","DEF","CB","LB","RB") else r["saves"]))
 rating=60 + stat//3
 rating=max(60,min(120,rating))
 c.execute("update players set rating=? where club=? and name=?",(rating,club,name));c.commit();c.close();return rating

def handle(u,t):
 cid=u["message"]["chat"]["id"]
 if t in ("/start","/help"): return "🤖 KFLA\n/clubs /table /calendar /round 1 /players /player Аты\n\nАДМИН:\n/addclub Клуб | 80\n/removeclub Клуб\n/addplayer Клуб | Ойыншы | FW\n/removeplayer Клуб | Ойыншы\n/setrating Клуб | 95\n/setplayerrating Клуб | Ойыншы | 85\n/action Клуб | Ойыншы | goal/assist/defense/save | саны\n/generate\n/play 1\n/reset\n\nБасты админ: @dauka_ae"
 if t=="/table":return table()
 if t=="/players":return players()
 if t.startswith("/player "):return profile(t[8:].strip())
 if t=="/calendar":return cal()
 if t.startswith("/round "):
  try:return cal(int(t.split()[1]))
  except:return "Мысал /round 1"
 if t=="/clubs":
  c=con();rs=c.execute("select name,rating from clubs order by rating desc").fetchall();c.close();return "\n".join(f"{i}. {r['name']} — ⭐{r['rating']}" for i,r in enumerate(rs,1)) or "Клуб жоқ."
 if not admin(u): return "⛔ Тек админ."
 if t.startswith("/addclub "):
  try:n,r=[x.strip() for x in t[9:].split("|")];c=con();c.execute("insert into clubs values(?,?,?,?,?,?,?,?,?)",(n,int(r),0,0,0,0,0,0,0));c.commit();c.close();return "✅ Клуб қосылды."
  except:return "Формат: /addclub QAYRA | 95"
 if t.startswith("/removeclub "):
  n=t[12:].strip();c=con();c.execute("delete from players where club=?",(n,));c.execute("delete from clubs where name=?",(n,));c.execute("delete from matches where home=? or away=?",(n,n));c.commit();c.close();return "🗑 Клуб және ойыншылары өшірілді."
 if t.startswith("/addplayer "):
  try:
   p=[x.strip() for x in t[11:].split("|")];cl,n=p[:2];pos=p[2].upper() if len(p)>2 else "FW";c=con();c.execute("insert into players(club,name,position,rating) values(?,?,?,60)",(cl,n,pos));c.commit();c.close();return f"✅ {n} қосылды. Позиция: {pos}. Рейтинг ⭐60"
  except:return "Формат: /addplayer QAYRA | Arman | 75"
 if t.startswith("/removeplayer "):
  try:cl,n=[x.strip() for x in t[14:].split("|",1)];c=con();c.execute("delete from players where club=? and name=?",(cl,n));c.commit();c.close();return "🗑 Ойыншы өшірілді."
  except:return "Формат: /removeplayer QAYRA | Arman"
 if t.startswith("/setrating "):
  try:n,r=[x.strip() for x in t[11:].split("|")];c=con();c.execute("update clubs set rating=? where name=?",(int(r),n));c.commit();c.close();return "✅ Клуб рейтингі өзгерді."
  except:return "Формат: /setrating QAYRA | 95"
 if t.startswith("/setplayerrating "):
  try:n,r=[x.strip() for x in t[17:].split("|")];c=con();c.execute("update players set rating=? where name=?",(max(60,min(120,int(r))),n));c.commit();c.close();return "✅ Ойыншы рейтингі өзгерді."
  except:return "Формат: /setplayerrating Arman | 85"
 if t.startswith("/action "):
  try:
   cl,n,act,num=[x.strip() for x in t[8:].split("|")]; num=int(num); act=act.lower()
   c=con(); col={"goal":"goals","assist":"assists","defense":"def_actions","save":"saves"}.get(act)
   if not col:return "Әрекет: goal, assist, defense немесе save"
   c.execute(f"update players set {col}={col}+? where club=? and name=?",(num,cl,n));c.commit();c.close();rating=recalc_rating(cl,n)
   return f"✅ {n}: {act} +{num}. ⭐ Рейтинг: {rating}"
  except:return "Формат: /action QAYRA | Arman | goal | 3"
 if t=="/generate":return gen()
 if t.startswith("/play "):
  try:n=int(t.split()[1]);res=play(n);return "Бұл тур өткізілген." if not res else f"🔥 {n}-ТУР\n\n"+"\n\n".join(res)
  except:return "Мысал /play 1"
 if t=="/reset":
  c=con();c.execute("update clubs set played=0,wins=0,draws=0,losses=0,gf=0,ga=0,pts=0");c.execute("delete from matches");c.execute("delete from players where 1=0");c.commit();c.close();setting("auto","0");return "♻️ Маусым тазаланды."
 return "Түсінбедім."
def loop():
 while True:
  try:
   if setting("auto")=="1":
    n=setting("next")
    if n and datetime.datetime.now(datetime.timezone.utc)>=datetime.datetime.fromisoformat(n):
     c=con();r=c.execute("select min(round) x from matches where played=0").fetchone()["x"];c.close()
     if r:
      res=play(r); setting("next",(datetime.datetime.now(datetime.timezone.utc)+datetime.timedelta(days=1)).isoformat())
      chats=con().execute("select v from settings where k like 'chat_%'").fetchall()
      for x in chats:
       try:send(int(x["v"]),f"🔥 KFLA — {r}-ТУР\n\n"+"\n\n".join(res))
       except:pass
  except:pass
  time.sleep(30)
@app.get("/")
def home():return "KFLA OK"
@app.post("/webhook")
def wh():
 u=request.get_json() or {};m=u.get("message",{});t=(m.get("text") or "").strip()
 if m.get("chat",{}).get("id"):
  setting("chat_"+str(m["chat"]["id"]),m["chat"]["id"]);send(m["chat"]["id"],handle(u,t))
 return "ok"
if __name__=="__main__":
 init()
 if TOKEN and URL:
  try:tg("setWebhook",{"url":URL+"/webhook"})
  except:pass
 threading.Thread(target=loop,daemon=True).start();app.run(host="0.0.0.0",port=int(os.getenv("PORT","10000")))
