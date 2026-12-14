import os
import tempfile

from job_manager import JobManager
from memory_manager import MemoryManager
from storage_manager import StorageManager
from scheduler import Scheduler


def main():
    with tempfile.TemporaryDirectory() as folder:
        image = os.path.join(folder, "stress.img")

        storage = StorageManager(image)
        memory = MemoryManager()
        manager = JobManager(memory, storage)
        scheduler = Scheduler(manager)

        jobs = []
        workers = []

        for i in range(10):
            job = manager.create_job(["sleep", "0.2"])
            jobs.append(job)
            workers.append(manager.start_background(job))

        for i in range(5):
            job = scheduler.submit(["echo", str(i)])
            jobs.append(job)

        scheduler.schedule()

        for worker in workers:
            worker.join(timeout=5)
            assert not worker.is_alive()

        for job in jobs:
            assert job.status == "Done"
            assert job.done.is_set()
            assert not os.path.exists(f"/proc/{job.pid}")

            path = "/logs/job" + str(job.job_id)
            assert storage.fs.read(path)

        print("PASS: 15 real jobs completed")
        print("PASS: All job logs saved")
        print("PASS: No remaining child processes")

        assert memory.stats()["used"] == 0
        assert memory.stats()["holes"] == 1

        print("PASS: No toy memory leaks")

        assert storage.fs.check_consistency()

        print("PASS: File system consistency")

        storage.add_history("echo test")
        assert storage.save_aliases({"hi": "echo hello"})
        storage.save()

        restarted = StorageManager(image)

        assert restarted.next_job_id() == 16
        assert restarted.load_aliases()["hi"] == "echo hello"
        assert b"echo test" in restarted.fs.read("/history")
        assert restarted.fs.check_consistency()

        print("PASS: Restart persistence")
        print("ALL INTEGRATION TESTS PASSED")


if __name__ == "__main__":
    main()
