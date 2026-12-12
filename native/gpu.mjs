import fs from 'node:fs';
import path from 'node:path';
export function gpuEnvironment(runtime,env=process.env){
  const vendors=new Set();
  try{for(const name of fs.readdirSync('/sys/class/drm')){
    if(!/^card\d+$/.test(name))continue;
    try{vendors.add(fs.readFileSync(`/sys/class/drm/${name}/device/vendor`,'utf8').trim());}catch{}
  }}catch{}
  const libs=[path.join(runtime,'gpu/base')];
  const result={};
  if(vendors.has('0x8086')){
    const root=path.join(runtime,'gpu/intel');
    libs.push(path.join(root,'usr/lib/x86_64-linux-gnu'),path.join(root,'usr/lib/x86_64-linux-gnu/intel-opencl'),path.join(root,'lib/x86_64-linux-gnu'));
    const driver=path.join(root,'usr/lib/x86_64-linux-gnu/libze_intel_gpu.so.1');
    if(fs.existsSync(driver))result.ZE_ENABLE_ALT_DRIVERS=driver;
    result.OCL_ICD_VENDORS=path.join(root,'etc/OpenCL/vendors');
  }
  if(env.LD_LIBRARY_PATH)libs.push(env.LD_LIBRARY_PATH);
  result.LD_LIBRARY_PATH=libs.join(':');
  return result;
}
