import base64,ctypes,ctypes.wintypes,json,os,socket,struct,subprocess,threading,uuid
from pathlib import Path
class PresenceError(RuntimeError):pass
def frame(op,p):
 b=json.dumps(p,ensure_ascii=False,separators=(",",":")).encode()
 return struct.pack("<II",op,len(b))+b
class DiscordIPCClient:
 def __init__(self):self.h=None;self.s=None;self.app=None;self.lock=threading.RLock()
 @property
 def connected(self):return self.h is not None or self.s is not None
 def read(self,n):
  out=b""
  while len(out)<n:
   if self.s:
    x=self.s.recv(n-len(out))
    if not x:raise PresenceError("Discord closed the IPC connection.")
   else:
    k=ctypes.WinDLL("kernel32",use_last_error=True)
    k.ReadFile.argtypes=[ctypes.wintypes.HANDLE,ctypes.c_void_p,ctypes.wintypes.DWORD,ctypes.POINTER(ctypes.wintypes.DWORD),ctypes.c_void_p]
    k.ReadFile.restype=ctypes.wintypes.BOOL
    buf=ctypes.create_string_buffer(n-len(out));got=ctypes.wintypes.DWORD()
    if not k.ReadFile(self.h,buf,len(buf),ctypes.byref(got),None) or not got.value:raise PresenceError("Discord IPC read failed.")
    x=buf.raw[:got.value]
   out+=x
  return out
 def write(self,b):
  if self.s:self.s.sendall(b);return
  k=ctypes.WinDLL("kernel32",use_last_error=True)
  k.WriteFile.argtypes=[ctypes.wintypes.HANDLE,ctypes.c_void_p,ctypes.wintypes.DWORD,ctypes.POINTER(ctypes.wintypes.DWORD),ctypes.c_void_p]
  k.WriteFile.restype=ctypes.wintypes.BOOL
  buf=ctypes.create_string_buffer(b);got=ctypes.wintypes.DWORD()
  if not k.WriteFile(self.h,buf,len(b),ctypes.byref(got),None) or got.value!=len(b):raise PresenceError("Discord IPC write failed.")
 def connect(self,app):
  app=str(app).strip()
  if not app.isdigit():raise PresenceError("Application ID must be numeric.")
  with self.lock:
   if self.connected and self.app==app:return
   self.close()
   if os.name=="nt":
    k=ctypes.WinDLL("kernel32",use_last_error=True)
    k.CreateFileW.argtypes=[ctypes.wintypes.LPCWSTR,ctypes.wintypes.DWORD,ctypes.wintypes.DWORD,ctypes.c_void_p,ctypes.wintypes.DWORD,ctypes.wintypes.DWORD,ctypes.wintypes.HANDLE]
    k.CreateFileW.restype=ctypes.wintypes.HANDLE
    bad=ctypes.wintypes.HANDLE(-1).value
    for i in range(10):
     h=k.CreateFileW(rf"\\?\pipe\discord-ipc-{i}",0xC0000000,0,None,3,0,None)
     if h!=bad:self.h=h;break
   else:
    for i in range(10):
     s=socket.socket(socket.AF_UNIX,socket.SOCK_STREAM)
     try:s.connect(f"/tmp/discord-ipc-{i}");self.s=s;break
     except OSError:s.close()
   if not self.connected:raise PresenceError("Discord desktop was not found. Open Discord and try again.")
   self.write(frame(0,{"v":1,"client_id":app}))
   head=self.read(8);op,n=struct.unpack("<II",head);reply=json.loads(self.read(n).decode())
   if op==2 or reply.get("evt")=="ERROR":self.close();raise PresenceError("Discord rejected the IPC handshake.")
   self.app=app
 def set_activity(self,app,details="",state=""):
  with self.lock:
   self.connect(app);a={"type":0}
   if details:a["details"]=str(details)[:128]
   if state:a["state"]=str(state)[:128]
   self.write(frame(1,{"cmd":"SET_ACTIVITY","args":{"pid":os.getpid(),"activity":a},"nonce":str(uuid.uuid4())}))
 def clear_activity(self):
  with self.lock:
   if self.connected:self.write(frame(1,{"cmd":"SET_ACTIVITY","args":{"pid":os.getpid(),"activity":None},"nonce":str(uuid.uuid4())}))
 def close(self):
  with self.lock:
   if self.s:self.s.close();self.s=None
   if self.h is not None:ctypes.WinDLL("kernel32",use_last_error=True).CloseHandle(self.h);self.h=None
   self.app=None
class SocialSDKBridge:
 def __init__(self,exe,app):self.exe=Path(exe);self.app=str(app);self.p=None;self.lock=threading.RLock()
 @property
 def available(self):return self.exe.is_file()
 def send(self,line):
  if not self.p or self.p.poll() is not None:
   if not self.available:raise PresenceError("Build the official Social SDK bridge first; see README.md.")
   self.p=subprocess.Popen([str(self.exe),self.app],stdin=subprocess.PIPE,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,text=True,creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0))
  self.p.stdin.write(line+"\n");self.p.stdin.flush()
 def set_activity(self,name,details="",state=""):
  fields=["SET"]+[base64.b64encode(str(x).encode()).decode() for x in (name,details,state)]
  with self.lock:self.send("\t".join(fields))
 def clear_activity(self):
  with self.lock:
   if self.p and self.p.poll() is None:self.send("CLEAR")
 def close(self):
  with self.lock:
   if self.p and self.p.poll() is None:
    try:self.send("QUIT");self.p.wait(timeout=2)
    except Exception:self.p.terminate()
   self.p=None
