import json,threading,tkinter as tk
from pathlib import Path
from tkinter import ttk,messagebox
from presence import DiscordIPCClient,SocialSDKBridge
HERE=Path(__file__).resolve().parent;CFG=HERE/"config.json";BRIDGE=HERE/"native"/"build"/"Release"/"chefpresence_bridge.exe"
DEFAULT={"application_id":"","display_name":"ChefPresence","details":"Custom activity text","state":"","use_custom_name":True}
class App:
 def __init__(self,root):
  self.root=root;root.title("ChefPresence");root.geometry("700x640");root.minsize(620,580);root.configure(bg="#101116")
  try:self.cfg={**DEFAULT,**json.loads(CFG.read_text(encoding="utf-8"))}
  except Exception:self.cfg=DEFAULT.copy()
  self.rpc=DiscordIPCClient();self.bridge=None;self.busy=False;self.style();self.ui();self.preview();root.protocol("WM_DELETE_WINDOW",self.close)
 def style(self):
  s=ttk.Style();s.theme_use("clam");s.configure("TEntry",fieldbackground="#20222d",foreground="#f5f2ff",insertcolor="white",padding=9)
  s.configure("TLabel",background="#101116",foreground="#efedf6");s.configure("Muted.TLabel",background="#101116",foreground="#9997a8")
  s.configure("Header.TLabel",background="#101116",foreground="white",font=("Segoe UI Semibold",23))
  s.configure("TButton",background="#8b72ff",foreground="white",padding=10);s.map("TButton",background=[("active","#a18eff")])
  s.configure("Secondary.TButton",background="#292b37",foreground="white",padding=10);s.configure("TCheckbutton",background="#101116",foreground="#ddd9e8")
 def field(self,p,label,var):
  ttk.Label(p,text=label).pack(anchor="w",pady=(11,5));ttk.Entry(p,textvariable=var).pack(fill="x")
 def ui(self):
  p=tk.Frame(self.root,bg="#101116",padx=28,pady=24);p.pack(fill="both",expand=True)
  ttk.Label(p,text="ChefPresence",style="Header.TLabel").pack(anchor="w")
  ttk.Label(p,text="Make your Discord activity say what you want.",style="Muted.TLabel").pack(anchor="w",pady=(3,18))
  card=tk.Frame(p,bg="#1b1d27",padx=18,pady=16);card.pack(fill="x")
  tk.Label(card,text="LIVE PREVIEW",bg="#1b1d27",fg="#a99aff",font=("Segoe UI Semibold",8)).pack(anchor="w")
  self.pt=tk.Label(card,bg="#1b1d27",fg="white",font=("Segoe UI Semibold",13));self.pt.pack(anchor="w",pady=(8,3))
  self.pd=tk.Label(card,bg="#1b1d27",fg="#d1cedd",wraplength=600,justify="left");self.pd.pack(anchor="w")
  self.ps=tk.Label(card,bg="#1b1d27",fg="#9997a8",wraplength=600,justify="left");self.ps.pack(anchor="w",pady=(4,0))
  self.app=tk.StringVar(value=self.cfg["application_id"]);self.name=tk.StringVar(value=self.cfg["display_name"])
  self.details=tk.StringVar(value=self.cfg["details"]);self.state=tk.StringVar(value=self.cfg["state"]);self.custom=tk.BooleanVar(value=self.cfg["use_custom_name"])
  self.field(p,"Discord Application ID",self.app)
  ttk.Label(p,text="Create an application in the Discord Developer Portal and paste its ID.",style="Muted.TLabel").pack(anchor="w",pady=(4,0))
  self.field(p,"Displayed activity name",self.name);ttk.Checkbutton(p,text="Override displayed name (requires official Social SDK bridge)",variable=self.custom,command=self.preview).pack(anchor="w",pady=(7,0))
  self.field(p,"Activity details",self.details);self.field(p,"Activity state",self.state)
  for v in (self.app,self.name,self.details,self.state):v.trace_add("write",lambda *_:self.preview())
  row=tk.Frame(p,bg="#101116");row.pack(fill="x",pady=(18,8))
  self.apply=ttk.Button(row,text="Apply to Discord",command=self.apply_presence);self.apply.pack(side="left")
  ttk.Button(row,text="Clear activity",style="Secondary.TButton",command=self.clear).pack(side="left",padx=8)
  ttk.Button(row,text="Save settings",style="Secondary.TButton",command=self.save).pack(side="right")
  self.status=ttk.Label(p,text="Not connected",style="Muted.TLabel");self.status.pack(anchor="w",pady=(9,0))
  ttk.Label(p,text="Chef-powered • Local Discord connection • No account token required",style="Muted.TLabel").pack(anchor="w",pady=(5,0))
 def values(self):return {"application_id":self.app.get().strip(),"display_name":self.name.get().strip(),"details":self.details.get().strip(),"state":self.state.get().strip(),"use_custom_name":bool(self.custom.get())}
 def preview(self):
  d=self.values();self.pt.configure(text="Playing "+(d["display_name"] if d["use_custom_name"] else "ChefPresence"));self.pd.configure(text=d["details"]);self.ps.configure(text=d["state"])
 def status_text(self,msg,error=False):self.status.configure(text=msg,foreground="#ff8b9b" if error else "#aaa7b8")
 def save(self):
  try:CFG.write_text(json.dumps(self.values(),indent=2,ensure_ascii=False),encoding="utf-8");self.status_text("Settings saved.")
  except OSError as e:messagebox.showerror("Save failed",str(e))
 def apply_presence(self):
  d=self.values()
  if self.busy:return
  if not d["application_id"].isdigit():messagebox.showerror("Application ID","Enter the numeric Application ID from Discord Developer Portal.");return
  self.busy=True;self.apply.configure(state="disabled");self.status_text("Connecting…")
  threading.Thread(target=self.worker,args=(d,),daemon=True).start()
 def worker(self,d):
  try:
   if d["use_custom_name"]:
    self.bridge=SocialSDKBridge(BRIDGE,d["application_id"])
    if self.bridge.available:self.bridge.set_activity(d["display_name"],d["details"],d["state"]);msg="Custom name and text sent via Discord Social SDK."
    else:self.rpc.set_activity(d["application_id"],d["details"],d["state"]);msg="Details/state applied. Build the Social SDK bridge to override the displayed name."
   else:self.rpc.set_activity(d["application_id"],d["details"],d["state"]);msg="Details/state applied using standard Discord RPC."
   CFG.write_text(json.dumps(d,indent=2,ensure_ascii=False),encoding="utf-8")
   self.root.after(0,lambda:self.finish(msg))
  except Exception as e:self.root.after(0,lambda:self.finish(str(e),True))
 def finish(self,msg,error=False):self.busy=False;self.apply.configure(state="normal");self.status_text(msg,error)
 def clear(self):
  def run():
   try:
    if self.bridge:self.bridge.clear_activity()
    self.rpc.clear_activity();self.root.after(0,lambda:self.status_text("Activity cleared."))
   except Exception as e:self.root.after(0,lambda:self.status_text(str(e),True))
  threading.Thread(target=run,daemon=True).start()
 def close(self):
  if self.bridge:self.bridge.close()
  self.rpc.close();self.root.destroy()
if __name__=="__main__":
 r=tk.Tk();App(r);r.mainloop()
