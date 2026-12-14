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
    def __init__(self):
        self.disk = bytearray(DISK_SIZE)
        self.lock = threading.Lock()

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

        # Reserve metadata blocks
        for i in range(DATA_START):
            self.set_bit(DATA_BITMAP, i, 1)

        # Create root directory
        root_number = self.alloc_inode()
        root = self.new_inode(2)
        block = self.alloc_block()
        root["direct"][0] = block
        self.write_inode(root_number, root)
