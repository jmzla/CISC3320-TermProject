import threading
import allocator


class MemoryManager:
    def __init__(self):
        self.lock = threading.Lock()
        allocator.init_pool(65536)

    def allocate(self, job):
        name = "job" + str(job.job_id)
        size = len(job.command.encode("utf-8")) + 1

        with self.lock:
            result = allocator.alloc(name, size)
            allocator.check_memory()

            return result

    def release(self, job):
        name = "job" + str(job.job_id)

        with self.lock:
            result = allocator.free(name)
            allocator.check_memory()

            return result

    def stats(self):
        with self.lock:
            return allocator.stats()

    def show_memory(self):
        with self.lock:
            print("\nToy Memory Allocator")
            allocator.show_stats()
            allocator.show_map()
    def process_memory(self, pid):
        rss = 0
        vsz = 0

        try:
            with open(f"/proc/{pid}/status", "r") as file:
                for line in file:
                    if line.startswith("VmRSS:"):
                        rss = int(line.split()[1])

                    elif line.startswith("VmSize:"):
                        vsz = int(line.split()[1])

        except OSError:
            return None

        return {
            "rss": rss,
            "vsz": vsz
        }

    def memstat(self, manager):
        with manager.lock:
            active = []

            for job in manager.jobs.values():
                if job.status in ["Running", "Stopped"]:
                    active.append((job.job_id, job.pid))

        print("\nProcess Memory")
        print("Job\tPID\tRSS(KB)\tVSZ(KB)")

        for job_id, pid in active:
            memory = self.process_memory(pid)

            if memory is not None:
                print(
                    f"{job_id}\t{pid}\t"
                    f"{memory['rss']}\t"
                    f"{memory['vsz']}"
                )

        self.show_memory()
