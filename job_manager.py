import os
import signal
import subprocess
import threading
import time


class Job:
    def __init__(self, job_id, args):
        self.job_id = job_id
        self.args = args
        self.command = " ".join(args)
        self.pid = None
        self.process = None
        self.status = "Queued"
        self.arrival_time = time.monotonic()
        self.start_time = None
        self.end_time = None
        self.output = ""
        self.returncode = None
        self.done = threading.Event()

    def waiting_time(self):
        if self.start_time is None:
            return 0

        return self.start_time - self.arrival_time

    def turnaround_time(self):
        if self.end_time is None:
            return 0

        return self.end_time - self.arrival_time
class JobManager:
    def __init__(self, memory=None, storage=None):
        self.jobs = {}
        self.next_job_id = 1
        self.lock = threading.Lock()

        self.memory = memory
        self.storage = storage

        if self.storage is not None:
            self.next_job_id = self.storage.next_job_id()

    def create_job(self, args):
        with self.lock:
            job = Job(self.next_job_id, args)

            self.jobs[job.job_id] = job
            self.next_job_id += 1

            return job

    def get_job(self, job_id):
        with self.lock:
            return self.jobs.get(job_id)

    def show_jobs(self):
        with self.lock:
            for job_id, job in self.jobs.items():
                print(
                    f"[{job_id}]",
                    job.pid,
                    job.status,
                    job.command
                )
    def run_job(self, job):
        allocated = False

        with self.lock:
            if job.status != "Queued":
                return

            job.start_time = time.monotonic()
            job.status = "Starting"

        try:
            if self.memory is not None:
                result = self.memory.allocate(job)

                if result.startswith("Error"):
                    raise RuntimeError(result)

                allocated = True

            with self.lock:
                job.process = subprocess.Popen(
                    job.args,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.STDOUT,
                    stdin=subprocess.DEVNULL,
                    start_new_session=True,
                    text=True,
                    errors="replace"
                )

                job.pid = job.process.pid
                job.status = "Running"

            output, unused = job.process.communicate()

            with self.lock:
                job.output = output
                job.returncode = job.process.returncode
                job.end_time = time.monotonic()

                if job.returncode == 0:
                    job.status = "Done"
                elif job.returncode < 0:
                    job.status = "Terminated"
                else:
                    job.status = "Failed"

        except (OSError, RuntimeError) as error:
            with self.lock:
                job.output = str(error)
                job.returncode = 1
                job.status = "Failed"
                job.end_time = time.monotonic()

        finally:
            try:
                if allocated:
                    self.memory.release(job)

                if self.storage is not None:
                    self.storage.save_job(job)

            finally:
                job.done.set()
    def start_background(self, job):
        worker = threading.Thread(
            target=self.run_job,
            args=(job,)
        )

        worker.start()
        return worker
    def foreground(self, job_id):
        job = self.get_job(job_id)

        if job is None:
            print("fg: no such job")
            return

        with self.lock:
            if job.status == "Stopped":
                os.killpg(job.pid, signal.SIGCONT)
                job.status = "Running"

        try:
            job.done.wait()
        except KeyboardInterrupt:
            self.kill(job_id)
            job.done.wait()

        print(job.output, end="")
    def background(self, job_id):
        with self.lock:
            job = self.jobs.get(job_id)

            if job is None:
                print("bg: no such job")
                return

            if job.status != "Stopped":
                print("bg: job is not stopped")
                return

            try:
                os.killpg(job.pid, signal.SIGCONT)
                job.status = "Running"
                print(f"[{job_id}] Running")
            except ProcessLookupError:
                print("bg: process not found")
    def kill(self, job_id):
        with self.lock:
            job = self.jobs.get(job_id)

            if job is None:
                print("kill: no such job")
                return

            if job.status not in ["Running", "Stopped"]:
                print("kill: job is not active")
                return

            try:
                os.killpg(job.pid, signal.SIGTERM)

                if job.status == "Stopped":
                    os.killpg(job.pid, signal.SIGCONT)

            except ProcessLookupError:
                print("kill: process not found")
    def stop(self, job_id):
        with self.lock:
            job = self.jobs.get(job_id)

            if job is None:
                print("stop: no such job")
                return

            if job.status != "Running":
                print("stop: job is not running")
                return

            try:
                os.killpg(job.pid, signal.SIGSTOP)
                job.status = "Stopped"
                print(f"[{job_id}] Stopped")
            except ProcessLookupError:
                print("stop: process not found")
