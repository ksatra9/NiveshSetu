"""Run synthetic acceptance prompts in an isolated database. Live AI is opt-in."""
import os, sys, json, tempfile
from pathlib import Path
root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root))
tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
os.environ.update(DEMO_MODE="true", DATABASE_URL="sqlite:///"+Path(tmp.name,"check.db").as_posix(),
                  LIVE_AI="true" if "--live" in sys.argv else "false")
from app.main import app
from app.database.supabase_client import DEMO_USER_ID
from fastapi.testclient import TestClient
auth={"Authorization":"Bearer demo_token:"+DEMO_USER_ID}
with TestClient(app,headers=auth,raise_server_exceptions=False) as client:
    prompts=json.loads((root.parent/"tests/acceptance.json").read_text("utf8"))
    for i,q in enumerate(prompts+["What is my financial readiness?"]):
        if "--live" in sys.argv and i!=len(prompts): continue
        r=client.post("/api/chat",json={"message":q,"language":"hi" if i==11 else "en"})
        if not r.is_success:
            print(i,r.status_code)
            continue
        d=r.json()
        print(i,d["intent"],[(t["name"],t["status"]) for t in d["tool_calls"]], [x.get("type") for x in d["components"]],d.get("used_live_gemini",""))
        if "--inspect" in sys.argv:
            Path(tmp.name,f"{i}.json").write_text(json.dumps(d,ensure_ascii=False),encoding="utf8")
            dest=root.parent/"tmp"
            dest.mkdir(exist_ok=True)
            (dest/f"{i}.json").write_text(json.dumps(d,ensure_ascii=False),encoding="utf8")
        if "--live" in sys.argv:print(d["warnings"][:2])
