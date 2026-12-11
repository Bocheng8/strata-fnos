"""Prepare GPU userspace dependencies inside the container, never host kernel drivers."""
import json
import os
from pathlib import Path
import subprocess


VENDORS={'0x10de':'nvidia','0x1002':'amd','0x8086':'intel'}

def detect(root=Path('/sys/class/drm'), nvidia_device=Path('/dev/nvidiactl')):
    vendors=set()
    for file in root.glob('card[0-9]*/device/vendor'):
        try: value=VENDORS.get(file.read_text().strip().lower())
        except OSError: continue
        if value: vendors.add(value)
    if nvidia_device.exists(): vendors.add('nvidia')
    return sorted(vendors)


def installed(package):
    result=subprocess.run(['dpkg-query','-W','-f=${Status}',package],capture_output=True,text=True)
    return result.returncode==0 and 'install ok installed' in result.stdout


def main():
    vendors=detect()
    report={'vendors':vendors,'status':'ready','engine':'Original Strata selects and downloads its signed engine/runtime package.'}
    root=Path('/data/dependencies')
    root.mkdir(parents=True,exist_ok=True)
    if 'intel' in vendors:
        # oneAPI ships in the upstream engine; its Level Zero loader and compute driver are OS userspace packages.
        preferred=['intel-opencl-icd','libze1','libze-intel-gpu1']
        alternatives=['intel-opencl-icd','level-zero','intel-level-zero-gpu']
        if not all(installed(p) for p in preferred) and not all(installed(p) for p in alternatives):
            try:
                key=subprocess.check_output(['curl','--fail','--location','--retry','3','--max-time','60',
                    'https://repositories.intel.com/gpu/intel-graphics.key'])
                subprocess.run(['gpg','--batch','--yes','--dearmor','-o','/usr/share/keyrings/strata-intel.gpg'],input=key,check=True)
                Path('/etc/apt/sources.list.d/strata-intel.list').write_text(
                    'deb [arch=amd64 signed-by=/usr/share/keyrings/strata-intel.gpg] https://repositories.intel.com/gpu/ubuntu noble client\n')
                archives=root/'debs';archives.mkdir(exist_ok=True)
                subprocess.run(['apt-get','update'],check=True,timeout=300)
                packages=[]
                for choices in [('intel-opencl-icd',),('libze1','level-zero'),('libze-intel-gpu1','intel-level-zero-gpu')]:
                    for candidate in choices:
                        policy=subprocess.check_output(['apt-cache','policy',candidate],text=True)
                        if 'Candidate:' in policy and 'Candidate: (none)' not in policy:
                            packages.append(candidate);break
                    else: raise RuntimeError('No supported Intel userspace package: '+str(choices))
                subprocess.run(['apt-get','-o',f'Dir::Cache::archives={archives}','install','-y','--no-install-recommends',*packages],
                    check=True,timeout=600,env=dict(os.environ,DEBIAN_FRONTEND='noninteractive'))
                report['packages']=packages
            except (OSError,RuntimeError,subprocess.SubprocessError) as error:
                report.update(status='needs-dependencies',message=str(error))
                print('Intel runtime preparation did not complete; desktop remains available for retry.',flush=True)
    (root/'gpu-status.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
    print('GPU dependency detection:',','.join(vendors) or 'no GPU device exposed',report['status'],flush=True)


if __name__=='__main__':main()
