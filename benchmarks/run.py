"""Measure the actual 2.1 processing pipeline. Synthetic mode mocks speech only."""
import argparse
import hashlib
import importlib.metadata
import json
import os
from pathlib import Path
import platform
import resource
import shutil
import statistics
import subprocess
import sys
import tempfile
import time
from unittest.mock import patch

import app as cr
import av
from tests.test_core import fake_model, make_fixture

def peak_mib(who):
    n=resource.getrusage(who).ru_maxrss
    return round(n/(1024**2 if sys.platform=='darwin' else 1024),2)

def child(args):
    source=Path(args.source).resolve() if args.source else None
    with tempfile.TemporaryDirectory(prefix='cutroom-bench-') as tmp:
        root=Path(tmp);key='c'*32;folder=root/key;folder.mkdir()
        media=folder/('input.video' if source else 'input.mp4')
        if source:
            shutil.copyfile(source, media)
        else:
            make_fixture(media,args.duration)
        with media.open('rb') as f:
            source_sha=hashlib.file_digest(f,'sha256').hexdigest()
        d=dict(id=key,title='Benchmark',created=time.time(),stage='Queued',clips=[],exports=[],done=False,width=args.width,style='pop')
        mock=patch.object(cr,'WhisperModel',return_value=fake_model(args.duration))
        from contextlib import nullcontext
        with patch.object(cr,'root',root),patch.object(cr,'jobs',{key:d}),patch.object(cr,'model',None), (nullcontext() if source else mock):
            start=time.perf_counter()
            cr.process(key,media.name,'',args.clip_length,1,args.mode,'FFFFFF',args.width)
            elapsed=time.perf_counter()-start
        if d.get('error') or not d['exports']:
            raise RuntimeError(d.get('error','No clip exported'))
        path=folder/d['exports'][0]['url'].split('/')[-1]
        with av.open(str(path)) as f:
            stream=f.streams.video[0]; dims=[stream.codec_context.width,stream.codec_context.height]
        return dict(wall_seconds=round(elapsed,3),source_seconds=d['duration'],clip_seconds=d['exports'][0]['duration'],
                    source_sha256=source_sha,output_dimensions=dims,output_bytes=path.stat().st_size,
                    python_peak_rss_mib=peak_mib(resource.RUSAGE_SELF),
                    child_peak_rss_mib=peak_mib(resource.RUSAGE_CHILDREN))

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source', help='Local video you have permission to use; enables REAL Whisper')
    parser.add_argument('--duration',type=int,default=12,help='Synthetic fixture duration in seconds')
    parser.add_argument('--clip-length',type=int,choices=[15,30,45,60],default=15)
    parser.add_argument('--width',type=int,choices=[1080,1440,2160],default=1080)
    parser.add_argument('--mode',choices=['center','face','fit'],default='center')
    parser.add_argument('--runs',type=int,default=3)
    parser.add_argument('--output',default='benchmark-results/run.json')
    parser.add_argument('--worker',action='store_true',help=argparse.SUPPRESS)
    args=parser.parse_args()
    if args.runs<1 or args.duration<5:
        parser.error('runs must be positive and duration at least 5 seconds')
    if args.worker:
        print(json.dumps(child(args)));return
    results=[]
    for i in range(args.runs):
        cmd=[sys.executable,'-m','benchmarks.run','--worker','--duration',str(args.duration),
             '--clip-length',str(args.clip_length),'--width',str(args.width),'--mode',args.mode]
        if args.source: cmd+=['--source',str(Path(args.source).resolve())]
        proc=subprocess.run(cmd,capture_output=True,text=True)
        if proc.returncode:
            raise RuntimeError(proc.stderr or proc.stdout)
        result=json.loads(proc.stdout.strip().splitlines()[-1])
        print(f"Run {i+1}: {result['wall_seconds']:.3f}s, {result['output_dimensions']}",flush=True)
        results.append(result)
    cpu=platform.processor() or platform.machine()
    if sys.platform=='linux':
        try:
            cpu=next(x.split(':',1)[1].strip() for x in Path('/proc/cpuinfo').read_text().splitlines() if x.startswith('model name'))
        except (OSError,StopIteration): pass
    if sys.platform=='darwin':
        try: cpu=subprocess.check_output(['sysctl','-n','machdep.cpu.brand_string'],text=True).strip()
        except (OSError,subprocess.CalledProcessError): pass
    report=dict(schema=1,mode='real-whisper' if args.source else 'synthetic-mocked-whisper',platform=platform.system(),
                architecture=platform.machine(),cpu=cpu,logical_cpus=os.cpu_count(),python=platform.python_version(),
                ffmpeg=subprocess.check_output(['ffmpeg','-version'],text=True).splitlines()[0],
                versions={x:importlib.metadata.version(x) for x in ['flask','av','numpy','opencv-python-headless','faster-whisper','ctranslate2','onnxruntime']},
                app_sha256=hashlib.sha256(Path(cr.__file__).read_bytes()).hexdigest(),
                module_sha256={p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(Path(cr.__file__).with_name("cutroom").glob("*.py"))},
                model=os.getenv('CUTROOM_MODEL','base.en') if args.source else 'mocked',
                configuration=dict(width=args.width,clip_length=args.clip_length,framing=args.mode,runs=args.runs),
                measurements=results,median_wall_seconds=round(statistics.median(x['wall_seconds'] for x in results),3),
                notes='Fixture creation/copy excluded; fresh Python process each run, real model load included if enabled. RSS values are individual peaks, not summed simultaneous memory.')
    out=Path(args.output);out.parent.mkdir(parents=True,exist_ok=True)
    out.write_text(json.dumps(report,indent=2)+'\n')
    print(f'Median: {report["median_wall_seconds"]:.3f}s. Report: {out}')

if __name__=='__main__':
    main()
