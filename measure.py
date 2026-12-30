import subprocess, resource, sys, time
t0 = time.time()
p = subprocess.run(sys.argv[1:])
ru = resource.getrusage(resource.RUSAGE_CHILDREN)
cpu = ru.ru_utime + ru.ru_stime
print(f"[measure] wall {time.time()-t0:.1f}s, child CPU {cpu:.1f}s, "
      f"child peak RSS {ru.ru_maxrss/1024:.0f} MB, exit {p.returncode}")
