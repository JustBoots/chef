"""Native Chef commands: portable system, file, and defensive security utilities."""
import base64
import datetime as dt
import hashlib
import json
import os
import platform
import re
import shutil
import socket
import ssl
import statistics
import subprocess
import time
import uuid
from pathlib import Path
from urllib.parse import urlparse


COMMANDS = {
    "cp", "mv", "rmdir", "rmdir", "ln", "readlink", "realpath",
    "basename", "dirname", "file", "stat", "du", "df", "findfiles",
    "grep", "head", "tail", "wc", "sort", "uniq", "cut", "tr",
    "env", "printenv", "whoami", "hostname", "uname", "date",
    "uptime", "whichall", "ps", "kill", "where", "ipconfig",
    "netinfo", "dns", "portcheck", "ports", "tlsinfo", "httphead",
    "hash", "hashes", "verifyhash", "strings", "hexdump", "base64",
    "urlencode", "urldecode", "uuid", "json", "calc", "diff",
}


def run(manager, name, args, interpreter):
    emit = lambda value="": manager.emit(interpreter, value)
    cwd = interpreter.current_directory
    path = lambda value: manager.resolve_path(value, interpreter)
    def need(count, usage):
        if len(args) < count:
            raise manager_error(f"Usage: {usage}")
    def read_text(p):
        try:
            return p.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            raise manager_error(f"Not a UTF-8 text file: {p}")
    def manager_error(message):
        from commands import CommandError
        return CommandError(message)

    if name == "cp":
        need(2, "cp <source> <destination>")
        src, dst = path(args[0]), path(args[1])
        if src.is_dir():
            if dst.exists() and dst.is_dir(): dst = dst / src.name
            shutil.copytree(src, dst, dirs_exist_ok=True)
        else:
            dst.parent.mkdir(parents=True, exist_ok=True); shutil.copy2(src, dst)
    elif name == "mv":
        need(2, "mv <source> <destination>")
        src, dst = path(args[0]), path(args[1]); dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.move(str(src), str(dst))
    elif name == "rmdir":
        need(1, "rmdir <directory>")
        for item in args: path(item).rmdir()
    elif name == "ln":
        need(2, "ln <target> <link> [--symbolic]")
        target, link = path(args[0]), path(args[1]); link.parent.mkdir(parents=True, exist_ok=True)
        if "--symbolic" in args or "-s" in args: link.symlink_to(target, target_is_directory=target.is_dir())
        else: shutil.copy2(target, link)
    elif name in ("readlink", "realpath", "basename", "dirname"):
        need(1, f"{name} <path>")
        p = path(args[0])
        value = str(p.resolve()) if name == "realpath" else str(p.readlink()) if name == "readlink" else p.name if name == "basename" else str(p.parent)
        emit(value)
    elif name == "file":
        need(1, "file <path>")
        for item in args:
            p=path(item); kind="directory" if p.is_dir() else "empty file" if p.stat().st_size == 0 else "file"
            try:
                with p.open("rb") as f: sample=f.read(4096)
                if b"\0" in sample: kind="binary data"
                else: sample.decode("utf-8"); kind="UTF-8 text"
            except (UnicodeDecodeError, OSError): pass
            emit(f"{p}: {kind}")
    elif name == "stat":
        need(1, "stat <path>")
        for item in args:
            p=path(item); s=p.stat()
            emit(f"File: {p}\nType: {'directory' if p.is_dir() else 'file'}\nSize: {s.st_size} bytes\nModified: {dt.datetime.fromtimestamp(s.st_mtime).astimezone().isoformat()}\nMode: {oct(s.st_mode)}")
    elif name == "du":
        root=path(args[-1]) if args and not args[0].startswith("-") else cwd
        total=0
        for p in ([root] if root.is_file() else root.rglob("*")):
            try: total += p.stat().st_size
            except OSError: pass
        emit(f"{total} bytes ({total/1048576:.2f} MiB)  {root}")
    elif name == "df":
        target=path(args[0]) if args else cwd
        usage=shutil.disk_usage(target)
        emit(f"Filesystem usage: {target}\nTotal: {usage.total} bytes\nUsed: {usage.used} bytes\nFree: {usage.free} bytes\nUse: {usage.used/usage.total*100:.1f}%")
    elif name == "findfiles":
        need(1, "findfiles <name-or-glob> [directory]")
        root=path(args[1]) if len(args)>1 else cwd
        matches=list(root.rglob(args[0]))
        for p in matches[:1000]: emit(str(p))
        if len(matches)>1000: emit("Results limited to first 1000.")
    elif name == "grep":
        need(2, "grep <text-or-regex> <file> [file ...]")
        pattern=args[0]
        try: rx=re.compile(pattern)
        except re.error as e: raise manager_error(f"Invalid regular expression: {e}")
        for item in args[1:]:
            p=path(item)
            for number,line in enumerate(read_text(p).splitlines(),1):
                if rx.search(line): emit(f"{p}:{number}:{line}")
    elif name in ("head", "tail"):
        need(1, f"{name} <file> [line-count]")
        count=int(args[1]) if len(args)>1 else 10
        if count<0: raise manager_error("Line count must be non-negative.")
        for item in args[:1]:
            lines=read_text(path(item)).splitlines()
            for line in (lines[:count] if name=="head" else lines[-count:] if count else []): emit(line)
    elif name == "wc":
        need(1, "wc <file> [file ...]")
        for item in args:
            data=read_text(path(item)); emit(f"{len(data.splitlines())} lines  {len(data.split())} words  {len(data)} chars  {item}")
    elif name == "sort":
        need(1, "sort <file>")
        for line in sorted(read_text(path(args[0])).splitlines(), key=str.casefold): emit(line)
    elif name == "uniq":
        need(1, "uniq <file>")
        previous=None
        for line in read_text(path(args[0])).splitlines():
            if line != previous: emit(line)
            previous=line
    elif name == "cut":
        need(2, "cut <delimiter> <field-number> <file>")
        need(3, "cut <delimiter> <field-number> <file>")
        index=int(args[1])-1
        for line in read_text(path(args[2])).splitlines():
            fields=line.split(args[0])
            if -len(fields)<=index<len(fields): emit(fields[index])
    elif name == "tr":
        need(3, "tr <characters> <replacement> <file>")
        source,target=args[0],args[1]
        if len(source)!=len(target): raise manager_error("tr requires equal-length character sets.")
        table=str.maketrans(source,target)
        for line in read_text(path(args[2])).splitlines(): emit(line.translate(table))
    elif name in ("env", "printenv"):
        if args:
            for key in args:
                if key in os.environ: emit(f"{key}={os.environ[key]}")
        else:
            for key,value in sorted(os.environ.items()): emit(f"{key}={value}")
    elif name == "whoami": emit(os.environ.get("USERNAME") or os.environ.get("USER") or "unknown")
    elif name == "hostname": emit(socket.gethostname())
    elif name == "uname": emit(f"{platform.system()} {platform.release()} {platform.machine()} {platform.version()}")
    elif name == "date": emit(dt.datetime.now().astimezone().isoformat(timespec="seconds"))
    elif name == "uptime":
        boot=time.time()-time.monotonic()
        emit(f"System uptime: {time.monotonic()/3600:.1f} hours (approximate)")
    elif name == "whichall":
        need(1, "whichall <command>")
        found=shutil.which(args[0])
        emit(found or f"Not found: {args[0]}")
    elif name == "ps":
        if os.name=="nt":
            result=subprocess.run(["tasklist"],capture_output=True,text=True,check=False)
        else:
            result=subprocess.run(["ps","-eo","pid,ppid,stat,%cpu,%mem,comm"],capture_output=True,text=True,check=False)
        emit(result.stdout.rstrip() or result.stderr.rstrip())
    elif name == "kill":
        need(1, "kill <pid> [--force]")
        pid=int(args[0])
        if pid<=0: raise manager_error("PID must be positive.")
        if os.name=="nt":
            cmd=["taskkill","/PID",str(pid),"/T"]+(["/F"] if "--force" in args else [])
            result=subprocess.run(cmd,capture_output=True,text=True,check=False)
            emit(result.stdout.strip() or result.stderr.strip())
        else:
            import signal
            os.kill(pid, signal.SIGKILL if "--force" in args else signal.SIGTERM)
    elif name == "where":
        need(1, "where <executable>")
        emit(shutil.which(args[0]) or f"Executable not found: {args[0]}")
    elif name == "ipconfig":
        if os.name=="nt": cmd=["ipconfig","/all"]
        else: cmd=["ip","address"]
        result=subprocess.run(cmd,capture_output=True,text=True,check=False)
        emit(result.stdout.rstrip() or result.stderr.rstrip())
    elif name == "netinfo":
        emit(f"Hostname: {socket.gethostname()}")
        emit(f"FQDN: {socket.getfqdn()}")
        for item in sorted({x[4][0] for x in socket.getaddrinfo(socket.gethostname(),None) if x[0]==socket.AF_INET}): emit(f"IPv4: {item}")
    elif name == "dns":
        need(1, "dns <hostname>")
        try:
            for item in sorted({x[4][0] for x in socket.getaddrinfo(args[0],None)}): emit(item)
        except socket.gaierror as e: raise manager_error(f"DNS lookup failed: {e}")
    elif name == "portcheck":
        need(2, "portcheck <host> <port> [timeout-seconds]")
        host=args[0]; port=int(args[1]); timeout=float(args[2]) if len(args)>2 else 2.0
        if not 1<=port<=65535 or not 0.1<=timeout<=10: raise manager_error("Port must be 1-65535 and timeout 0.1-10 seconds.")
        try:
            with socket.create_connection((host,port),timeout=timeout): emit(f"{host}:{port} is reachable")
        except OSError as e: emit(f"{host}:{port} is not reachable ({e})")
    elif name == "ports":
        if os.name=="nt":
            result=subprocess.run(["netstat","-ano"],capture_output=True,text=True,check=False)
        else: result=subprocess.run(["ss","-lntu"],capture_output=True,text=True,check=False)
        emit(result.stdout.rstrip() or result.stderr.rstrip())
    elif name == "tlsinfo":
        need(1, "tlsinfo <hostname> [port]")
        host=args[0]; port=int(args[1]) if len(args)>1 else 443
        context=ssl.create_default_context()
        with socket.create_connection((host,port),timeout=5) as sock:
            with context.wrap_socket(sock,server_hostname=host) as secure:
                cert=secure.getpeercert()
                emit(f"Host: {host}:{port}\nTLS: {secure.version()}\nCipher: {secure.cipher()[0]}\nSubject: {cert.get('subject')}\nIssuer: {cert.get('issuer')}\nExpires: {cert.get('notAfter')}")
    elif name == "httphead":
        need(1, "httphead <https-url>")
        import urllib.request
        url=args[0]
        if urlparse(url).scheme not in ("http","https"): raise manager_error("Only http:// and https:// URLs are accepted.")
        request=urllib.request.Request(url,method="HEAD",headers={"User-Agent":"ChefTerminal/1.0"})
        try:
            with urllib.request.urlopen(request,timeout=8) as response:
                emit(f"Status: {response.status}")
                for key,value in response.headers.items(): emit(f"{key}: {value}")
        except Exception as e: raise manager_error(f"HTTP request failed: {e}")
    elif name in ("hash","hashes"):
        need(1, "hash <file> [algorithm]")
        algorithm=args[1].lower() if len(args)>1 else "sha256"
        if algorithm not in hashlib.algorithms_available: raise manager_error(f"Unsupported hash algorithm: {algorithm}")
        digest=hashlib.new(algorithm)
        with path(args[0]).open("rb") as f:
            for chunk in iter(lambda:f.read(1024*1024),b""): digest.update(chunk)
        emit(f"{algorithm}: {digest.hexdigest()}  {args[0]}")
    elif name == "verifyhash":
        need(2, "verifyhash <file> <expected-sha256>")
        digest=hashlib.sha256(path(args[0]).read_bytes()).hexdigest()
        emit("MATCH: file integrity verified." if digest.lower()==args[1].lower() else f"MISMATCH: expected {args[1]}, got {digest}")
    elif name == "strings":
        need(1, "strings <file> [minimum-length]")
        minimum=int(args[1]) if len(args)>1 else 4
        if not 1<=minimum<=256: raise manager_error("Minimum length must be 1-256.")
        data=path(args[0]).read_bytes()
        for match in re.findall(rb"[ -~]{"+str(minimum).encode()+rb",}",data): emit(match.decode("ascii","replace"))
    elif name == "hexdump":
        need(1, "hexdump <file> [bytes]")
        limit=int(args[1]) if len(args)>1 else 256
        if not 1<=limit<=65536: raise manager_error("Byte limit must be 1-65536.")
        data=path(args[0]).read_bytes()[:limit]
        for offset in range(0,len(data),16):
            chunk=data[offset:offset+16]
            emit(f"{offset:08x}  {' '.join(f'{b:02x}' for b in chunk):47}  {''.join(chr(b) if 32<=b<127 else '.' for b in chunk)}")
    elif name == "base64":
        need(2, "base64 encode|decode <text-or-file>")
        mode=args[0].lower(); value=args[1]
        if mode=="encode":
            p=path(value)
            data=p.read_bytes() if p.is_file() else value.encode()
            emit(base64.b64encode(data).decode())
        elif mode=="decode":
            try: emit(base64.b64decode(value,validate=True).decode("utf-8"))
            except Exception as e: raise manager_error(f"Invalid base64 or non-text result: {e}")
        else: raise manager_error("Mode must be encode or decode.")
    elif name in ("urlencode","urldecode"):
        need(1, f"{name} <value>")
        from urllib.parse import quote,unquote
        emit(quote(" ".join(args),safe="") if name=="urlencode" else unquote(" ".join(args)))
    elif name == "uuid": emit(str(uuid.uuid4()))
    elif name == "json":
        need(1, "json <file>")
        try:
            value=json.loads(path(args[0]).read_text(encoding="utf-8"))
            emit(json.dumps(value,indent=2,ensure_ascii=False))
        except (ValueError,OSError) as e: raise manager_error(f"JSON error: {e}")
    elif name == "calc":
        need(1, "calc <number> [operator number]")
        if len(args)==1: emit(str(float(args[0]))); return
        if len(args)!=3: raise manager_error("Usage: calc <number> <+|-|*|/|%|**> <number>")
        a,b=float(args[0]),float(args[2]); op=args[1]
        funcs={"+":lambda:a+b,"-":lambda:a-b,"*":lambda:a*b,"/":lambda:a/b,"%":lambda:a%b,"**":lambda:a**b}
        if op not in funcs: raise manager_error("Unsupported operator.")
        try: emit(str(funcs[op]()))
        except (ZeroDivisionError,OverflowError) as e: raise manager_error(str(e))
    elif name == "diff":
        need(2, "diff <file-a> <file-b>")
        import difflib
        a=read_text(path(args[0])).splitlines(); b=read_text(path(args[1])).splitlines()
        for line in difflib.unified_diff(a,b,fromfile=args[0],tofile=args[1],lineterm=""): emit(line)
