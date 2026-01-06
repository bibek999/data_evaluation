from typing import Iterable, Iterator, TypeVar
from collections.abc import Callable

StatusCallback = Callable[[str], None]
ProgressCallback = Callable[[str, int, int], None]

def default_progress_callback(desc: str, i: int, max: int):
    print(f"{desc}: {i}/{max}", end='\r')
    if i == max:
        print("")

def default_status_callback(status: str):
    print(status)

T = TypeVar('T')

class ProgressReporter:
    def __init__(self, iterable: Iterable[T], progress_callback: ProgressCallback, desc: str):
        self.iterable = iterable
        self.progress_callback = progress_callback
        self.desc = desc
        self.i = 0
        self.max = len(iterable)

    def __iter__(self) -> Iterator[T]:
        return self
    
    def __next__(self) -> T:
        if self.i >= self.max:
            raise StopIteration
        else:
            item = self.iterable[self.i]
            self.i += 1
            self.progress_callback(self.desc, self.i, self.max)
            return item
