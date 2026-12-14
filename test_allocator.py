import allocator as a


def test_trace(policy):
    a.init_pool(1000)
    a.policy = policy

    print("\nTesting", policy + "-fit")

    print(a.alloc("A", 200))
    a.check_memory()

    print(a.alloc("B", 300))
    a.check_memory()

    print(a.alloc("C", 150))
    a.check_memory()

    print(a.alloc("D", 100))
    a.check_memory()

    print(a.free("B"))
    a.check_memory()

    print(a.free("D"))
    a.check_memory()

    print(a.alloc("E", 280))
    a.check_memory()

    print(a.alloc("F", 100))
    a.check_memory()

    print(a.alloc("G", 260))
    a.check_memory()

    print()
    a.show_stats()

    print()
    a.show_map()


def test_exact_fit():
    print("\nTesting exact fit")

    a.init_pool(1000)

    print(a.alloc("A", 1000))
    a.check_memory()

    assert len(a.blocks) == 1
    assert a.stats()["free"] == 0
    assert a.stats()["holes"] == 0

    print(a.free("A"))
    a.check_memory()

    assert len(a.blocks) == 1
    assert a.stats()["free"] == 1000

    print("Exact fit test passed")


def test_coalescing():
    print("\nTesting coalescing")

    a.init_pool(1000)

    print(a.alloc("A", 200))
    a.check_memory()

    print(a.alloc("B", 300))
    a.check_memory()

    print(a.alloc("C", 150))
    a.check_memory()

    print(a.free("B"))
    a.check_memory()

    print(a.free("C"))
    a.check_memory()

    assert len(a.blocks) == 2
    assert a.blocks[1]["size"] == 800

    print(a.free("A"))
    a.check_memory()

    assert len(a.blocks) == 1
    assert a.stats()["free"] == 1000

    print("Coalescing test passed")


def test_errors():
    print("\nTesting error handling")

    a.init_pool(1000)
    print(a.alloc("A", 200))

    before = str(a.blocks)

    print(a.alloc("A", 100))
    assert str(a.blocks) == before
    a.check_memory()

    print(a.alloc("B", 0))
    assert str(a.blocks) == before
    a.check_memory()

    print(a.alloc("B", -50))
    assert str(a.blocks) == before
    a.check_memory()

    print(a.alloc("B", 2000))
    assert str(a.blocks) == before
    a.check_memory()

    print(a.free("X"))
    assert str(a.blocks) == before
    a.check_memory()

    print(a.free("A"))
    a.check_memory()

    before = str(a.blocks)

    print(a.free("A"))
    assert str(a.blocks) == before
    a.check_memory()

    print("Error handling test passed")


test_trace("first")
test_trace("best")
test_trace("worst")

test_exact_fit()
test_coalescing()
test_errors()

print("\nTesting completed")
