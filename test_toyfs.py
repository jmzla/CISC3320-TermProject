from toyfs import ToyFS, FSError


def expect_error(fs, action):
    before = bytes(fs.disk)

    try:
        action()
    except FSError as error:
        assert bytes(fs.disk) == before
        assert fs.check_consistency()
        print("PASS:", error)
        return

    raise AssertionError("Expected an error")


fs = ToyFS()

fs.mkdir("/docs")
fs.write("/docs/a.txt", b"hello")

expect_error(fs, lambda: fs.mkdir("/docs"))
expect_error(fs, lambda: fs.rm("/docs"))
expect_error(fs, lambda: fs.read("/missing"))
expect_error(fs, lambda: fs.rm("/"))
expect_error(fs, lambda: fs.write("/big", b"A" * 18945))
expect_error(fs, lambda: fs.write("/docs/a.txt/x", b"A"))

fs = ToyFS()

for i in range(3):
    fs.write("/f" + str(i), b"A" * 18944)

expect_error(fs, lambda: fs.write("/extra", b"B" * 18944))

fs.rm("/f0")
fs.write("/extra", b"B" * 18944)

assert fs.check_consistency()
print("Disk space reuse passed")

fs = ToyFS()

for i in range(63):
    fs.write("/f" + str(i), b"")

expect_error(fs, lambda: fs.write("/extra", b""))

print("All error and rollback tests passed")
