import os, time
from pathlib import Path

def read():
    cpu=[int(x) for x in Path('/proc/stat').read_text().splitlines()[0].split()[1:]]
    mem={}
    for line in Path('/proc/meminfo').read_text().splitlines():
        parts=line.split()
        if len(parts)>1 and parts[1].isdigit(): mem[parts[0].rstrip(':')]=int(parts[1])*1024
    st=os.stat('/')
    dev=Path('/sys/dev/block') / (str(os.major(st.st_dev))+':'+str(os.minor(st.st_dev)))
    disk=dev.resolve()
    if (disk/'partition').exists(): disk=disk.parent
    stats=[int(x) for x in (disk/'stat').read_text().split()]
    nets=[]
    for interface in Path('/sys/class/net').iterdir():
        if interface.name=='lo': continue
        try:
            nets.append({'name':interface.name,'rx':int((interface/'statistics/rx_bytes').read_text()),'tx':int((interface/'statistics/tx_bytes').read_text())})
        except (OSError,ValueError): pass
    temperature=None
    for hw in Path('/sys/class/hwmon').glob('hwmon*'):
        try:
            if (hw/'name').read_text().strip() not in ('coretemp','k10temp','zenpower','cpu_thermal'): continue
            for inp in hw.glob('temp*_input'):
                temperature=int(inp.read_text())/1000; break
        except (OSError,ValueError): pass
    disk_space=os.statvfs('/')
    return {'timestamp':time.time(),'cpu_total':sum(cpu[:8]),'cpu_idle':cpu[3]+cpu[4],
            'memory_total':mem.get('MemTotal',0),'memory_available':mem.get('MemAvailable',0),
            'disk_name':disk.name,'disk_read':stats[2]*512,'disk_write':stats[6]*512,
            'disk_total':disk_space.f_blocks*disk_space.f_frsize,'disk_free':disk_space.f_bavail*disk_space.f_frsize,
            'network':nets,'cpu_temperature':temperature,'gpu_usage':None}
