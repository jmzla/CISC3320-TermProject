import threading
from toyfs import ToyFS, FSError


class StorageManager:
    def __init__(self, image_path="disk.img"):
        self.image_path = image_path
        self.fs = ToyFS(image_path)
        self.lock = threading.Lock()

        for path in ["/logs", "/etc"]:
            try:
                self.fs.stat(path)
            except FSError:
                self.fs.mkdir(path)

        for path in ["/history", "/etc/aliases"]:
            try:
                self.fs.stat(path)
            except FSError:
                self.fs.write(path, b"")

        self.fs.save(self.image_path)
    def add_history(self, command):
        with self.lock:
            try:
                data = self.fs.read("/history")
                data += (command + "\n").encode("utf-8")

                self.fs.write("/history", data)
                self.fs.save(self.image_path)

            except (FSError, OSError) as error:
                print("History error:", error)

    def show_history(self):
        with self.lock:
            data = self.fs.read("/history")
            print(data.decode("utf-8"), end="")
    def save_job(self, job):
        with self.lock:
            path = "/logs/job" + str(job.job_id)

            data = (
                f"Command: {job.command}\n"
                f"PID: {job.pid}\n"
                f"Status: {job.status}\n"
                f"Return code: {job.returncode}\n"
                f"Waiting: {job.waiting_time():.3f} s\n"
                f"Turnaround: {job.turnaround_time():.3f} s\n"
                f"Output:\n{job.output}"
            )

            try:
                content = data.encode("utf-8")

                if len(content) > 18944:
                    content = content[:18944]
                    print("Warning: Job log truncated")

                self.fs.write(path, content)
                self.fs.save(self.image_path)

            except (FSError, OSError) as error:
                print("Job log error:", error)
    def load_aliases(self):
        with self.lock:
            aliases = {}
            data = self.fs.read("/etc/aliases")

            for line in data.decode("utf-8").splitlines():
                if "=" in line:
                    name, command = line.split("=", 1)
                    aliases[name] = command

            return aliases

    def save_aliases(self, aliases):
        with self.lock:
            data = ""

            for name, command in aliases.items():
                data += name + "=" + command + "\n"

            try:
                self.fs.write(
                    "/etc/aliases",
                    data.encode("utf-8")
                )

                self.fs.save(self.image_path)
                return True

            except (FSError, OSError) as error:
                print("Alias error:", error)
                return False
    def next_job_id(self):
        with self.lock:
            highest = 0

            for name, size in self.fs.ls("/logs"):
                if name.startswith("job"):
                    number = name[3:]

                    if number.isdigit():
                        highest = max(highest, int(number))

            return highest + 1

    def save(self):
        with self.lock:
            self.fs.save(self.image_path)
