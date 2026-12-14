import sys
POOL_SIZE = 1000
policy = "first"

blocks = [
    {"start": 0, "size": POOL_SIZE, "name": None}
]

freed_names = []


def find_block(size):
    selected = -1

    for i in range(len(blocks)):
        block = blocks[i]

        if block["name"] is None and block["size"] >= size:

            if policy == "first":
                return i

            if selected == -1:
                selected = i

            elif policy == "best":
                if block["size"] < blocks[selected]["size"]:
                    selected = i

            elif policy == "worst":
                if block["size"] > blocks[selected]["size"]:
                    selected = i

    return selected


def alloc(name, size):
    if size <= 0:
        return "Error: Invalid size"

    for block in blocks:
        if block["name"] == name:
            return "Error: Name already exists"

    i = find_block(size)

    if i == -1:
        return "Error: Out of memory"

    start = blocks[i]["start"]
    remaining = blocks[i]["size"] - size

    blocks[i] = {
        "start": start,
        "size": size,
        "name": name
    }

    if remaining > 0:
        blocks.insert(i + 1, {
            "start": start + size,
            "size": remaining,
            "name": None
        })

    if name in freed_names:
        freed_names.remove(name)

    return name + " allocated at " + str(start)


def coalesce():
    i = 0

    while i < len(blocks) - 1:
        if blocks[i]["name"] is None and blocks[i + 1]["name"] is None:
            blocks[i]["size"] += blocks[i + 1]["size"]
            blocks.pop(i + 1)
        else:
            i += 1


def free(name):
    for block in blocks:
        if block["name"] == name:
            block["name"] = None
            freed_names.append(name)
            coalesce()
            return name + " freed"

    if name in freed_names:
        return "Error: Double free"

    return "Error: Unknown name"

def stats():
    used = 0
    free_size = 0
    holes = 0
    largest = 0

    for block in blocks:
        if block["name"] is None:
            free_size += block["size"]
            holes += 1

            if block["size"] > largest:
                largest = block["size"]
        else:
            used += block["size"]

    fragmentation = 0

    if free_size > 0:
        fragmentation = (1 - largest / free_size) * 100

    return {
        "pool": POOL_SIZE,
        "used": used,
        "free": free_size,
        "holes": holes,
        "largest": largest,
        "fragmentation": fragmentation
    }


def show_stats():
    s = stats()

    print("Pool:", s["pool"])
    print("Used:", s["used"])
    print("Free:", s["free"])
    print("Holes:", s["holes"])
    print("Largest hole:", s["largest"])
    print("Fragmentation: %.1f%%" % s["fragmentation"])


def show_map():
    for block in blocks:
        start = block["start"]
        end = start + block["size"]

        if block["name"] is None:
            name = "Free"
        else:
            name = block["name"]

        print(name, "[" + str(start) + "-" + str(end) + ")",
              block["size"], "bytes")


def init_pool(size):
    global POOL_SIZE
    global policy

    POOL_SIZE = size
    policy = "first"

    blocks.clear()
    freed_names.clear()

    blocks.append({
        "start": 0,
        "size": POOL_SIZE,
        "name": None
    })


def check_memory():
    total = 0
    address = 0

    for block in blocks:
        assert block["size"] > 0
        assert block["start"] == address

        total += block["size"]
        address += block["size"]

    assert total == POOL_SIZE

def main():
    global policy

    size = 1000

    if len(sys.argv) > 1:
        try:
            size = int(sys.argv[1])
        except ValueError:
            print("Error: Invalid pool size")
            return

    if size <= 0:
        print("Error: Invalid pool size")
        return

    init_pool(size)

    print("Memory Allocator Simulator")
    print("Pool size:", POOL_SIZE, "bytes")

    while True:
        command = input("alloc> ").split()

        if len(command) == 0:
            continue

        if command[0] == "alloc" and len(command) == 3:
            try:
                size = int(command[2])
                print(alloc(command[1], size))
            except ValueError:
                print("Error: Invalid size")

        elif command[0] == "free" and len(command) == 2:
            print(free(command[1]))

        elif command[0] == "policy" and len(command) == 2:
            if command[1] in ["first", "best", "worst"]:
                policy = command[1]
                print("Policy:", policy + "-fit")
            else:
                print("Error: Invalid policy")

        elif command[0] == "stats" and len(command) == 1:
            show_stats()

        elif command[0] == "map" and len(command) == 1:
            show_map()

        elif command[0] == "exit" and len(command) == 1:
            break

        else:
            print("Error: Invalid command")

        check_memory()


if __name__ == "__main__":
    main()
