import os
import struct
import threading

BLOCK_SIZE = 256
TOTAL_BLOCKS = 256
DISK_SIZE = BLOCK_SIZE * TOTAL_BLOCKS

NUM_INODES = 64
INODE_SIZE = 64

INODE_BITMAP = 1
DATA_BITMAP = 2
INODE_START = 3
DATA_START = 19

DIRECT_COUNT = 10
MAX_FILE_SIZE = 74 * BLOCK_SIZE

INODE_FORMAT = "<BI10II"


class FSError(Exception):
    pass


class ToyFS:
    def __init__(self, image_path=None):
        self.disk = bytearray(DISK_SIZE)
        self.lock = threading.Lock()

        if image_path is not None and os.path.exists(image_path):
            self.load(image_path)
        else:
            self.mkfs()

    def get_bit(self, bitmap, index):
        offset = bitmap * BLOCK_SIZE + index // 8
        bit = index % 8
        return (self.disk[offset] >> bit) & 1

    def set_bit(self, bitmap, index, value):
        offset = bitmap * BLOCK_SIZE + index // 8
        bit = index % 8

        if value == 1:
            self.disk[offset] |= 1 << bit
        else:
            self.disk[offset] &= ~(1 << bit)

    def inode_offset(self, number):
        return INODE_START * BLOCK_SIZE + number * INODE_SIZE
    def read_inode(self, number):
        offset = self.inode_offset(number)
        values = struct.unpack_from(
            INODE_FORMAT, self.disk, offset
        )

        return {
            "type": values[0],
            "size": values[1],
            "direct": list(values[2:12]),
            "indirect": values[12]
        }

    def write_inode(self, number, inode):
        offset = self.inode_offset(number)

        self.disk[offset:offset + INODE_SIZE] = bytes(INODE_SIZE)

        struct.pack_into(
            INODE_FORMAT,
            self.disk,
            offset,
            inode["type"],
            inode["size"],
            *inode["direct"],
            inode["indirect"]
        )

    def new_inode(self, inode_type):
        return {
            "type": inode_type,
            "size": 0,
            "direct": [0] * DIRECT_COUNT,
            "indirect": 0
        }
    def alloc_inode(self):
        for i in range(NUM_INODES):
            if self.get_bit(INODE_BITMAP, i) == 0:
                self.set_bit(INODE_BITMAP, i, 1)
                return i

        raise FSError("No free inodes")

    def alloc_block(self):
        for i in range(DATA_START, TOTAL_BLOCKS):
            if self.get_bit(DATA_BITMAP, i) == 0:
                self.set_bit(DATA_BITMAP, i, 1)

                start = i * BLOCK_SIZE
                self.disk[start:start + BLOCK_SIZE] = bytes(BLOCK_SIZE)

                return i

        raise FSError("Disk full")

    def free_block(self, number):
        self.set_bit(DATA_BITMAP, number, 0)

    def free_inode(self, number):
        self.set_bit(INODE_BITMAP, number, 0)

        offset = self.inode_offset(number)
        self.disk[offset:offset + INODE_SIZE] = bytes(INODE_SIZE)

    def mkfs(self):
        self.disk = bytearray(DISK_SIZE)

        struct.pack_into(
            "<7I", self.disk, 0,
            BLOCK_SIZE, TOTAL_BLOCKS, NUM_INODES,
            INODE_BITMAP, DATA_BITMAP,
            INODE_START, DATA_START
        )

        
        for i in range(DATA_START):
            self.set_bit(DATA_BITMAP, i, 1)

        
        root_number = self.alloc_inode()
        root = self.new_inode(2)
        block = self.alloc_block()
        root["direct"][0] = block
        self.write_inode(root_number, root)
    def read_entries(self, number):
        inode = self.read_inode(number)

        if inode["type"] != 2:
            raise FSError("Not a directory")

        entries = []

        for block in inode["direct"]:
            if block == 0:
                continue

            start = block * BLOCK_SIZE

            for i in range(8):
                offset = start + i * 32

                name, child = struct.unpack_from(
                    "<28sI", self.disk, offset
                )

                name = name.rstrip(b"\x00").decode("utf-8")

                if name != "":
                    entries.append((name, child, offset))

        return entries
    def find_entry(self, number, name):
        for entry in self.read_entries(number):
            if entry[0] == name:
                return entry

        return None

    def resolve(self, path):
        if not path.startswith("/"):
            raise FSError("Absolute path required")

        number = 0

        for name in path.split("/"):
            if name == "":
                continue

            entry = self.find_entry(number, name)

            if entry is None:
                raise FSError("Path not found")

            number = entry[1]

        return number

    def resolve_parent(self, path):
        if not path.startswith("/"):
            raise FSError("Absolute path required")

        path = path.rstrip("/")

        if path == "":
            raise FSError("Invalid path")

        parent, name = path.rsplit("/", 1)

        if len(name.encode("utf-8")) > 28:
            raise FSError("Name too long")

        if name in ["", ".", ".."] or "\x00" in name:
            raise FSError("Invalid name")

        number = self.resolve(parent or "/")

        if self.read_inode(number)["type"] != 2:
            raise FSError("Not a directory")

        return number, name
    def add_entry(self, parent, name, child):
        inode = self.read_inode(parent)

        if self.find_entry(parent, name) is not None:
            raise FSError("Name already exists")

        for i in range(DIRECT_COUNT):
            block = inode["direct"][i]

            if block == 0:
                block = self.alloc_block()
                inode["direct"][i] = block

            for j in range(8):
                offset = block * BLOCK_SIZE + j * 32

                if self.disk[offset] == 0:
                    struct.pack_into(
                        "<28sI", self.disk, offset,
                        name.encode("utf-8"), child
                    )

                    inode["size"] += 32
                    self.write_inode(parent, inode)
                    return

        raise FSError("Directory full")
    def mkdir(self, path):
        with self.lock:
            backup = self.disk[:]

            try:
                parent, name = self.resolve_parent(path)

                if self.find_entry(parent, name) is not None:
                    raise FSError("Name already exists")

                number = self.alloc_inode()
                inode = self.new_inode(2)
                inode["direct"][0] = self.alloc_block()

                self.write_inode(number, inode)
                self.add_entry(parent, name, number)

            except FSError:
                self.disk[:] = backup
                raise
    def get_blocks(self, inode):
        blocks = []

        for block in inode["direct"]:
            if block != 0:
                blocks.append(block)

        if inode["indirect"] != 0:
            start = inode["indirect"] * BLOCK_SIZE

            for i in range(64):
                block = struct.unpack_from(
                    "<I", self.disk, start + i * 4
                )[0]

                if block != 0:
                    blocks.append(block)

        return blocks
    def release_blocks(self, inode):
        for block in self.get_blocks(inode):
            self.free_block(block)

        if inode["indirect"] != 0:
            self.free_block(inode["indirect"])

        inode["direct"] = [0] * DIRECT_COUNT
        inode["indirect"] = 0
        inode["size"] = 0

    def write(self, path, data):
        with self.lock:
            backup = self.disk[:]

            try:
                if len(data) > MAX_FILE_SIZE:
                    raise FSError("File too large")

                parent, name = self.resolve_parent(path)
                entry = self.find_entry(parent, name)

                if entry is None:
                    number = self.alloc_inode()
                    inode = self.new_inode(1)
                else:
                    number = entry[1]
                    inode = self.read_inode(number)

                    if inode["type"] != 1:
                        raise FSError("Not a file")

                    self.release_blocks(inode)

                count = (len(data) + BLOCK_SIZE - 1) // BLOCK_SIZE
                blocks = []

                for i in range(count):
                    block = self.alloc_block()
                    blocks.append(block)

                    start = block * BLOCK_SIZE
                    chunk = data[i * BLOCK_SIZE:(i + 1) * BLOCK_SIZE]

                    self.disk[start:start + len(chunk)] = chunk
                
                for i in range(min(count, DIRECT_COUNT)):
                    inode["direct"][i] = blocks[i]

                
                if count > DIRECT_COUNT:
                    indirect = self.alloc_block()
                    inode["indirect"] = indirect

                    for i in range(DIRECT_COUNT, count):
                        offset = indirect * BLOCK_SIZE
                        offset += (i - DIRECT_COUNT) * 4

                        struct.pack_into(
                            "<I", self.disk, offset, blocks[i]
                        )

                inode["size"] = len(data)
                self.write_inode(number, inode)

                if entry is None:
                    self.add_entry(parent, name, number)

            except FSError:
                self.disk[:] = backup
                raise

    def read(self, path):
        with self.lock:
            number = self.resolve(path)
            inode = self.read_inode(number)

            if inode["type"] != 1:
                raise FSError("Not a file")

            data = bytearray()

            for block in self.get_blocks(inode):
                start = block * BLOCK_SIZE
                data.extend(
                    self.disk[start:start + BLOCK_SIZE]
                )

            return bytes(data[:inode["size"]])
    def rm(self, path):
        with self.lock:
            parent, name = self.resolve_parent(path)
            entry = self.find_entry(parent, name)

            if entry is None:
                raise FSError("Path not found")

            number = entry[1]
            offset = entry[2]
            inode = self.read_inode(number)

            if inode["type"] == 2:
                if len(self.read_entries(number)) > 0:
                    raise FSError("Directory not empty")

            self.release_blocks(inode)
            self.free_inode(number)

            self.disk[offset:offset + 32] = bytes(32)

            parent_inode = self.read_inode(parent)
            parent_inode["size"] -= 32
            self.write_inode(parent, parent_inode)
    def ls(self, path="/"):
        with self.lock:
            number = self.resolve(path)
            result = []

            for name, child, offset in self.read_entries(number):
                inode = self.read_inode(child)

                if inode["type"] == 2:
                    result.append((name + "/", 0))
                else:
                    result.append((name, inode["size"]))

            return result
    def stat(self, path):
        with self.lock:
            number = self.resolve(path)
            inode = self.read_inode(number)

            if inode["type"] == 1:
                kind = "file"
            else:
                kind = "directory"

            return {
                "inode": number,
                "type": kind,
                "size": inode["size"],
                "blocks": self.get_blocks(inode),
                "indirect": inode["indirect"]
            }
    def fsstat(self):
        with self.lock:
            used_inodes = 0
            used_blocks = 0
            files = 0
            directories = 0

            for i in range(NUM_INODES):
                if self.get_bit(INODE_BITMAP, i) == 1:
                    used_inodes += 1
                    inode = self.read_inode(i)

                    if inode["type"] == 1:
                        files += 1
                    elif inode["type"] == 2:
                        directories += 1

            for i in range(DATA_START, TOTAL_BLOCKS):
                if self.get_bit(DATA_BITMAP, i) == 1:
                    used_blocks += 1

            return {
                "used_inodes": used_inodes,
                "total_inodes": NUM_INODES,
                "used_blocks": used_blocks,
                "total_blocks": TOTAL_BLOCKS - DATA_START,
                "files": files,
                "directories": directories
            }
    def save(self, image_path):
        with self.lock:
            with open(image_path, "wb") as file:
                file.write(self.disk)

    def load(self, image_path):
        with self.lock:
            with open(image_path, "rb") as file:
                data = file.read()

            if len(data) != DISK_SIZE:
                raise FSError("Invalid disk image size")

            header = struct.unpack_from("<7I", data, 0)

            expected = (
                BLOCK_SIZE, TOTAL_BLOCKS, NUM_INODES,
                INODE_BITMAP, DATA_BITMAP,
                INODE_START, DATA_START
            )

            if header != expected:
                raise FSError("Invalid disk image")

            self.disk = bytearray(data)
    def check_consistency(self):
        with self.lock:
            used_blocks = set(range(DATA_START))
            used_inodes = set()
            pending = [0]

            while pending:
                number = pending.pop()

                if number in used_inodes:
                    raise FSError("Duplicate inode")

                if self.get_bit(INODE_BITMAP, number) == 0:
                    raise FSError("Missing inode")

                used_inodes.add(number)
                inode = self.read_inode(number)

                blocks = self.get_blocks(inode)

                if inode["indirect"] != 0:
                    blocks.append(inode["indirect"])

                for block in blocks:
                    if block < DATA_START or block >= TOTAL_BLOCKS:
                        raise FSError("Invalid block")

                    if block in used_blocks:
                        raise FSError("Duplicate block")

                    used_blocks.add(block)

                if inode["type"] == 2:
                    for name, child, offset in self.read_entries(number):
                        pending.append(child)

                elif inode["type"] != 1:
                    raise FSError("Invalid inode type")

            for i in range(NUM_INODES):
                if self.get_bit(INODE_BITMAP, i) != int(i in used_inodes):
                    raise FSError("Inode bitmap mismatch")

            for i in range(TOTAL_BLOCKS):
                if self.get_bit(DATA_BITMAP, i) != int(i in used_blocks):
                    raise FSError("Block bitmap mismatch")

            return True
