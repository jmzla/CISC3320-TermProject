import queue
import threading


class Scheduler:
    def __init__(self, manager):
        self.manager = manager
        self.queue = queue.Queue()
        self.completed = []
        self.lock = threading.Lock()

    def submit(self, args):
        job = self.manager.create_job(args)
        self.queue.put(job)

        print(f"[{job.job_id}] Queued: {job.command}")

        return job
    def worker(self):
        while True:
            job = self.queue.get()

            try:
                if job is None:
                    return

                print(f"[{job.job_id}] Starting: {job.command}")

                self.manager.run_job(job)

                with self.lock:
                    self.completed.append(job)

                print(f"[{job.job_id}] {job.status}")

            finally:
                self.queue.task_done()
    def schedule(self):
        if self.queue.empty():
            print("No queued jobs")
            return

        with self.lock:
            self.completed.clear()

        print("Scheduling policy: FCFS")

        worker = threading.Thread(target=self.worker)

        self.queue.put(None)
        worker.start()

        self.queue.join()
        worker.join()

        self.show_report()
    def show_report(self):
        with self.lock:
            if not self.completed:
                return

            total_waiting = 0
            total_turnaround = 0

            print("\nScheduling Report")
            print("Job\tWaiting(s)\tTurnaround(s)")

            for job in self.completed:
                waiting = job.waiting_time()
                turnaround = job.turnaround_time()

                total_waiting += waiting
                total_turnaround += turnaround

                print(
                    f"{job.job_id}\t"
                    f"{waiting:.3f}\t\t"
                    f"{turnaround:.3f}"
                )

            count = len(self.completed)

            print(
                f"Average Waiting Time: "
                f"{total_waiting / count:.3f} s"
            )

            print(
                f"Average Turnaround Time: "
                f"{total_turnaround / count:.3f} s"
            )
