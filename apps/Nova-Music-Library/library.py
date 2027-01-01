import sqlite3, subprocess, json, os, hashlib
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor

DATA=Path(os.environ.get("XDG_DATA_HOME",Path.home()/".local/share"))/"nova-music-library"
EXT={".mp3",".flac",".wav",".ogg",".opus",".m4a",".aac",".wma",".aiff"}
FIELDS=("title","artist","album","genre","year","track","lyrics")
def connect(db=None):
    if db is None:
        DATA.mkdir(parents=True,exist_ok=True)
        db=DATA/"library.sqlite"
    c=sqlite3.connect(db,timeout=30)
    c.row_factory=sqlite3.Row
    c.executescript("""
    PRAGMA foreign_keys=ON;
    CREATE TABLE IF NOT EXISTS tracks(id INTEGER PRIMARY KEY,path TEXT UNIQUE NOT NULL,mtime INTEGER,size INTEGER,title TEXT,artist TEXT,album TEXT,genre TEXT,year TEXT,track TEXT,lyrics TEXT,duration REAL,cover INTEGER,rating INTEGER DEFAULT 0,plays INTEGER DEFAULT 0,added TEXT DEFAULT CURRENT_TIMESTAMP,last_played TEXT,edited INTEGER DEFAULT 0);
    CREATE TABLE IF NOT EXISTS folders(path TEXT PRIMARY KEY);
    CREATE TABLE IF NOT EXISTS playlists(id INTEGER PRIMARY KEY,name TEXT UNIQUE NOT NULL);
    CREATE TABLE IF NOT EXISTS members(playlist INTEGER REFERENCES playlists(id) ON DELETE CASCADE,track INTEGER REFERENCES tracks(id) ON DELETE CASCADE,position INTEGER,PRIMARY KEY(playlist,track));
    """)
    return c
def probe(p):
    st=p.stat()
    d=json.loads(subprocess.check_output(["ffprobe","-v","error","-show_format","-show_streams","-of","json",str(p)],timeout=20))
    fmt=d.get("format",{})
    if not any(s.get("codec_type")=="audio" for s in d.get("streams",[])): raise ValueError("No audio stream")
    t={k.lower():str(v) for k,v in fmt.get("tags",{}).items()}
    # FFmpeg exposes USLT frames as lyrics or language-qualified lyrics-eng.
    lyrics=next((t[k] for k in ("lyrics","unsyncedlyrics","uslt","lyrics-eng","lyrics-und") if t.get(k)), "")
    if not lyrics:lyrics=next((v for k,v in t.items() if k.startswith(("lyrics-","uslt-")) and v),"")
    return (str(p),st.st_mtime_ns,st.st_size,t.get("title") or p.stem,t.get("artist",""),t.get("album",""),t.get("genre",""),t.get("date",t.get("year","")),t.get("track",""), lyrics,float(fmt.get("duration",0) or 0),int(any(s.get("disposition",{}).get("attached_pic") for s in d.get("streams",[]))))
def scan(folders,db=None):
    c=connect(db)
    existing={r["path"]:(r["mtime"],bool(r["lyrics"]),bool(r["edited"])) for r in c.execute("SELECT path,mtime,lyrics,edited FROM tracks")}
    found=set()
    for folder in folders:
        for p in Path(folder).expanduser().rglob("*"):
            try:
                if p.is_file() and p.suffix.lower() in EXT: found.add(p.resolve())
            except OSError: pass
    changed=[]
    for p in sorted(found):
        try:
            old=existing.get(str(p))
            if old is None or old[0]!=p.stat().st_mtime_ns or (p.suffix.lower()==".mp3" and not old[1] and not old[2]): changed.append(p)
        except OSError: pass
    def safe(p):
        try: return probe(p)
        except Exception: return None
    failures=0
    with ThreadPoolExecutor(max_workers=4) as pool:
        for row in pool.map(safe,changed):
            if row is None: failures+=1; continue
            c.execute("""INSERT INTO tracks(path,mtime,size,title,artist,album,genre,year,track,lyrics,duration,cover) VALUES(?,?,?,?,?,?,?,?,?,?,?,?)
            ON CONFLICT(path) DO UPDATE SET mtime=excluded.mtime,size=excluded.size,duration=excluded.duration,cover=excluded.cover,
            title=CASE WHEN edited THEN tracks.title ELSE excluded.title END,artist=CASE WHEN edited THEN tracks.artist ELSE excluded.artist END,
            album=CASE WHEN edited THEN tracks.album ELSE excluded.album END,genre=CASE WHEN edited THEN tracks.genre ELSE excluded.genre END,
            year=CASE WHEN edited THEN tracks.year ELSE excluded.year END,track=CASE WHEN edited THEN tracks.track ELSE excluded.track END,
            lyrics=CASE WHEN edited THEN tracks.lyrics ELSE excluded.lyrics END""",row)
    c.commit(); c.close()
    return len(found),failures
def cover_path(row):
    cache=DATA/"covers"; cache.mkdir(parents=True,exist_ok=True)
    p=cache/(hashlib.sha256((row["path"]+str(row["mtime"])).encode()).hexdigest()+".jpg")
    if p.exists(): return str(p)
    if not row["cover"]:
        for name in ("cover.jpg","folder.jpg","cover.png","folder.png"):
            q=Path(row["path"]).parent/name
            if q.is_file(): return str(q)
        return ""
    try:
        subprocess.run(["ffmpeg","-nostdin","-v","error","-y","-i",row["path"],"-map","0:v:0","-frames:v","1","-vf","scale=520:520:force_original_aspect_ratio=decrease","-threads","1",str(p)],check=True,timeout=12,capture_output=True)
        return str(p)
    except Exception: return ""
def fmt(sec):
    sec=max(0,int(sec or 0));return f"{sec//60}:{sec%60:02d}"
