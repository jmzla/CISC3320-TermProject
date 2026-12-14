import os
import shlex
import signal
import sys
import time

from job_manager import JobManager
from scheduler import Scheduler
from memory_manager import MemoryManager
from storage_manager import StorageManager
from toyfs import FSError


class PyShell:
    def __init__(self, image_path="disk.img"):
        self.storage = StorageManager(image_path)
        self.memory = MemoryManager()

        self.manager = JobManager(
            self.memory,
            self.storage
        )

        self.scheduler = Scheduler(self.manager)
        self.aliases = self.storage.load_aliases()
        self.workers = []
    def show_help(self):
        print("Available commands:")
        print("  jobs")
        print("  fg <job_id>")
        print("  bg <job_id>")
        print("  stop <job_id>")
        print("  kill <job_id>")
        print("  submit <command>")
        print("  schedule")
        print("  policy fcfs")
        print("  memstat")
        print("  fsstat")
        print("  fsls <path>")
        print("  fscat <path>")
        print("  history")
        print("  alias name='command'")
        print("  cd <directory>")
        print("  command &")
        print("  help")
        print("  exit")

    def set_alias(self, args):
        if len(args) == 0:
            for name, command in self.aliases.items():
                print(f"{name}='{command}'")
            return

        definition = " ".join(args)

        if "=" not in definition:
            print("Usage: alias name='command'")
            return

        name, command = definition.split("=", 1)

        if not name.isidentifier() or not command.strip():
            print("Invalid alias")
            return

        if "\n" in command:
            print("Invalid alias")
            return

        updated = self.aliases.copy()
        updated[name] = command

        if self.storage.save_aliases(updated):
            self.aliases = updated
            print(f"Alias saved: {name}='{command}'")
    def show_fsstat(self):
        with self.storage.lock:
            stats = self.storage.fs.fsstat()

        print("Toy File System")
        print(
            f"Inodes: {stats['used_inodes']}/"
            f"{stats['total_inodes']}"
        )
        print(
            f"Data blocks: {stats['used_blocks']}/"
            f"{stats['total_blocks']}"
        )
        print("Files:", stats["files"])
        print("Directories:", stats["directories"])

    def fsls(self, path):
        with self.storage.lock:
            entries = self.storage.fs.ls(path)

        for name, size in entries:
            print(name, size)

    def fscat(self, path):
        with self.storage.lock:
            data = self.storage.fs.read(path)

        print(data.decode("utf-8", errors="replace"))
    def run_external(self, args, background):
        job = self.manager.create_job(args)

        worker = self.manager.start_background(job)
        self.workers.append(worker)

        if background:
            print(f"[{job.job_id}] Started: {job.command}")
        else:
            self.manager.foreground(job.job_id)

    def job_control(self, command, args):
        if len(args) != 1:
            print(f"Usage: {command} <job_id>")
            return

        try:
            job_id = int(args[0])
        except ValueError:
            print("Invalid job ID")
            return

        if command == "fg":
            job = self.manager.get_job(job_id)

            if job is not None and job.status == "Queued":
                print("Use schedule to run queued jobs")
                return

            self.manager.foreground(job_id)

        elif command == "bg":
            self.manager.background(job_id)

        elif command == "stop":
            self.manager.stop(job_id)

        elif command == "kill":
            self.manager.kill(job_id)
    def execute(self, line):
        args = shlex.split(line)

        if not args:
            return True

        if args[0] in self.aliases:
            args = shlex.split(
                self.aliases[args[0]]
            ) + args[1:]

        if not args:
            return True

        background = args[-1] == "&"

        if background:
            args.pop()

        if not args:
            return True

        command = args[0]
        rest = args[1:]

        if command == "exit":
            return False

        elif command == "help":
            self.show_help()

        elif command == "jobs":
            self.manager.show_jobs()

        elif command in ["fg", "bg", "stop", "kill"]:
            self.job_control(command, rest)

        elif command == "submit":
            if rest:
                self.scheduler.submit(rest)
            else:
                print("Usage: submit <command>")

        elif command == "schedule":
            self.scheduler.schedule()

        elif command == "policy":
            if not rest or rest == ["fcfs"]:
                print("Scheduling policy: FCFS")
            else:
                print("Only FCFS is supported")

        elif command == "memstat":
            self.memory.memstat(self.manager)

        elif command == "fsstat":
            self.show_fsstat()

        elif command == "fsls":
            path = rest[0] if rest else "/"
            self.fsls(path)

        elif command == "fscat":
            if rest:
                self.fscat(rest[0])
            else:
                print("Usage: fscat <path>")

        elif command == "history":
            self.storage.show_history()

        elif command == "alias":
            self.set_alias(rest)

        elif command == "cd":
            path = rest[0] if rest else os.path.expanduser("~")
            os.chdir(path)

        else:
            self.run_external(args, background)

        return True
    def shutdown(self):
        print("Closing PyShell...")

        for worker in self.workers:
            while worker.is_alive():
                with self.manager.lock:
                    for job in self.manager.jobs.values():
                        if job.status in ["Running", "Stopped"]:
                            try:
                                os.killpg(job.pid, signal.SIGKILL)
                            except ProcessLookupError:
                                pass

                worker.join(timeout=0.05)

        self.storage.save()
        print("Disk image saved.")

    def run(self):
        print("PyShell OS")
        print("Type help for available commands.")

        try:
            while True:
                try:
                    line = input("pyshell> ").strip()

                    if not line:
                        continue

                    self.storage.add_history(line)

                    if not self.execute(line):
                        break

                except (ValueError, OSError, FSError) as error:
                    print("Error:", error)

                except KeyboardInterrupt:
                    print()

        except EOFError:
            print()

        finally:
            self.shutdown()
if __name__ == "__main__":
    image = sys.argv[1] if len(sys.argv) > 1 else "disk.img"
    shell = PyShell(image)
    shell.run()
