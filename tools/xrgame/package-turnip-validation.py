#!/usr/bin/env python3
"""Package Turnip xrg18: the xrg17 archive with both drivers rebuilt from the shared Turnip line.

build-turnip.sh builds mesa-mirror malos/main without patches, so the X11/AHB driver and the
app-process Android driver are the changed files; the XCB libraries, ICD JSON and licences are
copied from xrg17 unchanged. The result is a private validation component. After packaging, stage a
runtime bundle that contains it and set XrGameRuntimeVersions.TURNIP to the new version together.

  package-turnip-validation.py --base turnip-55186f1-xrg17.zip --native libvulkan_freedreno.so \
      --android libvulkan_freedreno_android.so --strip <ndk>/llvm-strip \
      --readobj <ndk>/llvm-readobj --output DIR
"""
import argparse
import hashlib
import json
from pathlib import Path
import runpy
import shutil
import subprocess
import tempfile
import zipfile

BASE = 'turnip-55186f1-xrg17.zip'
# xrg17 as packaged on 2026-10-19 for the v14 runtime bundle. Internal, never a public release.
BASE_SHA256 = '8d121b4668de07b638f91fcc8f5931e3a8cf9934ba6bf2d79162b19132dd9a4f'
VERSION = 'turnip-be97103-xrg18'
PIN = 'be97103c0216cad01a5053e17ccf804ab6bb4a3a'
# The last flag exists only in the shared line, so an older build cannot be packaged as xrg18.
MARKERS = (b'fdmviz\0', b'TU_MAX_SAMPLES\0', b'pilnativecounters\0')
VALIDATION = 'Private validation build; see docs/validation/turnip-shared-line-20261226.md.'


def sha(data):
    return hashlib.sha256(data).hexdigest()


def text_bytes(path):
    return path.read_bytes().replace(b'\r\n', b'\n')


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--base', type=Path, required=True)
    parser.add_argument('--native', type=Path, required=True)
    parser.add_argument('--android', type=Path, required=True)
    parser.add_argument('--strip', type=Path, required=True)
    parser.add_argument('--readobj', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    here = Path(__file__).resolve().parent
    base_sha = sha(args.base.read_bytes())
    if base_sha != BASE_SHA256:
        raise SystemExit('Expected the Turnip xrg17 archive')
    with zipfile.ZipFile(args.base) as source:
        files = {info.filename: source.read(info) for info in source.infolist()}
    inventory = json.loads(files.pop('xrgame-build.json'))
    rebuilt = {}
    with tempfile.TemporaryDirectory() as temporary:
        for name, built in (('libvulkan_freedreno.so', args.native), ('libvulkan_freedreno_android.so', args.android)):
            library = Path(temporary) / name
            shutil.copy2(built, library)
            subprocess.run([str(args.strip), '--strip-debug', str(library)], check=True)
            data = library.read_bytes()
            if not all(marker in data for marker in MARKERS):
                raise SystemExit(f'{name} was not built from the shared Turnip line {PIN[:8]}')
            headers = subprocess.check_output([str(args.readobj), '--file-headers', '--notes', str(library)],
                                              text=True).replace(temporary, '.')
            rebuilt[name] = (data, headers)
    for name, (data, headers) in rebuilt.items():
        files[name] = data
        entry = dict(inventory['files'][name], sha256=sha(data), size=len(data))
        if 'objectHeaders' in entry:
            entry['objectHeaders'] = headers
        inventory['files'][name] = entry
    meta = json.loads(files['meta.json'])
    meta.update(name=VERSION, driverVersion=VERSION)
    files['meta.json'] = (json.dumps(meta, indent=2, sort_keys=True) + '\n').encode()
    inventory['files']['meta.json'] = {'sha256': sha(files['meta.json']), 'size': len(files['meta.json'])}
    # The driver changes are commits now, so the inherited patch records no longer apply.
    for name in [n for n in inventory['recipes'] if '/patches/turnip-' in n]:
        del inventory['recipes'][name]
    for name in ('build-turnip.sh', Path(__file__).name):
        inventory['recipes']['tools/xrgame/' + name] = sha(text_bytes(here / name))
    inventory['component'] = VERSION
    inventory['sourcePins'] = dict(inventory['sourcePins'], **{'mesa-turnip': PIN})
    inventory['derivedFrom'] = {'file': BASE, 'sourcePin': PIN, 'rebuilt': sorted(rebuilt), 'sha256': base_sha}
    inventory['validation'] = VALIDATION
    files['xrgame-build.json'] = (json.dumps(inventory, indent=2, sort_keys=True) + '\n').encode()
    args.output.mkdir(parents=True, exist_ok=True)
    dest = args.output / (VERSION + '.zip')
    partial = dest.with_suffix('.zip.part')
    inspect = runpy.run_path(str(here / 'verify-runtime-packages.py'))['inspect']
    try:
        # Adrenotools' importer expects a flat ZIP, as package-components.py writes it.
        with zipfile.ZipFile(partial, 'w', compression=zipfile.ZIP_DEFLATED, compresslevel=6) as bundle:
            for name in sorted(files):
                entry = zipfile.ZipInfo(name, (2026, 9, 26, 0, 0, 0))
                entry.compress_type = zipfile.ZIP_DEFLATED
                entry.external_attr = 0o100644 << 16
                bundle.writestr(entry, files[name])
        final = partial.with_name(dest.name)
        partial.replace(final)
        inspect(final, 'driver')
    except BaseException:
        partial.unlink(missing_ok=True)
        dest.unlink(missing_ok=True)
        raise
    print(json.dumps({'file': dest.name, 'id': VERSION, 'sha256': sha(dest.read_bytes()),
                      'size': dest.stat().st_size,
                      'libraries': {name: sha(data) for name, (data, _) in rebuilt.items()}}, indent=2))


if __name__ == '__main__':
    main()
