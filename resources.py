"""Bounded process execution and measured Windows hardware health."""
from contextlib import contextmanager
import ctypes
from ctypes import wintypes
import json
import shutil
import subprocess
import threading
import time

import config

context = threading.local()


class Cancelled(Exception):
    pass


def gpu_metrics():
    executable=shutil.which("nvidia-smi")
    if not executable:
        return None
    try:
        output=subprocess.check_output([executable,"--query-gpu=temperature.gpu,utilization.gpu,memory.used,memory.total",
                                        "--format=csv,noheader,nounits"],timeout=4,
                                       creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0)).decode().splitlines()[0]
        temp,util,used,total=[float(x.strip()) for x in output.split(",")]
        return {"temperature_c":temp,"utilization_percent":util,"memory_used_mb":used,"memory_total_mb":total}
    except (OSError,subprocess.SubprocessError,ValueError,IndexError):
        return None


class MemoryStatus(ctypes.Structure):
    _fields_=[("length",wintypes.DWORD),("load",wintypes.DWORD)]+[
        (key,ctypes.c_ulonglong) for key in ("total","available","page_total","page_available","virtual_total","virtual_available","extended")]


_metric_lock=threading.Lock()
_cpu_previous=None
_metric_cache=(0,{})


def metrics():
    global _cpu_previous,_metric_cache
    with _metric_lock:
        if time.monotonic()-_metric_cache[0]<5:
            return _metric_cache[1]
        memory=MemoryStatus()
        memory.length=ctypes.sizeof(memory)
        ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(memory))
        idle,kernel,user=(wintypes.FILETIME() for _ in range(3))
        ctypes.windll.kernel32.GetSystemTimes(ctypes.byref(idle),ctypes.byref(kernel),ctypes.byref(user))
        values=[(x.dwHighDateTime<<32)+x.dwLowDateTime for x in (idle,kernel,user)]
        cpu=None
        if _cpu_previous:
            delta=[a-b for a,b in zip(values,_cpu_previous)]
            cpu=round(100*(1-delta[0]/max(1,delta[1]+delta[2])),1)
        _cpu_previous=values
        disk=shutil.disk_usage(config.ROOT)
        result={"cpu_percent":cpu,"ram_used_bytes":memory.total-memory.available,"ram_total_bytes":memory.total,
                "disk_free_bytes":disk.free,"disk_total_bytes":disk.total,"gpu":gpu_metrics()}
        _metric_cache=(time.monotonic(),result)
        return result


def terminate(process):
    if process.poll() is None:
        if shutil.which("taskkill"):
            try:
                subprocess.run(["taskkill","/PID",str(process.pid),"/T","/F"],capture_output=True,timeout=3,
                               creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0))
            except (OSError,subprocess.SubprocessError):
                pass
        if process.poll() is None:
            try:
                process.kill()
            except OSError:
                pass


class Job:
    def __init__(self,event,directory):
        self.event=event
        self.directory=directory
        self.reason="Processing cancelled."
        self.processes=set()
        self.lock=threading.Lock()
        self.done=threading.Event()

    def check(self):
        if self.event.is_set():
            raise Cancelled(self.reason)

    def watch(self):
        while not self.done.wait(1):
            if not self.event.is_set() and int(time.monotonic())%10==0:
                gpu=gpu_metrics()
                if gpu and gpu["temperature_c"]>=config.GPU_MAX_TEMP:
                    self.reason="Processing stopped because the GPU temperature reached the configured limit. Retry after cooling."
                    self.event.set()
                if shutil.disk_usage(self.directory).free<512*1024**2:
                    self.reason="Processing stopped because disk space is low."
                    self.event.set()
            if self.event.is_set():
                with self.lock:
                    for process in list(self.processes):
                        terminate(process)
                return


@contextmanager
def job_scope(event,directory):
    job=Job(event,directory)
    context.job=job
    thread=threading.Thread(target=job.watch,daemon=True)
    thread.start()
    try:
        job.check()
        yield job
    finally:
        job.done.set()
        thread.join(timeout=12)
        context.job=None


@contextmanager
def watching(process):
    job=getattr(context,"job",None)
    if job:
        with job.lock:
            job.processes.add(process)
        if job.event.is_set():
            terminate(process)
            job.check()
    try:
        yield
        if job:
            job.check()
    except Exception:
        if job:
            job.check()
        raise
    finally:
        if job:
            with job.lock:
                job.processes.discard(process)


def run(args, *, cwd=None, capture_output=True, timeout=2400, creationflags=0):
    with subprocess.Popen(args,cwd=cwd,stdout=subprocess.PIPE,stderr=subprocess.PIPE,
                          creationflags=creationflags) as process:
        with watching(process):
            try:
                stdout,stderr=process.communicate(timeout=timeout)
            except subprocess.TimeoutExpired:
                terminate(process)
                process.communicate()
                raise
        return subprocess.CompletedProcess(args,process.returncode,stdout,stderr)
