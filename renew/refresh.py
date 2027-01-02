"""Keep the Beam iPhone app signed, with no one having to think about it.

A free Apple account signs an app for seven days. This job runs every half hour
while the Mac is on. Once the app's signing is two days old it asks Apple for a
fresh seven days, rebuilds, and installs the update on the phone in place. It
needs the phone reachable (on the same Wi-Fi or on a cable, and unlocked at some
point) and Xcode signed in. It stays silent unless under a day and a half is left
and it still cannot renew; then it shows one notification saying what it needs.

It only tries while the Mac's screen is unlocked. Xcode keeps the Apple sign-in
in the part of the keychain that is sealed whenever the screen is locked, so a
build on a locked Mac fails with "No Accounts" even though nothing is wrong.
(Seen 1 January 2027: secd logged "keychain is locked (-25308)" at that moment.)

  refresh.py          normal run, as the LaunchAgent calls it
  refresh.py --now    renew now, whatever the age
  refresh.py --test   build and check only; installs nothing
"""
from pathlib import Path
import os, sys, datetime as dt, plistlib, subprocess as sp, json, time

os.umask(0o077)
root = Path(__file__).resolve().parent
os.chdir(root)
day = 86400
bundle = 'local.beam.phone'
app = root / 'Derived/Build/Products/Debug-iphoneos/Beam.app'
profiles = Path.home() / 'Library/Developer/Xcode/UserData/Provisioning Profiles'
RENEW_WHEN_LEFT = 5 * day      # so the app always has at least five days in hand
RETRY_EVERY = 3 * 3600         # between attempts, until under a day is left
WARN_WHEN_LEFT = 36 * 3600     # only then is a notification worth it


class Need(Exception):
    """Renewal cannot go on; the text says what it needs, in words for a person."""


def run(*args, timeout=45):
    return sp.check_output(list(map(str, args)), stderr=sp.STDOUT, timeout=timeout)


def screen_locked():
    """True while the Mac's screen is locked. Then the saved Apple sign-in cannot be read."""
    try:
        return b'"CGSSessionScreenIsLocked"=Yes' in run('/usr/sbin/ioreg', '-n', 'Root', '-d1', timeout=10)
    except Exception:
        return False


def log(note):
    line = time.strftime('%Y-%m-%d %H:%M:%S  ') + note
    print(line, flush=True)
    path = root / 'renew.log'
    old = path.read_text().splitlines()[-300:] if path.exists() else []
    path.write_text('\n'.join(old + [line]) + '\n')


def record(note, quiet=False):
    Path('status.txt').write_text(time.ctime() + '  ' + note + '\nBeam profile expires ' + time.ctime(config['expiry']) + '\n')
    if not quiet:
        log(note)


def save():
    Path('next.json').write_text(json.dumps(config))
    Path('next.json').replace('settings.json')


def read_profile(path):
    return plistlib.loads(run('security', 'cms', '-D', '-i', path))


def phone_has_beam():
    """True if the phone answers and has this build of Beam. Raises Need if the phone is out of reach."""
    try:
        run('xcrun', 'devicectl', 'device', 'info', 'apps', '--device', config['device'], '--filter',
            "bundleIdentifier == '%s'" % bundle, '--timeout', '15', '--json-output', 'app.json')
    except (sp.CalledProcessError, sp.TimeoutExpired):
        raise Need('phone')
    found = json.loads(Path('app.json').read_text())['result']['apps']
    return len(found) == 1 and found[0]['builtByDeveloper'] and found[0]['bundleVersion'] == config['version']


def forget_old_profile():
    """Xcode reuses a saved profile until it expires. Removing Beam's makes it ask Apple for a new one."""
    if not profiles.exists():
        return
    for path in profiles.glob('*.mobileprovision'):
        try:
            if read_profile(path)['Entitlements']['application-identifier'] == config['team'] + '.' + bundle:
                path.unlink()
        except Exception:
            pass  # not ours, or unreadable: leave it alone


def build():
    """A clean build every time: an incremental one can leave the old signature on changed files."""
    forget_old_profile()
    try:
        run('xcodebuild', '-quiet', '-project', 'BeamPhone.xcodeproj', '-scheme', 'BeamPhone', '-configuration', 'Debug',
            '-destination', 'generic/platform=iOS', '-derivedDataPath', root / 'Derived', '-allowProvisioningUpdates',
            '-skipPackageUpdates', 'DEVELOPMENT_TEAM=' + config['team'], 'CODE_SIGN_STYLE=Automatic',
            'PRODUCT_BUNDLE_IDENTIFIER=' + bundle, 'clean', 'build', timeout=1200)
    except sp.CalledProcessError as e:
        text = e.output.decode(errors='replace')
        Path('build.log').write_text(text[-20000:])
        low = text.lower()
        if 'no accounts' in low or 'unable to log in' in low or 'session has expired' in low or 'not logged in' in low:
            # The same words appear when the screen locked mid-build; that needs no one.
            raise Need('locked' if screen_locked() else 'xcode')
        raise Need('build')
    except sp.TimeoutExpired:
        raise Need('build')
    config['built'] = time.time()
    save()


def checked_expiry():
    """Check the new build is properly signed for this phone; return when its signing runs out."""
    run('codesign', '--verify', '--strict', app)
    p = read_profile(app / 'embedded.mobileprovision')
    if p['Entitlements']['application-identifier'] != config['team'] + '.' + bundle or config['udid'] not in p['ProvisionedDevices']:
        raise ValueError('Signing mismatch')
    return p['ExpirationDate'].replace(tzinfo=dt.timezone.utc).timestamp()


def refresh(test, now):
    left = config['expiry'] - time.time()
    if not (test or now):
        if left > RENEW_WHEN_LEFT:
            record('Healthy. %.1f days left; next renewal when 5 are left.' % (left / day), quiet=True)
            return
        if left > day and time.time() - config.get('tried', 0) < RETRY_EVERY:
            return
    if screen_locked():
        # Not counted as a try: the next run after the Mac is unlocked goes straight ahead.
        record('Waiting for the Mac to be unlocked; the Apple sign-in is sealed while it is locked.', quiet=True)
        return
    config['tried'] = time.time()
    save()
    if not phone_has_beam():
        record('Beam is not on the phone, or it is a different build. Nothing to renew.')
        return
    build()
    expiry = checked_expiry()
    if test:
        record('Test passed: clean build, signature and the phone all check out. Nothing was installed.')
        return
    if expiry <= config['expiry'] + (0 if now else 3600):  # a forced run accepts any later signing
        record('Apple has not issued a later signing yet. Will retry.')
        return
    try:
        run('xcrun', 'devicectl', 'device', 'install', 'app', '--device', config['device'], app, '--timeout', '120', timeout=150)
    except (sp.CalledProcessError, sp.TimeoutExpired):
        raise Need('phone')
    config['expiry'] = expiry
    config['alert'] = 0
    save()
    record('Renewed. Beam on the phone is signed until ' + time.ctime(expiry) + '.')


WORDS = {
    'phone': 'Keep your iPhone unlocked near this Mac, on the same Wi-Fi or on a cable.',
    'xcode': 'Open Xcode, then Settings, Accounts, and sign in to your Apple Account again.',
    'build': 'The Beam app did not build. See build.log next to this script.',
    'locked': 'Nothing needed. The Mac locked during the build; it will try again once unlocked.',
}

if __name__ == '__main__':
    config = json.loads(Path('settings.json').read_text())
    test, now = '--test' in sys.argv, '--now' in sys.argv
    need = None
    try:
        refresh(test, now)
    except Need as e:
        need = str(e)
        record('Could not renew yet: ' + WORDS[need])
        if need == 'locked':
            config['tried'] = 0  # do not wait three hours; go again at the next unlocked run
            save()
            need = None
    except Exception as e:
        need = 'build'
        record('Could not renew yet: ' + type(e).__name__ + ' ' + str(e)[:200])
    if need and (test or now):
        raise SystemExit(1)
    left = config['expiry'] - time.time()
    if need and left < WARN_WHEN_LEFT and time.time() - config.get('alert', 0) > day / 2:
        text = ('Beam stops opening on your iPhone in %d hours. ' % max(left // 3600, 0) if left > 0 else 'Beam has stopped opening on your iPhone. ') + WORDS[need]
        sp.call(['osascript', '-e', 'display notification %s with title "Beam needs a moment"' % json.dumps(text)])
        config['alert'] = time.time()
        save()
