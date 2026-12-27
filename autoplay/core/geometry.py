"""Rectangles on the screen."""


class Box:
    __slots__ = ["x1", "y1", "x2", "y2", "width", "height"]

    def __init__(self, x1: int, y1: int, x2: int, y2: int, width_height: bool = False) -> None:
        """
        x1, y1: left up corner
        x2, y2: right down corner
        width_height: if True, x2, y2 are width and height
        """
        if width_height:
            assert x2 > 0 and y2 > 0
            self.x1, self.y1, self.x2, self.y2 = x1, y1, x1 + x2, y1 + y2
            self.width, self.height = x2, y2
        else:
            assert x1 < x2 and y1 < y2
            self.x1, self.y1, self.x2, self.y2 = x1, y1, x2, y2
            self.width, self.height = x2 - x1, y2 - y1

    def left_up(self) -> tuple[int, int]:
        return self.x1, self.y1

    def left_down(self) -> tuple[int, int]:
        return self.x1, self.y2

    def right_up(self) -> tuple[int, int]:
        return self.x2, self.y1

    def right_down(self) -> tuple[int, int]:
        return self.x2, self.y2

    def contains(self, x: int, y: int) -> bool:
        return self.x1 <= x <= self.x2 and self.y1 <= y <= self.y2

    def copy(self) -> "Box":
        return Box(self.x1, self.y1, self.x2, self.y2)

    def scale(self, factor: float) -> "Box":
        return Box(int(self.x1 * factor), int(self.y1 * factor), int(self.x2 * factor), int(self.y2 * factor))

    def scale_up(self, factor: float) -> "Box":
        return Box(self.x1, self.y1, int(self.x2 * factor), int(self.y2 * factor))

    def expand(self, dx: int, dy: int) -> "Box":
        box = Box(self.x1 - dx, self.y1 - dy, self.x2 + dx, self.y2 + dy)
        if box.x1 < 0:
            box.x1 = 0
        if box.y1 < 0:
            box.y1 = 0
        return box

    def restrict(self, x1: int, y1: int, x2: int, y2: int) -> "Box":
        # print(
        #     f"({self.x1}, {self.y1}, {self.x2}, {self.y2}) by ({x1}, {y1}, {x2}, {y2}) -> "
        #     f"({max(self.x1, x1)}, {max(self.y1, y1)}), ({min(self.x2, x2)}, {min(self.y2, y2)})",
        #     flush=True
        # )
        return Box(max(self.x1, x1), max(self.y1, y1), min(self.x2, x2), min(self.y2, y2))

    def __repr__(self) -> str:
        return f"Box({self.x1}, {self.y1}, {self.x2}, {self.y2})"
