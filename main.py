"""Fastest maze shortest-path solver.

Bidirectional breadth-first search, one whole level at a time, always
expanding the smaller frontier.  The maze is kept flat with its own
newline bytes acting as the wall between rows, plus a short wall tail
so moves off any edge (including Python's negative-index wrap from the
first row) land on a wall cell and need no bounds checks.

One list of ints holds everything per cell:
    0        open, not visited yet
    1        wall (or newline / padding)
    >= 2     visited from S, value = distance from S + 2
    <= -1    visited from E, value = -(distance from E + 1)

When a level expansion steps next to a cell visited from the other
side, that gives a complete S-E path.  The whole level is finished
and the smallest such candidate is the answer: any shorter path would
have had to cross between the two visited regions in an earlier
level, where it would already have been found.

Before searching, a capped depth-first walk tries to reach E moving
only toward it (every step reducing the Manhattan distance).  If it
gets there, that walk has Manhattan length, which no path can beat,
so it is the answer.  This settles open grids, lattices, rooms and
sparse random walls in about a millisecond instead of a full search;
where it fails it gives up after a few thousand steps and the
bidirectional search runs as usual.
"""

import os

# '#' and '\n' -> 1 (wall); '.', 'S', 'E' -> 0 (open).
_TABLE = bytes.maketrans(b"#\n.SE", b"\x01\x01\x00\x00\x00")


def _monotone(block, start, goal, stride):
    """Manhattan distance if a toward-E-only walk reaches E, else None.

    Depth-first over the rectangle between S and E, preferring the
    direction with more distance remaining, capped at a few times the
    Manhattan distance so a failure costs little.  Stack entries pack
    the cell index and the horizontal/vertical distance remaining.
    """
    sr, sc = divmod(start, stride)
    er, ec = divmod(goal, stride)
    hr = abs(ec - sc)
    vr = abs(er - sr)
    manhattan = hr + vr
    if hr == 0 or vr == 0:
        step = stride if hr == 0 else 1
        if er < sr or ec < sc:
            step = -step
        u = start
        while u != goal:
            u += step
            if block[u] == 35:  # '#'
                return None
        return manhattan
    dc = 1 if ec > sc else -1
    dr = stride if er > sr else -stride
    cap = 4 * manhattan + 200
    visited = bytearray(len(block))
    visited[start] = 1
    stack = [(start << 22) | (hr << 11) | vr]
    steps = 0
    while stack:
        code = stack[-1]
        u = code >> 22
        if u == goal:
            return manhattan
        steps += 1
        if steps > cap:
            return None
        hr = (code >> 11) & 2047
        vr = code & 2047
        horiz_first = hr >= vr
        for attempt in (0, 1):
            if horiz_first if attempt == 0 else not horiz_first:
                if hr == 0:
                    continue
                v = u + dc
                nhr, nvr = hr - 1, vr
            else:
                if vr == 0:
                    continue
                v = u + dr
                nhr, nvr = hr, vr - 1
            if visited[v] or block[v] == 35:
                continue
            visited[v] = 1
            stack.append((v << 22) | (nhr << 11) | nvr)
            break
        else:
            stack.pop()
    return None


def solve(block):
    """Shortest S->E moves in one maze (bytes, rows joined by '\\n'), or -1."""
    nl = block.find(b"\n")
    width = nl if nl >= 0 else len(block)
    stride = width + 1
    start = block.find(b"S")
    goal = block.find(b"E")

    direct = _monotone(block, start, goal, stride)
    if direct is not None:
        return direct

    # Flat cell states; the wall tail absorbs every off-edge move.
    dist = list(block.translate(_TABLE) + b"\x01" * stride)
    dist[start] = 2   # distance 0 from S, stored as 0 + 2
    dist[goal] = -1   # distance 0 from E, stored as -(0 + 1)

    front_a = [start]
    front_b = [goal]
    depth_a = 0
    depth_b = 0

    while front_a and front_b:
        if len(front_a) <= len(front_b):
            # Expand the S side by one level.
            mark = depth_a + 3  # new cells are at depth_a + 1, stored + 2
            nxt = []
            append = nxt.append
            best = -1
            for u in front_a:
                v = u - 1
                m = dist[v]
                if m == 0:
                    dist[v] = mark
                    append(v)
                elif m < 0:
                    cand = depth_a - m
                    if best < 0 or cand < best:
                        best = cand
                v = u + 1
                m = dist[v]
                if m == 0:
                    dist[v] = mark
                    append(v)
                elif m < 0:
                    cand = depth_a - m
                    if best < 0 or cand < best:
                        best = cand
                v = u - stride
                m = dist[v]
                if m == 0:
                    dist[v] = mark
                    append(v)
                elif m < 0:
                    cand = depth_a - m
                    if best < 0 or cand < best:
                        best = cand
                v = u + stride
                m = dist[v]
                if m == 0:
                    dist[v] = mark
                    append(v)
                elif m < 0:
                    cand = depth_a - m
                    if best < 0 or cand < best:
                        best = cand
            if best >= 0:
                return best
            front_a = nxt
            depth_a += 1
        else:
            # Expand the E side by one level.
            mark = -(depth_b + 2)  # new cells at depth_b + 1, stored -(d + 1)
            nxt = []
            append = nxt.append
            best = -1
            for u in front_b:
                v = u - 1
                m = dist[v]
                if m == 0:
                    dist[v] = mark
                    append(v)
                elif m >= 2:
                    cand = depth_b + m - 1
                    if best < 0 or cand < best:
                        best = cand
                v = u + 1
                m = dist[v]
                if m == 0:
                    dist[v] = mark
                    append(v)
                elif m >= 2:
                    cand = depth_b + m - 1
                    if best < 0 or cand < best:
                        best = cand
                v = u - stride
                m = dist[v]
                if m == 0:
                    dist[v] = mark
                    append(v)
                elif m >= 2:
                    cand = depth_b + m - 1
                    if best < 0 or cand < best:
                        best = cand
                v = u + stride
                m = dist[v]
                if m == 0:
                    dist[v] = mark
                    append(v)
                elif m >= 2:
                    cand = depth_b + m - 1
                    if best < 0 or cand < best:
                        best = cand
            if best >= 0:
                return best
            front_b = nxt
            depth_b += 1
    return -1


def main():
    in_dir = os.environ.get("MAKEFUN_INPUT_DIR", "/input")
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    name = os.listdir(in_dir)[0]
    with open(os.path.join(in_dir, name), "rb") as fh:
        data = fh.read()
    answers = [str(solve(block)) for block in data.split(b"\n\n")]
    out_name = name[:-3] + ".out" if name.endswith(".in") else name + ".out"
    with open(os.path.join(out_dir, out_name), "w") as fh:
        fh.write("\n".join(answers) + "\n")


if __name__ == "__main__":
    main()
