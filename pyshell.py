import os
import shlex
import signal


class Job:
    def __init__(self, pid, command, background):
        self.pid = pid
        self.command = command
        self.background = background
        self.status = "Running"


jobs = {}
next_job_id = 1
def reap_jobs():
    for job_id, job in list(jobs.items()):
        if job.status == "Running":
            try:
                pid, status = os.waitpid(job.pid, os.WNOHANG)

                if pid != 0:
                    job.status = "Done"

            except ChildProcessError:
                job.status = "Done"
def show_jobs():
    reap_jobs()

    for job_id, job in jobs.items():
        print(f"[{job_id}]  {job.status}    {job.command}")


def change_directory(args):
    if len(args) < 2:
        directory = os.environ.get("HOME", "/")
    else:
        directory = args[1]

    try:
        os.chdir(directory)
    except OSError as error:
        print("cd:", error)
def foreground_job(args):
    if len(args) < 2:
        print("fg: job id required")
        return

    job_id = int(args[1])

    if job_id not in jobs:
        print("fg: no such job")
        return

    job = jobs[job_id]
    print(job.command)
    try:
        os.waitpid(job.pid, 0)
        del jobs[job_id]
    except KeyboardInterrupt:
        os.kill(job.pid, signal.SIGTERM)
        os.waitpid(job.pid, 0)
        del jobs[job_id]
    except ChildProcessError:
        del jobs[job_id]
def kill_job(args):
    if len(args) < 2:
        print("kill: job id required")
        return

    job_id = int(args[1])

    if job_id not in jobs:
        print("kill: no such job")
        return

    job = jobs[job_id]

    try:
        os.kill(job.pid, signal.SIGTERM)
        os.waitpid(job.pid, 0)
        print(f"[{job_id}]  Terminated  {job.command}")
        del jobs[job_id]
    except ProcessLookupError:
        print("kill: process not found")
def run_external(args, command, background):
    global next_job_id

    pid = os.fork()

    if pid == 0:
        try:
            os.execvp(args[0], args)
        except OSError:
            print(f"myshell: {args[0]}: command not found")
            os._exit(1)

    else:
        if background:
            job = Job(pid, command, True)
            jobs[next_job_id] = job

            print(f"[{next_job_id}] {pid} {command}")
            next_job_id += 1
        else:
            os.waitpid(pid, 0)
def main():
    while True:
        reap_jobs()

        try:
            command = input("myshell> ").strip()
        except EOFError:
            break

        if not command:
            continue

        background = False

        if command.endswith("&"):
            background = True
            command = command[:-1].strip()

        try:
            args = shlex.split(command)
        except ValueError as error:
            print("myshell:", error)
            continue

        if not args:
            continue

        if args[0] == "exit":
            break
        elif args[0] == "cd":
            change_directory(args)
        elif args[0] == "jobs":
            show_jobs()
        elif args[0] == "fg":
            foreground_job(args)
        elif args[0] == "kill":
            kill_job(args)
        else:
            run_external(args, command, background)


if __name__ == "__main__":
    main()
