"""Custom indexed binary min-heap implementation (zero heapq usage)."""

from __future__ import annotations

from typing import Generic, TypeVar

T = TypeVar("T")


class MinHeap(Generic[T]):
    """Array-backed indexed binary min-heap supporting O(log n) push, pop, and decrease_key."""

    def __init__(self) -> None:
        self._data: list[tuple[float, int, T]] = []
        self._pos: dict[T, int] = {}
        self._seq: int = 0

    def __len__(self) -> int:
        return len(self._data)

    def __bool__(self) -> bool:
        return len(self._data) > 0

    def __contains__(self, item: object) -> bool:
        return item in self._pos

    def is_empty(self) -> bool:
        """Return True if the heap contains no items."""
        return len(self._data) == 0

    def push(self, priority: float, item: T) -> None:
        """Insert an item with priority, or decrease its key if already present with larger priority."""
        if item in self._pos:
            idx = self._pos[item]
            if priority < self._data[idx][0]:
                self.decrease_key(item, priority)
            return
        entry = (priority, self._seq, item)
        self._seq += 1
        idx = len(self._data)
        self._data.append(entry)
        self._pos[item] = idx
        self._sift_up(idx)

    def decrease_key(self, item: T, new_priority: float) -> None:
        """Lower the priority of an existing item in O(log n) time."""
        if item not in self._pos:
            self.push(new_priority, item)
            return
        idx = self._pos[item]
        old_priority, _, _ = self._data[idx]
        if new_priority >= old_priority:
            return
        self._data[idx] = (new_priority, self._seq, item)
        self._seq += 1
        self._sift_up(idx)

    def pop_min(self) -> tuple[float, T]:
        """Remove and return the (priority, item) pair with the smallest priority."""
        if not self._data:
            raise IndexError("pop from empty MinHeap")
        top = self._data[0]
        del self._pos[top[2]]
        last = self._data.pop()
        if self._data:
            self._data[0] = last
            self._pos[last[2]] = 0
            self._sift_down(0)
        return top[0], top[2]

    def pop(self) -> tuple[float, T]:
        """Alias for pop_min()."""
        return self.pop_min()

    def peek(self) -> tuple[float, T]:
        """Return the smallest (priority, item) pair without removing it."""
        if not self._data:
            raise IndexError("peek from empty MinHeap")
        top = self._data[0]
        return top[0], top[2]

    def _swap(self, i: int, j: int) -> None:
        data = self._data
        data[i], data[j] = data[j], data[i]
        self._pos[data[i][2]] = i
        self._pos[data[j][2]] = j

    def _sift_up(self, idx: int) -> None:
        data = self._data
        while idx > 0:
            parent = (idx - 1) >> 1
            if data[idx] < data[parent]:
                self._swap(idx, parent)
                idx = parent
            else:
                break

    def _sift_down(self, idx: int) -> None:
        data = self._data
        n = len(data)
        while True:
            left = (idx << 1) + 1
            if left >= n:
                break
            right = left + 1
            smallest = left
            if right < n and data[right] < data[left]:
                smallest = right
            if data[smallest] < data[idx]:
                self._swap(idx, smallest)
                idx = smallest
            else:
                break
