"""Chef plugin exposing local Discord Rich Presence controls."""
from pathlib import Path
import sys
ROOT=Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:sys.path.insert(0,str(ROOT))
from presence import DiscordIPCClient
_client=DiscordIPCClient()
def set_activity(application_id,details="",state=""):
 _client.set_activity(str(application_id),str(details),str(state));return True
def clear_activity():
 _client.clear_activity();return True
def disconnect():
 _client.close();return True
def is_connected():return _client.connected
