"""Unit tests for hand-written data structures."""

from core.data_structures.binary_heap import BinaryHeap
from core.data_structures.graph_index import AdjacencyGraphIndex
from core.data_structures.hash_table import HashTable
from core.data_structures.linked_list import DoublyLinkedList
from core.data_structures.trie import Trie


def test_hash_table_put_get_resize_delete():
    ht = HashTable(initial_capacity=4)
    for i in range(60):
        ht.put(f"S{i:04d}", {"idx": i})
    assert ht.size == 60
    assert ht.capacity >= 64
    found, val, cmp_c = ht.get_with_metrics("S0035")
    assert found is True
    assert val == {"idx": 35}
    assert cmp_c >= 1

    assert ht.delete("S0035") is True
    assert ht.contains("S0035") is False
    assert ht.delete("S0035") is False
    stats = ht.stats()
    assert stats["size"] == 59
    assert stats["load_factor"] <= 0.75


def test_trie_unicode_prefix_and_suffix():
    trie = Trie()
    trie.insert_with_suffixes("数据结构与算法基础", "CS101", max_suffixes=10)
    trie.insert_with_suffixes("蓝桥杯省一等奖", "S2024001", max_suffixes=8)
    trie.insert_with_suffixes("全国算法竞赛", "S2024002", max_suffixes=6)

    ids, steps = trie.search_prefix("算法")
    assert steps > 0
    assert set(ids) == {"CS101", "S2024002"}

    ids_exact, _ = trie.search_exact("蓝桥杯省一等奖")
    assert ids_exact == ["S2024001"]

    # Full suffix indexing + accurate step counting (O(m + k))
    trie.insert_with_suffixes("aaaaabaaaaac", "S9001")
    ac_ids, ac_steps = trie.search_prefix("ac")
    assert ac_ids == ["S9001"]
    assert ac_steps >= 2


def test_binary_heap_max_and_min_with_fifo_ties():
    max_heap = BinaryHeap(is_max=True)
    max_heap.push(50, "first_50")
    max_heap.push(80, "eighty")
    max_heap.push(50, "second_50")
    max_heap.push(20, "twenty")

    top2 = max_heap.top_k(2)
    assert [item for _, item in top2] == ["eighty", "first_50"]
    assert len(max_heap) == 4  # top_k must be non-destructive

    popped = [max_heap.pop()[1] for _ in range(4)]
    assert popped == ["eighty", "first_50", "second_50", "twenty"]

    min_heap = BinaryHeap(is_max=False)
    min_heap.push(30, "a")
    min_heap.push(10, "b")
    min_heap.push(20, "c")
    assert min_heap.pop()[1] == "b"


def test_adjacency_graph_index_and_linked_list():
    graph = AdjacencyGraphIndex()
    graph.link_teacher_course("T1001", "CS101")
    graph.link_student_course("S2024001", "CS101", "T1001")
    graph.link_student_course("S2024002", "CS101", "T1001")
    assert graph.get_course_teachers("CS101") == ["T1001"]
    assert graph.get_course_students("CS101") == ["S2024001", "S2024002"]
    assert graph.get_teacher_students("T1001") == ["S2024001", "S2024002"]
    graph.unlink_student_course("S2024001", "CS101")
    assert graph.get_course_students("CS101") == ["S2024002"]

    dll = DoublyLinkedList(max_size=3)
    for i in range(5):
        dll.append(i)
    assert dll.to_list() == [2, 3, 4]
    assert dll.to_list(reverse=True) == [4, 3, 2]
