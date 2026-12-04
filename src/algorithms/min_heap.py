"""Custom binary min-heap implementation (no heapq)."""

from __future__ import annotations

from typing import Generic, TypeVar

T = TypeVar("T")


class MinHeap(Generic[T]):
    """Array-backed binary min-heap storing (priority, item) pairs."""

    def __init__(self) -> None:
        self._data: list[tuple[float, int, T]] = []
        self._seq: int = 0

    def __len__(self) -> int:
        return len(self._data)

    def __bool__(self) -> bool:
        return len(self._data) > 0

    def push(self, priority: float, item: T) -> None:
        """Insert an item with the given priority into the heap."""
        # Tie-break with insertion sequence so arbitrary item types are never compared.
        entry = (priority, self._seq, item)
        self._seq += 1
        self._data.append(entry)
        self._sift_up(len(self._data) - 1)

    def pop(self) -> tuple[float, T]:
        """Remove and return the (priority, item) pair with the smallest priority."""
        if not self._data:
            raise IndexError("pop from empty MinHeap")
        top = self._data[0]
        last = self._data.pop()
        if self._data:
            self._data[0] = last
            self._sift_down(0)
        return top[0], top[2]

    def peek(self) -> tuple[float, T]:
        """Return the smallest (priority, item) pair without removing it."""
        if not self._data:
            raise IndexError("peek from empty MinHeap")
        top = self._data[0]
        return top[0], top[2]

    def _sift_up(self, idx: int) -> None:
        data = self._data
        while idx > 0:
            parent = (idx - 1) >> 1
            if data[idx] < data[parent]:
                data[idx], data[parent] = data[parent], data[idx]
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
                data[idx], data[smallest] = data[smallest], data[idx]
                idx = smallest
            else:
                break
