from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from pathlib import Path
import subprocess,hashlib
ip=subprocess.check_output(['ipconfig','getifaddr','en0'],text=True).strip()
apk=(Path(__file__).resolve().parent.parent/'Beam.apk').read_bytes()
class Download(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path not in ['/','/Beam.apk']:return self.send_error(404)
        self.send_response(200)
        self.send_header('Content-Type','application/vnd.android.package-archive')
        self.send_header('Content-Disposition','attachment; filename="Beam.apk"')
        self.send_header('Content-Length',str(len(apk)))
        self.end_headers()
        if self.command=='GET':self.wfile.write(apk)
    do_HEAD=do_GET
s=ThreadingHTTPServer((ip,8787),Download)
print('Download on Google TV at http://'+ip+':8787/Beam.apk')
print('Only the APK is shared. Close this window to stop sharing.')
print(hashlib.sha256(apk).hexdigest())
s.serve_forever()
