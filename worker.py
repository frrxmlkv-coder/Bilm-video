"""GitHub Actions ichida: navbatdan ish oladi, videoni yig'adi, qaytarib yuklaydi.
python3 worker.py next  -> job.json yozadi (ish bo'lmasa found=false)
python3 worker.py build -> yig'adi va yuboradi"""
import json, os, subprocess, sys, urllib.request

API = "https://uwondossdummtsbeqedt.supabase.co/functions/v1/video-render"

def http(url, data=None, headers=None, method=None, timeout=180):
    req = urllib.request.Request(url, data=data, headers=headers or {}, method=method)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r: return r.read()
    except urllib.error.HTTPError as e:
        raise RuntimeError(f"HTTP {e.code}: {e.read()[:200].decode(errors='replace')}") from None

def call(body):
    url = os.environ["ACTIONS_ID_TOKEN_REQUEST_URL"] + "&audience=bilim-video"
    tok = json.loads(http(url, headers={"Authorization": "bearer " + os.environ["ACTIONS_ID_TOKEN_REQUEST_TOKEN"]}))["value"]
    return json.loads(http(API, json.dumps(body).encode(), {"Content-Type": "application/json", "Authorization": "Bearer " + tok}))

def check_host(host):
    """Tayyor videoda boshlovchi to'g'rimi: kiyim rangiga qaraymiz (ustoz qizil, robot yashil-ko'k)"""
    px = subprocess.run(["ffmpeg", "-loglevel", "error", "-ss", "3", "-i", "out.mp4", "-frames:v", "1", "-vf", "crop=8:8:592:1451,scale=1:1", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], check=True, capture_output=True).stdout
    seen = "teacher" if px[0] > px[2] else "robot"
    print("Boshlovchi:", seen, tuple(px))
    if seen != host: raise RuntimeError(f"boshlovchi noto'g'ri: {seen}, kerak: {host}")

def main():
    if sys.argv[1] == "next":
        r = call({"action": "next"})
        json.dump(r, open("job.json", "w"))
        found = r.get("job") is not None
        open(os.environ["GITHUB_OUTPUT"], "a").write(f"found={'true' if found else 'false'}\n")
        print("Ish:", r.get("job")); return
    r = json.load(open("job.json")); jid = r["job"]
    try:
        open("in.wav", "wb").write(http(r["wav"]))
        json.dump(r["spec"], open("spec.json", "w"))
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", "in.wav", "-ac", "1", "-ar", "24000", "-c:a", "pcm_s16le", "v.wav"], check=True)
        subprocess.run([sys.executable, "render.py", "spec.json", "out.mp4", "--wav", "v.wav"], check=True)
        check_host(r["spec"].get("host"))
        http(r["upload"], open("out.mp4", "rb").read(), {"Content-Type": "video/mp4", "x-upsert": "true"}, "PUT")
        call({"action": "done", "id": jid}); print("Tayyor:", jid)
    except Exception as e:
        call({"action": "fail", "id": jid, "error": f"{type(e).__name__}: {e}"[:300]}); raise
main()
