import random
import copy


def _possible(grid, row, col, num):
    if num in grid[row]:
        return False
    if num in [grid[r][col] for r in range(9)]:
        return False
    br, bc = (row // 3) * 3, (col // 3) * 3
    for r in range(br, br + 3):
        for c in range(bc, bc + 3):
            if grid[r][c] == num:
                return False
    return True


def _solve(grid) -> bool:
    for row in range(9):
        for col in range(9):
            if grid[row][col] == 0:
                nums = list(range(1, 10))
                random.shuffle(nums)
                for num in nums:
                    if _possible(grid, row, col, num):
                        grid[row][col] = num
                        if _solve(grid):
                            return True
                        grid[row][col] = 0
                return False
    return True


def _count_solutions(grid, limit=2) -> int:
    count = 0
    for row in range(9):
        for col in range(9):
            if grid[row][col] == 0:
                for num in range(1, 10):
                    if _possible(grid, row, col, num):
                        grid[row][col] = num
                        count += _count_solutions(grid, limit)
                        grid[row][col] = 0
                        if count >= limit:
                            return count
                return count
    return count + 1


CLUE_COUNTS = {"easy": 36, "medium": 28, "hard": 22}


def generate(difficulty: str = "medium") -> tuple[list[list[int]], list[list[int]]]:
    """Returns (puzzle, solution) where 0 = blank."""
    solution = [[0] * 9 for _ in range(9)]
    _solve(solution)

    puzzle = copy.deepcopy(solution)
    cells = [(r, c) for r in range(9) for c in range(9)]
    random.shuffle(cells)

    target_clues = CLUE_COUNTS.get(difficulty, 28)
    removed = 0
    for row, col in cells:
        if 81 - removed <= target_clues:
            break
        backup = puzzle[row][col]
        puzzle[row][col] = 0
        test = copy.deepcopy(puzzle)
        if _count_solutions(test) == 1:
            removed += 1
        else:
            puzzle[row][col] = backup

    return puzzle, solution
