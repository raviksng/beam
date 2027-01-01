from pathlib import Path
import os,sys,datetime as dt,plistlib,subprocess as sp,json,time
os.umask(0o077)
root=Path(__file__).resolve().parent
os.chdir(root)
day=86400
bundle='local.beam.phone'
def run(*args,timeout=45):
 return sp.check_output(list(map(str,args)),stderr=sp.STDOUT,timeout=timeout)
def verify(app):
 run('codesign','--verify','--strict',app)
 p=plistlib.loads(run('security','cms','-D','-i',app/'embedded.mobileprovision'))
 if p['Entitlements']['application-identifier']!=config['team']+'.'+bundle or config['udid'] not in p['ProvisionedDevices']:raise ValueError('Signing mismatch')
 return p['ExpirationDate'].replace(tzinfo=dt.timezone.utc).timestamp()
def installed():
 run('xcrun','devicectl','device','info','apps','--device',config['device'],'--filter',"bundleIdentifier == 'local.beam.phone'",'--timeout','15','--json-output','app.json')
 a=json.loads(Path('app.json').read_text())['result']['apps']
 return len(a)==1 and a[0]['builtByDeveloper'] and a[0]['bundleVersion']==config['version']
def record(note):
 text=time.ctime()+'  '+note+'\nBeam profile expires '+time.ctime(config['expiry'])+'\n'
 Path('status.txt').write_text(text)
 print(text)
def save():
 Path('next.json').write_text(json.dumps(config))
 Path('next.json').replace('settings.json')
def refresh(test):
 left=config['expiry']-time.time()
 if left>day*2 and not test:
  record('Healthy. No update needed.');return
 if not installed():record('Beam absent or different build. Skipping.');return
 app=root/'Derived/Build/Products/Debug-iphoneos/Beam.app'
 if test or time.time()-config.get('built',0)> (7200 if left<day else 14400) or not app.exists():
  run('xcodebuild','-quiet','-project','BeamPhone.xcodeproj','-scheme','BeamPhone','-configuration','Debug','-destination','generic/platform=iOS','-derivedDataPath',root/'Derived','-allowProvisioningUpdates','-skipPackageUpdates','DEVELOPMENT_TEAM='+config['team'],'CODE_SIGN_STYLE=Automatic','PRODUCT_BUNDLE_IDENTIFIER='+bundle,'build',timeout=900)
  config['built']=time.time();save()
 expiry=verify(app)
 if test:record('Build, signature and installed app verified. No install during test.');return
 if expiry<=max(config['expiry']+3600,time.time()+day):
  record('Waiting for Xcode to issue a later profile.');return
 if not installed():return
 run('xcrun','devicectl','device','install','app','--device',config['device'],app,'--timeout','90',timeout=110)
 config['expiry']=expiry;save();record('Updated Beam in place.')
if __name__=='__main__':
 config=json.loads(Path('settings.json').read_text())
 test='--test' in sys.argv
 try:refresh(test)
 except Exception as e:
  if test and isinstance(e,sp.CalledProcessError):Path('test.log').write_bytes(e.output)
  record('Waiting for phone, Xcode or Wi-Fi. Will retry. '+type(e).__name__)
  if test:raise SystemExit(1)
 if not test and config['expiry']-time.time()<12*3600 and time.time()-config.get('alert',0)>day:
  run('osascript','-e','display notification "Keep your iPhone unlocked near this Mac on Wi-Fi. Check Xcode sign-in if renewal is still pending." with title "Beam renewal pending"')
  config['alert']=time.time();save()
